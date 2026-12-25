from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select
from .models import AuditEvent, Organization, OrganizationMembership


def get_organization_by_slug(
    session: Session,
    slug: str,
) -> Organization | None:
    return session.scalar(
        select(Organization).where(Organization.slug == slug)
    )

def get_organization_by_id(
    session: Session,
    organization_id: int,
) -> Organization | None:
    return session.scalar(
        select(Organization).where(Organization.id == organization_id)
    )

def save_organization(
    session: Session,
    organization: Organization
) -> Organization:
    
    session.add(organization)
    return organization

def save_membership(
    session: Session,
    membership: OrganizationMembership,
) -> OrganizationMembership:
    
    session.add(membership)
    return membership


def get_organizations_by_user_id(
    session: Session,
    user_id: int,
) -> list[Organization]:
    statement = (
        select(Organization)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == "active",
        )
        .order_by(Organization.name)
    )
    return list(session.scalars(statement))


def check_status(
    session: Session,
    user_id: int,
    organization_id: int,
) -> OrganizationMembership | None:
    return session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.status == "active",
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.organization_id == organization_id,
        )
    ) 
    
def check_role(
    session: Session,
    user_id: int,
    organization_id: int,
) -> str | None:
    statement = select(OrganizationMembership.role).where(
        OrganizationMembership.user_id == user_id,
        OrganizationMembership.organization_id == organization_id,
        OrganizationMembership.status == "active",
    )
    return session.scalar(statement)
         
def list_members_by_organization_id(
    session: Session,
    organization_id: int,
) -> list[OrganizationMembership]:
    statement = (
        select(OrganizationMembership)
        .options(joinedload(OrganizationMembership.user))
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.status == "active",
        )
        .order_by(OrganizationMembership.id)
    )
    return list(session.scalars(statement))


def membership_exists(session: Session, user_id: int, organization_id: int) -> bool:
    statement = select(OrganizationMembership.id).where(
        OrganizationMembership.user_id == user_id,
        OrganizationMembership.organization_id == organization_id,
    )
    return session.scalar(statement) is not None


def add_user_by_id(
    session: Session,
    added_user_id: int,
    organization_id: int,
    role: str,
) -> OrganizationMembership:
    
    membership = OrganizationMembership(
        user_id=added_user_id,
        organization_id=organization_id,
        role=role,
        status="active",
    )
    session.add(membership)
    return membership


def record_event(session: Session, organization_id: int, actor: int, action: str, resource_id: int):
    # Событие фиксируется в той же транзакции, что и изменение данных.
    session.add(AuditEvent(
        organization_id=organization_id, actor_user_id=actor, action=action, resource_id=resource_id,
    ))


def list_events(session: Session, organization_id: int, limit: int):
    statement = select(AuditEvent).where(AuditEvent.organization_id == organization_id).order_by(
        AuditEvent.created_at.desc(), AuditEvent.id.desc(),
    ).limit(limit)
    return list(session.scalars(statement))


def find_membership(session: Session, organization_id: int, user_id: int):
    return session.scalar(select(OrganizationMembership).where(
        OrganizationMembership.user_id == user_id,
        OrganizationMembership.organization_id == organization_id,
    ).with_for_update())
