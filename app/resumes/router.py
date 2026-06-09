import uuid
from typing import List, Any
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.auth.models import User, UserRole
from app.auth.dependencies import get_current_user, require_recruiter, require_candidate
from app.resumes.schemas import ResumeResponse
from app.resumes.service import resume_service
from app.utils.responses import success_response

router = APIRouter(prefix="/resumes", tags=["Resume Intelligence"])

@router.post("/upload", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_candidate),
) -> Any:
    """Upload and process a candidate's resume."""
    if not file.filename.endswith((".pdf", ".docx", ".doc", ".txt")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file extension. Only PDF, DOCX, and TXT are supported."
        )
    resume = await resume_service.upload_and_process_resume(db, current_user, file)
    return resume

@router.get("/me", response_model=ResumeResponse)
async def get_my_resume(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_candidate),
) -> Any:
    """Fetch the current candidate's processed resume profile."""
    resume = await resume_service.get_resume_by_user_id(db, current_user.id)
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No resume profile found for current user"
        )
    return resume

@router.get("", response_model=List[ResumeResponse])
async def list_resumes(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_recruiter)
) -> Any:
    """List all candidate resume profiles. Restricted to admin/recruiters."""
    resumes = await resume_service.list_resumes(db, skip=skip, limit=limit)
    return resumes

@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get resume by ID. Restricted to owner or admin/recruiters."""
    resume = await resume_service.get_resume_by_id(db, resume_id)
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    
    if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
        if current_user.id != resume.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this resume"
            )
            
    return resume

@router.delete("/{resume_id}")
async def delete_resume(
    resume_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Delete a resume profile. Restricted to owner or admin/recruiters."""
    resume = await resume_service.get_resume_by_id(db, resume_id)
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
        
    if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
        if current_user.id != resume.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to delete this resume"
            )

    await resume_service.delete_resume(db, resume_id)
    return success_response(message="Resume deleted successfully")
