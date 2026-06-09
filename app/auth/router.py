from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any

from app.database.session import get_db
from app.auth.schemas import UserCreate, UserLogin, UserResponse, TokenResponse, TokenRefreshRequest
from app.auth.service import auth_service
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.auth.security import decode_token
from app.utils.responses import success_response
from jose import JWTError

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(schema: UserCreate, db: AsyncSession = Depends(get_db)) -> Any:
    """Register a new user."""
    try:
        user = await auth_service.register_user(db, schema)
        return user
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/login", response_model=TokenResponse)
async def login(
    schema: UserLogin,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Login with JSON email and password."""
    user = await auth_service.authenticate_user(db, schema.email, schema.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token, refresh_token = await auth_service.create_tokens(db, user)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }

@router.post("/login/form", response_model=TokenResponse, include_in_schema=False)
async def login_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Login using standard OAuth2 Form (for Swagger UI /docs compatibility)."""
    user = await auth_service.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token, refresh_token = await auth_service.create_tokens(db, user)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }

@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    schema: TokenRefreshRequest,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Refresh standard JWT tokens using a valid refresh token."""
    try:
        access_token, refresh_token = await auth_service.refresh_tokens(db, schema.refresh_token)
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer"
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

@router.post("/logout")
async def logout(
    request: Request,
    schema: TokenRefreshRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Logout current user by blacklisting their access token and revoking refresh token."""
    # Extract access token JTI and expiry
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Authorization header missing or invalid")
    
    token = auth_header.split(" ")[1]
    try:
        payload = decode_token(token, "access")
        jti = payload.get("jti")
        exp = payload.get("exp")
        import time
        expires_in = max(1, int(exp - time.time()))
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token")

    await auth_service.logout_user(
        db=db,
        refresh_token=schema.refresh_token,
        access_token_jti=jti,
        access_expires_in=expires_in
    )
    return success_response(message="Logged out successfully")

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> Any:
    """Get the current authenticated user's details."""
    return current_user
