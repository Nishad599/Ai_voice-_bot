import uuid
from typing import List, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.session import get_db
from app.auth.models import User, UserRole
from app.auth.dependencies import get_current_user, require_candidate, require_recruiter
from app.interviews.schemas import InterviewCreate, InterviewResponse, InterviewQuestionResponse, AnswerSubmit, StartSessionResponse
from app.interviews.service import interview_service
from app.interviews.models import InterviewQuestion
from app.utils.responses import success_response

router = APIRouter(prefix="/interviews", tags=["Interview Orchestration"])

@router.post("", response_model=InterviewResponse, status_code=status.HTTP_201_CREATED)
async def create_interview(
    schema: InterviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_candidate),
) -> Any:
    """Configure and create a new interview session."""
    interview = await interview_service.create_interview(db, current_user.id, schema)
    return interview

@router.get("/me", response_model=List[InterviewResponse])
async def list_my_interviews(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_candidate),
) -> Any:
    """List all interviews belonging to the logged-in candidate."""
    interviews = await interview_service.list_candidate_interviews(db, current_user.id)
    return interviews

@router.get("", response_model=List[InterviewResponse])
async def list_all_interviews(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_recruiter),
) -> Any:
    """List all interviews in the platform. Restricted to recruiters/admins."""
    interviews = await interview_service.list_all_interviews(db, skip=skip, limit=limit)
    return interviews

@router.get("/{interview_id}", response_model=InterviewResponse)
async def get_interview(
    interview_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Get detailed status of a specific interview."""
    interview = await interview_service.get_interview_by_id(db, interview_id)
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        
    if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
        if current_user.id != interview.candidate_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
            
    return interview

@router.get("/{interview_id}/questions", response_model=List[InterviewQuestionResponse])
async def get_interview_questions(
    interview_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Get all generated questions and answers for a specific interview."""
    interview = await interview_service.get_interview_by_id(db, interview_id)
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        
    if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
        if current_user.id != interview.candidate_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
            
    stmt = (
        select(InterviewQuestion)
        .where(InterviewQuestion.interview_id == interview_id)
        .order_by(InterviewQuestion.question_index.asc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())

@router.post("/{interview_id}/start", response_model=StartSessionResponse)
async def start_interview(
    interview_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_candidate),
) -> Any:
    """Start or resume an interview simulation session."""
    session_data = await interview_service.start_interview_session(db, interview_id, current_user)
    return session_data

@router.post("/{interview_id}/answer")
async def submit_answer(
    interview_id: uuid.UUID,
    schema: AnswerSubmit,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_candidate),
) -> Any:
    """Submit a text answer to the active question."""
    response = await interview_service.submit_answer(db, interview_id, current_user, schema)
    return response

@router.delete("/{interview_id}")
async def delete_interview(
    interview_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Delete an interview simulation. Owner or Admin/Recruiter only."""
    interview = await interview_service.get_interview_by_id(db, interview_id)
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        
    if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
        if current_user.id != interview.candidate_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    await interview_service.delete_interview(db, interview_id)
    return success_response(message="Interview deleted successfully")


