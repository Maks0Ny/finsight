from ..core.errors import AppError


class OrganizationSlugAlreadyExistsError(AppError):
    status_code = 409
    detail = "Organization slug already exists"
    
    
class OrganizationForbiddenError(AppError):
    status_code = 403
    detail = "User does not have access"
    
    
class OrganizationNotFoundError(AppError):
    status_code = 404
    detail = "Organization not found"


class MembershipAlreadyExistsError(AppError):
    status_code = 409
    detail = "User is already a member"


class MembershipNotFoundError(AppError):
    status_code = 404
    detail = "Участник не найден."
