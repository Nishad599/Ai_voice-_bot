import uuid
import base64
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.models import User
from app.resumes.service import resume_service
from app.interviews.models import Interview, InterviewQuestion, InterviewType, InterviewStatus, RoundType
from app.interviews.schemas import InterviewCreate, AnswerSubmit
from app.interviews.orchestrator import interview_orchestrator
from app.utils.exceptions import NotFoundException, BadRequestException, ForbiddenException

class InterviewService:
    """Service to manage interview creation, session starting, and answer submissions."""

    async def get_interview_by_id(self, db: AsyncSession, interview_id: uuid.UUID) -> Optional[Interview]:
        """Fetch interview by primary key ID with eager-loaded resume."""
        stmt = select(Interview).options(selectinload(Interview.resume)).where(Interview.id == interview_id, Interview.is_deleted == False)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_candidate_interviews(
        self, db: AsyncSession, candidate_id: uuid.UUID
    ) -> List[Interview]:
        """List all interviews configured by or for a candidate."""
        stmt = select(Interview).options(selectinload(Interview.resume)).where(
            Interview.candidate_id == candidate_id,
            Interview.is_deleted == False
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def list_all_interviews(self, db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Interview]:
        """List all interviews. Restricted to recruiter/admin."""
        stmt = select(Interview).options(selectinload(Interview.resume)).where(Interview.is_deleted == False).offset(skip).limit(limit)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def create_interview(
        self, db: AsyncSession, candidate_id: uuid.UUID, schema: InterviewCreate
    ) -> Interview:
        """Create a new interview and initialize its rounds."""
        # 1. Resolve resume (either provided, or the candidate's last uploaded)
        resume_id = schema.resume_id
        if not resume_id:
            user_resume = await resume_service.get_resume_by_user_id(db, candidate_id)
            if user_resume:
                resume_id = user_resume.id

        new_interview = Interview(
            candidate_id=candidate_id,
            resume_id=resume_id,
            interview_type=schema.interview_type,
            difficulty=schema.difficulty,
            domain=schema.domain,
            job_role=schema.job_role,
            duration_minutes=schema.duration_minutes,
            status=InterviewStatus.CREATED
        )

        # 2. Populate round configurations
        interview_orchestrator.initialize_rounds(new_interview)
        
        db.add(new_interview)
        await db.flush()
        await db.refresh(new_interview)
        return new_interview

    async def start_interview_session(
        self, db: AsyncSession, interview_id: uuid.UUID, current_user: Any
    ) -> Dict[str, Any]:
        """Mark the interview as running and generate the first question."""
        interview = await self.get_interview_by_id(db, interview_id)
        if not interview:
            raise NotFoundException("Interview not found")
        
        from app.auth.models import UserRole
        if interview.candidate_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise ForbiddenException("You are not authorized to start this interview session")

        if interview.status == InterviewStatus.COMPLETED:
            raise BadRequestException("This interview has already been completed")

        if interview.status == InterviewStatus.CREATED:
            interview.status = InterviewStatus.RUNNING
            await db.flush()

        # Check if we already have questions generated (resuming session)
        stmt = (
            select(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview_id)
            .order_by(InterviewQuestion.question_index.desc())
        )
        res = await db.execute(stmt)
        latest_question = res.scalars().first()

        from app.ai.tts_client import tts_client

        if latest_question and not latest_question.candidate_answer:
            # Resume session with active unanswered question
            audio_response = b""
            try:
                audio_response = await tts_client.text_to_speech(
                    text=latest_question.question_text,
                    voice="af_bella",
                    response_format="mp3"
                )
            except Exception as e:
                print(f"Warning: Failed to generate TTS audio on resume: {e}")

            return {
                "interview_id": interview.id,
                "welcome_message": "Resuming your interview session.",
                "first_question": latest_question.question_text,
                "round_type": latest_question.round_type,
                "rounds_config": interview.rounds_config,
                "first_question_audio": base64.b64encode(audio_response).decode("utf-8") if audio_response else ""
            }

        # Otherwise, generate first question
        first_question = await interview_orchestrator.get_next_question(db, interview)
        
        audio_response = b""
        try:
            audio_response = await tts_client.text_to_speech(
                text=first_question,
                voice="af_bella",
                response_format="mp3"
            )
        except Exception as e:
            print(f"Warning: Failed to generate TTS audio on start: {e}")

        return {
            "interview_id": interview.id,
            "welcome_message": "Welcome to the interview platform! Let's get started.",
            "first_question": first_question,
            "round_type": interview.current_round,
            "rounds_config": interview.rounds_config,
            "first_question_audio": base64.b64encode(audio_response).decode("utf-8") if audio_response else ""
        }

    async def submit_answer(
        self, db: AsyncSession, interview_id: uuid.UUID, current_user: Any, schema: AnswerSubmit
    ) -> Dict[str, Any]:
        """Submit an answer to the current question, evaluate it, and get the next question."""
        interview = await self.get_interview_by_id(db, interview_id)
        if not interview:
            raise NotFoundException("Interview not found")

        from app.auth.models import UserRole
        if interview.candidate_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise ForbiddenException("Access denied")

        if interview.status != InterviewStatus.RUNNING:
            raise BadRequestException("This interview is not actively running")

        # 1. Fetch current unanswered question (last question index)
        stmt = (
            select(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview_id)
            .order_by(InterviewQuestion.question_index.desc())
        )
        res = await db.execute(stmt)
        current_question = res.scalars().first()

        if not current_question or current_question.candidate_answer:
            # After coding final submit — advance to next round
            meta = interview.session_metadata or {}
            if meta.get("coding_submitted"):
                interview.session_metadata = {**meta, "coding_submitted": False}
                next_question = await interview_orchestrator.get_next_question(db, interview)
                is_completed = interview.status == InterviewStatus.COMPLETED
                return {
                    "next_question": next_question,
                    "round_type": interview.current_round,
                    "is_completed": is_completed
                }
            raise BadRequestException("No active question to answer. Please request next question first.")

        # 2. Evaluate answer
        await interview_orchestrator.evaluate_answer(db, interview, current_question, schema.answer_text)

        # 3. Generate next question or conclude
        next_question = await interview_orchestrator.get_next_question(db, interview)
        is_completed = interview.status == InterviewStatus.COMPLETED

        return {
            "next_question": next_question,
            "round_type": interview.current_round,
            "is_completed": is_completed
        }

    async def delete_interview(self, db: AsyncSession, interview_id: uuid.UUID) -> bool:
        """Soft delete an interview."""
        interview = await self.get_interview_by_id(db, interview_id)
        if not interview:
            return False
        interview.is_deleted = True
        await db.flush()
        return True

interview_service = InterviewService()
