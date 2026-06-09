import uuid
from typing import List, Optional, Dict, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.coding.models import CodingQuestion, CodingSubmission
from app.coding.schemas import CodingQuestionCreate, CodingSubmissionCreate
from app.coding.sandbox import sandbox_manager
from app.coding.evaluator import coding_evaluator
from app.interviews.models import Interview, InterviewQuestion, InterviewStatus, RoundType
from app.utils.exceptions import NotFoundException, BadRequestException, ForbiddenException

class CodingService:
    """Service to handle coding challenge catalog and candidate solution submissions."""

    async def get_question_by_id(self, db: AsyncSession, question_id: uuid.UUID) -> Optional[CodingQuestion]:
        """Fetch coding question by ID."""
        stmt = select(CodingQuestion).where(CodingQuestion.id == question_id, CodingQuestion.is_deleted == False)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_questions(self, db: AsyncSession, difficulty: Optional[str] = None) -> List[CodingQuestion]:
        """List all active coding questions, optionally filtered by difficulty."""
        stmt = select(CodingQuestion).where(CodingQuestion.is_deleted == False)
        if difficulty:
            stmt = stmt.where(CodingQuestion.difficulty == difficulty)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def create_coding_question(self, db: AsyncSession, schema: CodingQuestionCreate) -> CodingQuestion:
        """Create a new coding question challenge in the database catalog."""
        new_q = CodingQuestion(
            title=schema.title,
            description=schema.description,
            difficulty=schema.difficulty,
            starter_code=schema.starter_code,
            test_cases=schema.test_cases
        )
        db.add(new_q)
        await db.flush()
        await db.refresh(new_q)
        return new_q

    async def submit_solution(
        self,
        db: AsyncSession,
        interview_id: uuid.UUID,
        current_user: Any,
        schema: CodingSubmissionCreate
    ) -> CodingSubmission:
        """
        Run solution submission: runs code inside Docker sandbox, executes AI review,
        records submission, and binds score/feedback back to active interview round.
        """
        # 1. Fetch and validate interview
        stmt_int = select(Interview).where(Interview.id == interview_id, Interview.is_deleted == False)
        res_int = await db.execute(stmt_int)
        interview = res_int.scalar_one_or_none()
        
        if not interview:
            raise NotFoundException("Interview not found")
        
        # Check ownership or admin override
        from app.auth.models import UserRole
        if interview.candidate_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise ForbiddenException("Access denied")
        if interview.status != InterviewStatus.RUNNING:
            raise BadRequestException("Interview session is not running")

        # 2. Fetch coding question challenge
        question = await self.get_question_by_id(db, schema.question_id)
        if not question:
            raise NotFoundException("Coding challenge not found")

        # Extract entrypoint function name (usually defined in question metadata or title)
        # We can extract it from the description or have a helper.
        # Let's write a simple regex or check:
        # e.g., if Python starter code has `def two_sum(...)`, function name is `two_sum`
        entrypoint = "solution"
        starter_py = question.starter_code.get("python", "")
        if "def " in starter_py:
            try:
                entrypoint = starter_py.split("def ")[1].split("(")[0].strip()
            except Exception:
                pass

        # 3. Securely run code in Docker Sandbox
        sandbox_res = await sandbox_manager.execute_code(
            language=schema.language,
            code=schema.code,
            test_cases=question.test_cases,
            entrypoint=entrypoint
        )

        # 4. Run AI Code Evaluation
        ai_res = await coding_evaluator.evaluate_submission(
            question_title=question.title,
            question_description=question.description,
            language=schema.language,
            code=schema.code,
            sandbox_result=sandbox_res
        )

        # 5. Create CodingSubmission entry in DB
        submission = CodingSubmission(
            interview_id=interview_id,
            question_id=schema.question_id,
            language=schema.language,
            code=schema.code,
            status=sandbox_res.get("status", "RUNTIME_ERROR"),
            passed_test_cases=sandbox_res.get("passed_test_cases", 0),
            total_test_cases=sandbox_res.get("total_test_cases", 0),
            runtime_ms=sandbox_res.get("runtime_ms", 0.0),
            memory_mb=sandbox_res.get("memory_mb", 0.0),
            error_message=sandbox_res.get("error_message", ""),
            ai_review=ai_res,
            # Normalize overall AI score (0-100) to standard 0-10 scale
            score=float(ai_res.get("overall", 0)) / 10.0
        )
        db.add(submission)

        # 6. Bind/Update the active InterviewQuestion for the CODING round
        # Look for the last unanswered question or create/update the active coding question
        stmt_q = select(InterviewQuestion).where(
            InterviewQuestion.interview_id == interview_id,
            InterviewQuestion.round_type == RoundType.CODING
        ).order_by(InterviewQuestion.question_index.desc())
        res_q = await db.execute(stmt_q)
        interview_question = res_q.scalars().first()

        feedback_summary = (
            f"### Execution Status: {submission.status}\n"
            f"**Passed Test Cases**: {submission.passed_test_cases}/{submission.total_test_cases}\n"
            f"**Time Complexity**: {ai_res.get('complexity', {}).get('time', 'N/A')}\n"
            f"**Space Complexity**: {ai_res.get('complexity', {}).get('space', 'N/A')}\n\n"
            f"### Review Feedback\n{ai_res.get('feedback')}"
        )

        if interview_question:
            # Update the existing placeholder question
            interview_question.candidate_answer = f"```\n{schema.code}\n```"
            interview_question.score = submission.score
            interview_question.evaluator_feedback = feedback_summary
            interview_question.evaluation_metadata = {
                "sandbox_metrics": sandbox_res,
                "ai_breakdown": ai_res
            }
        else:
            # Fallback if somehow there was no active coding question placeholder
            interview_question = InterviewQuestion(
                interview_id=interview_id,
                round_type=RoundType.CODING,
                question_text=question.description,
                candidate_answer=f"```\n{schema.code}\n```",
                score=submission.score,
                evaluator_feedback=feedback_summary,
                evaluation_metadata={
                    "sandbox_metrics": sandbox_res,
                    "ai_breakdown": ai_res
                },
                question_index=1
            )
            db.add(interview_question)

        # Advance interview state manually for coding round completion
        interview.current_round_question_count = interview.current_round_question_limit
        await db.flush()
        await db.refresh(submission)

        return submission

coding_service = CodingService()
