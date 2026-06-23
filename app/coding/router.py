import uuid
from typing import List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.session import get_db
from app.auth.models import User, UserRole
from app.auth.dependencies import get_current_user, require_candidate, require_recruiter
from app.coding.schemas import CodingQuestionCreate, CodingQuestionResponse, CodingSubmissionCreate, CodingSubmissionResponse
from app.coding.service import coding_service
from app.coding.models import CodingSubmission

router = APIRouter(prefix="/coding", tags=["Coding Assessment"])

@router.post("/questions", response_model=CodingQuestionResponse, status_code=status.HTTP_201_CREATED)
async def create_coding_question(
    schema: CodingQuestionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_recruiter)
) -> Any:
    """Create a new coding challenge. Restricted to recruiters/admins."""
    question = await coding_service.create_coding_question(db, schema)
    return question

@router.get("/questions", response_model=List[CodingQuestionResponse])
async def list_questions(
    difficulty: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """List all coding challenges. Can be filtered by difficulty."""
    questions = await coding_service.list_questions(db, difficulty=difficulty)
    return questions

@router.get("/questions/{question_id}", response_model=CodingQuestionResponse)
async def get_question(
    question_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get details of a coding challenge."""
    question = await coding_service.get_question_by_id(db, question_id)
    if not question:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coding challenge not found")
    return question

@router.post("/run/{interview_id}")
async def run_code(
    interview_id: uuid.UUID,
    schema: CodingSubmissionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_candidate)
) -> Any:
    """Run code against test cases WITHOUT recording a submission. For testing/debugging."""
    result = await coding_service.run_code_only(db, interview_id, current_user, schema)
    return result

@router.post("/submissions/{interview_id}", response_model=CodingSubmissionResponse)
async def submit_solution(
    interview_id: uuid.UUID,
    schema: CodingSubmissionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_candidate)
) -> Any:
    """Final submission — runs code, AI review, records submission, advances round."""
    submission = await coding_service.submit_solution(db, interview_id, current_user, schema)
    return submission

@router.get("/submissions/{interview_id}", response_model=List[CodingSubmissionResponse])
async def list_interview_submissions(
    interview_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """List all code submissions for a specific interview."""
    # Validate access
    # Admin/Recruiter or Candidate who owns the interview
    # We can perform a fast query
    stmt = select(CodingSubmission).where(CodingSubmission.interview_id == interview_id)
    res = await db.execute(stmt)
    submissions = list(res.scalars().all())
    
    if submissions:
        # Check permissions on the first item
        sub = submissions[0]
        # Fetch interview to check ownership
        from app.interviews.service import interview_service
        interview = await interview_service.get_interview_by_id(db, interview_id)
        if interview:
            if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
                if current_user.id != interview.candidate_id:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
                    
    return submissions
