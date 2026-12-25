from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..users.service import get_user
from .errors import (
    MembershipAlreadyExistsError,
    MembershipNotFoundError,
    OrganizationSlugAlreadyExistsError,
    OrganizationForbiddenError,
    OrganizationNotFoundError,
)
from .schemas import OrganizationCreateRequest, OrganizationUpdateRequest
from .models import Organization, OrganizationMembership
from .repository import (
    get_organization_by_slug,
    get_organization_by_id,
    get_organizations_by_user_id,
    save_membership,
    save_organization,
    check_status,
    list_members_by_organization_id,
    check_role,
    add_user_by_id,
    membership_exists,
    find_membership,
    record_event,
)


def search_organization(
    session: Session,
    user_id: int,
    organization_id: int,
) -> Organization:
    
    if check_status(session, user_id, organization_id) is None:
        raise OrganizationForbiddenError()

    organization = get_organization_by_id(session, organization_id)
    if organization is None:
        raise OrganizationNotFoundError()

    return organization


def register_organization(
    session: Session,
    data: OrganizationCreateRequest,
    creator_user_id: int,
) -> Organization:
    
    if get_organization_by_slug(session, data.slug) is not None:
        raise OrganizationSlugAlreadyExistsError()

    now = datetime.now(timezone.utc)

    organization = Organization(
        name=data.name,
        slug=data.slug,
        base_currency=data.base_currency,
        timezone=data.timezone,
        language=data.language,
        status="active",
        created_by_user_id=creator_user_id,
        created_at=now,
        updated_at=now,
    )
    
    try:
        save_organization(session, organization)
        session.flush()  # INSERT без COMMIT: теперь доступен organization.id

        membership = OrganizationMembership(
            organization_id=organization.id,
            user_id=creator_user_id,
            created_by_user_id=creator_user_id,
            role="owner",
            status="active",
        )
        save_membership(session, membership)
        record_event(session, organization.id, creator_user_id, "organization.created", organization.id)
        session.commit()
    
    # IntegrityError означает нарушение ограничения БД
    except IntegrityError as exc:
        session.rollback()

        # exc.orig исходная ошибка PostgreSQL внутри SQLAlchemy IntegrityError.
        # Внутренний getattr безопасно читает её атрибут .diag
        # (диагностику ошибки); если .diag нет, возвращает None.
        # Внешний getattr читает из диагностики атрибут .constraint_name
        # (имя нарушенного ограничения БД); если его нет, тоже возвращает None.
        constraint_name = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None,
        )
        
        if constraint_name == "organizations_slug_key":
            raise OrganizationSlugAlreadyExistsError() from exc
        raise
    
    return organization
    
    
def list_my_organizations(
    session: Session,
    user_id: int,
) -> list[Organization]:
    return get_organizations_by_user_id(session, user_id)


def organization_members(
    session: Session,
    user_id: int,
    organization_id: int,
) -> list:
    if get_organization_by_id(session, organization_id) is None:
        raise OrganizationNotFoundError()
    
    if check_status(session, user_id, organization_id) is None:
        raise OrganizationForbiddenError()
    
    return list_members_by_organization_id(session, organization_id)


def add_new_member(
    session: Session,
    user_id: int,
    organization_id: int,
    added_user_id: int,
    role: str,
) -> OrganizationMembership:
    require_owner(session, user_id, organization_id)

    get_user(session, added_user_id)
    member = find_membership(session, organization_id, added_user_id)
    if member and member.status == "active":
        raise MembershipAlreadyExistsError()

    try:
        if member:
            now = datetime.now(timezone.utc)
            member.role = role
            member.status = "active"
            member.joined_at = member.updated_at = now
            member.disabled_at = member.disabled_by_user_id = member.disable_reason_code = None
            member.membership_version += 1
        else:
            member = add_user_by_id(session, added_user_id, organization_id, role)
            member.created_by_user_id = user_id
        record_event(session, organization_id, user_id, "member.added", added_user_id)
        session.commit()
        return member
    except IntegrityError as exc:
        session.rollback()
        if membership_exists(session, added_user_id, organization_id):
            raise MembershipAlreadyExistsError() from exc
        raise


def require_owner(session: Session, user_id: int, organization_id: int) -> Organization:
    organization = search_organization(session, user_id, organization_id)
    if organization.status != "active" or check_role(session, user_id, organization_id) != "owner":
        raise OrganizationForbiddenError()
    return organization


def update_organization(session: Session, user_id: int, organization_id: int, data: OrganizationUpdateRequest):
    organization = require_owner(session, user_id, organization_id)
    organization.name = data.name
    organization.base_currency = data.base_currency
    organization.timezone = data.timezone
    organization.updated_at = datetime.now(timezone.utc)
    record_event(session, organization_id, user_id, "organization.updated", organization_id)
    session.commit()
    return organization


def change_member(session: Session, user_id: int, organization_id: int, member_id: int, role: str | None):
    require_owner(session, user_id, organization_id)
    member = find_membership(session, organization_id, member_id)
    if not member or member.status != "active":
        raise MembershipNotFoundError()
    if member.role == "owner":
        raise OrganizationForbiddenError()
    if member.role == role:
        return member
    member.updated_at = datetime.now(timezone.utc)
    member.membership_version += 1
    if role is None:
        member.status = "inactive"
        member.disabled_at = member.updated_at
        member.disabled_by_user_id = user_id
        member.disable_reason_code = "removed_by_owner"
        action = "member.removed"
    else:
        member.role = role
        member.role_changed_at = member.updated_at
        member.role_changed_by_user_id = user_id
        action = "member." + role
    record_event(session, organization_id, user_id, action, member_id)
    session.commit()
    return member
