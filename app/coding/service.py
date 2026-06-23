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

    async def _get_interview_and_validate(self, db: AsyncSession, interview_id: uuid.UUID, current_user: Any) -> Interview:
        """Shared validation for run/submit."""
        stmt_int = select(Interview).where(Interview.id == interview_id, Interview.is_deleted == False)
        res_int = await db.execute(stmt_int)
        interview = res_int.scalar_one_or_none()
        
        if not interview:
            raise NotFoundException("Interview not found")
        
        from app.auth.models import UserRole
        if interview.candidate_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise ForbiddenException("Access denied")
        if interview.status != InterviewStatus.RUNNING:
            raise BadRequestException("Interview session is not running")
        return interview

    def _get_test_cases(self, interview: Interview) -> list:
        """Pull test cases from session_metadata (set by orchestrator)."""
        meta = interview.session_metadata or {}
        return meta.get("coding_test_cases", [])

    async def run_code_only(
        self,
        db: AsyncSession,
        interview_id: uuid.UUID,
        current_user: Any,
        schema: CodingSubmissionCreate
    ) -> Dict[str, Any]:
        """
        Run code against test cases WITHOUT saving a submission.
        For test/debug runs before final submit.
        """
        interview = await self._get_interview_and_validate(db, interview_id, current_user)
        test_cases = self._get_test_cases(interview)
        print(f"DEBUG test_cases={test_cases}")

        sandbox_res = await sandbox_manager.execute(
            code=schema.code,
            language=schema.language,
            test_cases=test_cases,
        )

        # Compute pass/fail from test_results
        test_results = sandbox_res.get("test_results", [])
        passed = sum(1 for t in test_results if t.get("passed"))
        total = len(test_results)

        return {
            "stdout": sandbox_res.get("stdout", ""),
            "stderr": sandbox_res.get("stderr", ""),
            "exit_code": sandbox_res.get("exit_code", -1),
            "timed_out": sandbox_res.get("timed_out", False),
            "error": sandbox_res.get("error"),
            "test_results": test_results,
            "passed_test_cases": passed,
            "total_test_cases": total,
        }

    async def submit_solution(
        self,
        db: AsyncSession,
        interview_id: uuid.UUID,
        current_user: Any,
        schema: CodingSubmissionCreate
    ) -> CodingSubmission:
        """
        Final submission: runs code, AI review, records submission,
        binds score/feedback to interview question.
        Does NOT auto-advance round — the WS follow-up handles that.
        """
        interview = await self._get_interview_and_validate(db, interview_id, current_user)

        # Get challenge details
        question = None
        question_title = "Dynamic Coding Challenge"
        question_description = ""
        test_cases = self._get_test_cases(interview)
        
        if schema.question_id:
            question = await self.get_question_by_id(db, schema.question_id)
            if question:
                question_title = question.title
                question_description = question.description
                if question.test_cases:
                    test_cases = question.test_cases

        # If no catalog question, pull challenge text from interview question
        if not question:
            stmt_iq = select(InterviewQuestion).where(
                InterviewQuestion.interview_id == interview_id,
                InterviewQuestion.round_type == RoundType.CODING
            ).order_by(InterviewQuestion.question_index.desc())
            res_iq = await db.execute(stmt_iq)
            active_q = res_iq.scalars().first()
            if active_q:
                question_description = active_q.question_text

        # Run in sandbox
        sandbox_res = await sandbox_manager.execute(
            code=schema.code,
            language=schema.language,
            test_cases=test_cases,
        )

        # Compute pass/fail
        test_results = sandbox_res.get("test_results", [])
        passed = sum(1 for t in test_results if t.get("passed"))
        total = len(test_results)

        # Determine status
        if sandbox_res.get("error"):
            exec_status = sandbox_res["error"]
        elif sandbox_res.get("timed_out"):
            exec_status = "TIMEOUT"
        elif sandbox_res.get("exit_code", -1) != 0:
            exec_status = "RUNTIME_ERROR"
        elif total > 0 and passed == total:
            exec_status = "SUCCESS"
        elif total > 0:
            exec_status = "PARTIAL"
        else:
            exec_status = "EXECUTED"

        # AI Code Evaluation
        ai_res = await coding_evaluator.evaluate_submission(
            question_title=question_title,
            question_description=question_description,
            language=schema.language,
            code=schema.code,
            sandbox_result={
                "status": exec_status,
                "passed_test_cases": passed,
                "total_test_cases": total,
                "error_message": sandbox_res.get("stderr", ""),
                "runtime_ms": 0,
            }
        )

        # Create submission record
        submission = CodingSubmission(
            interview_id=interview_id,
            question_id=schema.question_id,
            language=schema.language,
            code=schema.code,
            status=exec_status,
            passed_test_cases=passed,
            total_test_cases=total,
            runtime_ms=0.0,
            memory_mb=0.0,
            error_message=sandbox_res.get("stderr", ""),
            ai_review=ai_res,
            score=float(ai_res.get("overall", 0)) / 10.0
        )
        db.add(submission)

        # Bind to interview question
        stmt_q = select(InterviewQuestion).where(
            InterviewQuestion.interview_id == interview_id,
            InterviewQuestion.round_type == RoundType.CODING
        ).order_by(InterviewQuestion.question_index.desc())
        res_q = await db.execute(stmt_q)
        interview_question = res_q.scalars().first()

        feedback_summary = (
            f"### Execution Status: {exec_status}\n"
            f"**Passed Test Cases**: {passed}/{total}\n"
            f"**Time Complexity**: {ai_res.get('complexity', {}).get('time', 'N/A')}\n"
            f"**Space Complexity**: {ai_res.get('complexity', {}).get('space', 'N/A')}\n\n"
            f"### Review Feedback\n{ai_res.get('feedback')}"
        )

        if interview_question:
            interview_question.candidate_answer = f"```\n{schema.code}\n```"
            interview_question.score = submission.score
            interview_question.evaluator_feedback = feedback_summary
            interview_question.evaluation_metadata = {
                "sandbox_metrics": {"status": exec_status, "passed": passed, "total": total},
                "ai_breakdown": ai_res
            }
        else:
            interview_question = InterviewQuestion(
                interview_id=interview_id,
                round_type=RoundType.CODING,
                question_text=question_description,
                candidate_answer=f"```\n{schema.code}\n```",
                score=submission.score,
                evaluator_feedback=feedback_summary,
                evaluation_metadata={
                    "sandbox_metrics": {"status": exec_status, "passed": passed, "total": total},
                    "ai_breakdown": ai_res
                },
                question_index=1
            )
            db.add(interview_question)

        # Mark coding round as complete so orchestrator advances to next round
        interview.current_round_question_count = interview.current_round_question_limit
        interview.session_metadata = {
            **(interview.session_metadata or {}),
            "coding_submitted": True,
        }

        await db.flush()
        await db.refresh(submission)

        return submission

coding_service = CodingService()
