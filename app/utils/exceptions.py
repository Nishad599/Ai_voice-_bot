from fastapi import HTTPException, status

class APIException(HTTPException):
    """Base API exception."""
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    detail = "An internal server error occurred"

    def __init__(self, detail: str = None, status_code: int = None):
        if detail is not None:
            self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        super().__init__(status_code=self.status_code, detail=self.detail)

class NotFoundException(APIException):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "Resource not found"

class BadRequestException(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Bad request"

class UnauthorizedException(APIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Unauthorized"
    def __init__(self, detail: str = "Unauthorized", headers: dict = None):
        super().__init__(detail=detail, status_code=self.status_code)
        self.headers = headers or {"WWW-Authenticate": "Bearer"}

class ForbiddenException(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    detail = "Forbidden"

class ConflictException(APIException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Conflict occurred"
