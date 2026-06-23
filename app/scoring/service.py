import uuid
from typing import Dict, Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.interviews.models import Interview, InterviewQuestion, RoundType, InterviewStatus
from app.coding.models import CodingSubmission
from app.utils.exceptions import NotFoundException

class ScoringService:
    """Calculates categories scores and weighted overall interview performance scores."""

    async def calculate_interview_scores(self, db: AsyncSession, interview_id: uuid.UUID) -> Dict[str, Any]:
        """
        Scan all answered questions, compute scores by category, apply weights:
        - Technical: 40% (Technical + Managerial questions average)
        - Coding: 30% (Coding questions average/submission score)
        - Communication: 15% (Clarity & confidence verbal metrics average)
        - HR: 15% (HR questions average)
        """
        # 1. Fetch interview
        stmt_int = select(Interview).where(Interview.id == interview_id, Interview.is_deleted == False)
        res_int = await db.execute(stmt_int)
        interview = res_int.scalar_one_or_none()
        
        if not interview:
            raise NotFoundException("Interview session not found")

        # 2. Fetch all questions
        stmt_q = select(InterviewQuestion).where(InterviewQuestion.interview_id == interview_id)
        res_q = await db.execute(stmt_q)
        questions = res_q.scalars().all()

        # Score accumulations
        tech_scores = []
        coding_scores = []
        hr_scores = []
        comm_scores = []

        for q in questions:
            # Skip empty unanswered questions
            if not q.candidate_answer:
                continue

            # Accumulate scores by round type
            if q.round_type in [RoundType.TECHNICAL, RoundType.MANAGERIAL]:
                tech_scores.append(q.score)
            elif q.round_type == RoundType.CODING:
                coding_scores.append(q.score)
            elif q.round_type == RoundType.HR:
                hr_scores.append(q.score)

            # Accumulate communication analysis clarity rating if available
            # The LLM outputs 'analysis' which is saved directly as evaluation_metadata
            comm_analysis = q.evaluation_metadata
            if comm_analysis and "clarity" in comm_analysis:
                # scale clarity rating (1-5) to 0-10 scale
                clarity = float(comm_analysis.get("clarity", 5.0)) * 2.0
                confidence = float(comm_analysis.get("confidence", 5.0)) * 2.0
                comm_scores.append((clarity + confidence) / 2.0)

        # 3. Calculate category averages
        tech_avg = sum(tech_scores) / len(tech_scores) if tech_scores else 0.0
        coding_avg = sum(coding_scores) / len(coding_scores) if coding_scores else 0.0
        hr_avg = sum(hr_scores) / len(hr_scores) if hr_scores else 0.0
        comm_avg = sum(comm_scores) / len(comm_scores) if comm_scores else 0.0

        # Adjust weights based on what was actually tested and answered
        # Standard weights
        w_tech = 0.40
        w_coding = 0.30
        w_comm = 0.15
        w_hr = 0.15

        # Zero out weights of untested/unanswered areas, and normalize weights
        if not tech_scores:  # No technical questions answered
            w_tech = 0.0
        if not coding_scores:  # No coding questions answered
            w_coding = 0.0
        if not hr_scores:  # No HR questions answered
            w_hr = 0.0
        if not comm_scores:  # No communication data
            w_comm = 0.0

        total_weight = w_tech + w_coding + w_comm + w_hr
        if total_weight > 0:
            # Re-normalize so weights sum to 1.0
            w_tech /= total_weight
            w_coding /= total_weight
            w_comm /= total_weight
            w_hr /= total_weight
        else:
            # Fallback: all zeros, use equal weight for what was attempted
            if tech_scores:
                w_tech = 0.5
            if comm_scores:
                w_comm = 0.5 if not tech_scores else 0.0

        # 4. Compute overall score
        overall = (
            (tech_avg * w_tech) +
            (coding_avg * w_coding) +
            (comm_avg * w_comm) +
            (hr_avg * w_hr)
        )

        breakdown = {
            "technical": round(tech_avg, 2),
            "coding": round(coding_avg, 2),
            "communication": round(comm_avg, 2),
            "hr": round(hr_avg, 2),
            "overall": round(overall, 2)
        }

        # 5. Persist scores back to the Interview table
        interview.overall_score = breakdown["overall"]
        if interview.status == InterviewStatus.RUNNING:
            interview.status = InterviewStatus.COMPLETED
            
        await db.flush()
        return breakdown

scoring_service = ScoringService()
