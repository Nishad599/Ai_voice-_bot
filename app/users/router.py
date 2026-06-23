import uuid
from typing import List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.auth.models import User, UserRole
from app.auth.dependencies import get_current_user, require_admin, require_recruiter
from app.auth.schemas import UserResponse
from app.users.schemas import UserUpdate
from app.users.service import user_service
from app.utils.responses import success_response

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("", response_model=List[UserResponse])
async def list_users(
    role: Optional[UserRole] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_recruiter),
) -> Any:
    """List all users. Restricted to admins and recruiters."""
    users = await user_service.list_users(db, role=role, skip=skip, limit=limit)
    return users

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Get a user by ID. A candidate can only fetch their own profile."""
    if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
        if current_user.id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this user profile",
            )
    
    user = await user_service.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user

@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: uuid.UUID,
    schema: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Update user details. Candidate can only update their own profile."""
    if current_user.role != UserRole.ADMIN:
        # Candidate/Recruiter can update their own profile
        if current_user.id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to update this user profile",
            )
        # Prevent non-admins from upgrading roles or changing status
        if schema.role is not None or schema.is_active is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to change user role or active status",
            )

    updated_user = await user_service.update_user(db, user_id, schema)
    if not updated_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return updated_user

@router.delete("/{user_id}")
async def delete_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> Any:
    """Soft delete a user by ID. Restricted to admins."""
    success = await user_service.delete_user(db, user_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return success_response(message="User deleted successfully")

@router.post("/purge")
async def purge_database(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> Any:
    """Purge all data from database except admin users. Restricted to admins."""
    from sqlalchemy import delete
    from app.resumes.models import Resume
    from app.interviews.models import Interview, InterviewQuestion
    
    try:
        await db.execute(delete(InterviewQuestion))
        await db.execute(delete(Interview))
        await db.execute(delete(Resume))
        
        # Soft delete all candidate users
        users = await user_service.list_users(db, role=UserRole.CANDIDATE, limit=1000)
        for u in users:
            u.is_deleted = True
            
        await db.commit()
        return success_response(message="Database purged successfully")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
