from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.organizations import service
from backend.app.organizations.errors import (
    MembershipAlreadyExistsError,
    OrganizationForbiddenError,
    OrganizationNotFoundError,
    OrganizationSlugAlreadyExistsError,
)
from backend.app.organizations.models import OrganizationMembership
from backend.app.organizations.schemas import OrganizationCreateRequest


@pytest.mark.parametrize("operation", [service.search_organization, service.organization_members])
def test_missing_organization_cannot_be_read(monkeypatch, operation):
    monkeypatch.setattr(service, "check_status", Mock(return_value=object()))
    monkeypatch.setattr(service, "get_organization_by_id", Mock(return_value=None))

    with pytest.raises(OrganizationNotFoundError):
        operation(Mock(), user_id=7, organization_id=42)


@pytest.mark.parametrize("status", ["suspended", "archived"])
def test_even_owner_cannot_edit_inactive_organization(monkeypatch, status):
    organization = SimpleNamespace(status=status)
    monkeypatch.setattr(service, "search_organization", Mock(return_value=organization))
    monkeypatch.setattr(service, "check_role", Mock(return_value="owner"))

    with pytest.raises(OrganizationForbiddenError):
        service.require_owner(Mock(), user_id=7, organization_id=42)


@pytest.mark.parametrize("constraint, error", [
    ("organizations_slug_key", OrganizationSlugAlreadyExistsError),
    ("other_constraint", IntegrityError),
])
def test_organization_insert_only_translates_slug_conflicts(constraint, error):
    session = Mock()
    session.scalar.return_value = None
    cause = Exception()
    cause.diag = SimpleNamespace(constraint_name=constraint)
    session.flush.side_effect = IntegrityError("INSERT", {}, cause)
    data = OrganizationCreateRequest(name="Команда", slug="team")

    with pytest.raises(error):
        service.register_organization(session, data, creator_user_id=7)

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


@pytest.mark.parametrize("existing_id, error", [(10, MembershipAlreadyExistsError), (None, IntegrityError)])
def test_member_insert_rechecks_membership_after_rollback(monkeypatch, existing_id, error):
    session = Mock()
    monkeypatch.setattr(service, "require_owner", Mock())
    monkeypatch.setattr(service, "get_user", Mock(return_value=SimpleNamespace(id=8)))
    monkeypatch.setattr(service, "find_membership", Mock(return_value=None))
    session.commit.side_effect = IntegrityError("INSERT", {}, Exception())
    session.scalar.return_value = existing_id

    with pytest.raises(error):
        service.add_new_member(session, user_id=7, organization_id=42, added_user_id=8, role="viewer")

    session.commit.assert_called_once()
    session.rollback.assert_called_once()


def test_same_role_does_not_change_version_or_add_event(monkeypatch):
    session = Mock()
    member = OrganizationMembership(role="analyst", status="active", membership_version=4)
    monkeypatch.setattr(service, "require_owner", Mock())
    monkeypatch.setattr(service, "find_membership", Mock(return_value=member))

    result = service.change_member(session, user_id=7, organization_id=42, member_id=8, role="analyst")

    assert result is member
    assert member.membership_version == 4
    session.add.assert_not_called()
    session.commit.assert_not_called()


def test_membership_history_tracks_changes_and_clears_removal_on_rejoin(monkeypatch):
    session = Mock()
    member = OrganizationMembership(role="analyst", status="active", membership_version=0)
    monkeypatch.setattr(service, "require_owner", Mock())
    monkeypatch.setattr(service, "find_membership", Mock(return_value=member))

    service.change_member(session, 7, 42, 8, "viewer")
    assert member.role_changed_by_user_id == 7
    assert member.role_changed_at == member.updated_at
    assert member.membership_version == 1

    service.change_member(session, 7, 42, 8, None)
    assert member.disabled_at == member.updated_at
    assert member.disabled_by_user_id == 7
    assert member.disable_reason_code == "removed_by_owner"
    assert member.membership_version == 2

    restored = service.add_new_member(session, 7, 42, 8, "analyst")
    assert restored is member
    assert member.role == "analyst" and member.status == "active"
    assert member.joined_at == member.updated_at
    assert member.disabled_at is member.disabled_by_user_id is member.disable_reason_code is None
    assert member.membership_version == 3
