import uuid
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.auth.models import User, UserRole
from app.auth.dependencies import get_current_user, require_recruiter
from app.reports.service import report_service
from app.interviews.service import interview_service
from app.utils.responses import success_response

router = APIRouter(prefix="/reports", tags=["Reports & Evaluation"])

@router.post("/{interview_id}/generate")
async def generate_reports(
    interview_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Generate both Candidate and Recruiter evaluation reports for a completed interview."""
    interview = await interview_service.get_interview_by_id(db, interview_id)
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

    # Authorize: candidate owner or admin/recruiter
    if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
        if current_user.id != interview.candidate_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    reports = await report_service.generate_reports(db, interview_id)
    return success_response(data=reports, message="Evaluation reports generated successfully")

@router.get("/{interview_id}/candidate")
async def get_candidate_report(
    interview_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Fetch the candidate-facing evaluation report and recommended learning path."""
    interview = await interview_service.get_interview_by_id(db, interview_id)
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

    if current_user.role != UserRole.ADMIN and current_user.role != UserRole.RECRUITER:
        if current_user.id != interview.candidate_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    reports = interview.session_metadata.get("reports", {})
    candidate_report = reports.get("candidate_report")
    scores = reports.get("scores")

    if not candidate_report:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evaluation reports have not been generated yet. Please generate them first."
        )

    return {
        "scores": scores,
        "candidate_report": candidate_report
    }

@router.get("/{interview_id}/recruiter")
async def get_recruiter_report(
    interview_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_recruiter)
) -> Any:
    """Fetch the recruiter-facing candidate evaluation report. Restricted to recruiters/admins."""
    interview = await interview_service.get_interview_by_id(db, interview_id)
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

    reports = interview.session_metadata.get("reports", {})
    recruiter_report = reports.get("recruiter_report")
    scores = reports.get("scores")

    if not recruiter_report:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evaluation reports have not been generated yet. Please trigger generation."
        )

    return {
        "scores": scores,
        "recruiter_report": recruiter_report
    }
