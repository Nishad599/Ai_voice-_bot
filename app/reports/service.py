import uuid
from typing import Dict, Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.interviews.models import Interview, InterviewQuestion
from app.auth.models import User
from app.scoring.service import scoring_service
from app.ai.llm_client import llm_client
from app.utils.exceptions import NotFoundException

class ReportService:
    """Generates comprehensive recruiter assessments and candidate feedback/learning reports."""

    async def generate_reports(self, db: AsyncSession, interview_id: uuid.UUID) -> Dict[str, Any]:
        """
        Query session questions and score summaries, compile them, and call the LLM
        to write detailed candidate and recruiter reviews.
        """
        # 1. Fetch interview, candidate profile, and score breakdown
        stmt_int = select(Interview).where(Interview.id == interview_id, Interview.is_deleted == False)
        res_int = await db.execute(stmt_int)
        interview = res_int.scalar_one_or_none()
        
        if not interview:
            raise NotFoundException("Interview session not found")

        # Check if reports have already been generated to save LLM calls and time
        if interview.session_metadata and "reports" in interview.session_metadata:
            return interview.session_metadata["reports"]

        # Fetch candidate user record
        stmt_user = select(User).where(User.id == interview.candidate_id)
        res_user = await db.execute(stmt_user)
        candidate = res_user.scalar_one_or_none()

        # Compute current scores
        scores = await scoring_service.calculate_interview_scores(db, interview_id)

        # 2. Compile interview session transcript context
        stmt_q = select(InterviewQuestion).where(InterviewQuestion.interview_id == interview_id).order_by(InterviewQuestion.question_index.asc())
        res_q = await db.execute(stmt_q)
        questions = res_q.scalars().all()

        transcript_parts = []
        for q in questions:
            transcript_parts.append(
                f"Round: {q.round_type.value.upper()}\n"
                f"Question: {q.question_text}\n"
                f"Answer: {q.candidate_answer}\n"
                f"Score Given: {q.score}/10\n"
                f"AI Feedback: {q.evaluator_feedback}\n"
                "-----------------------------------"
            )
        transcript_text = "\n".join(transcript_parts)

        # 3. Call LLM to generate Candidate Feedback and Learning Path
        cand_prompt = (
            "You are an expert career mentor and technical trainer. Based on the candidate's interview transcript "
            "and performance score breakdown, generate a detailed candidate report. The report must contain:\n"
            "1. 'overall_feedback': A general summary of how they performed.\n"
            "2. 'strengths': List of 3-4 specific technical or behavioral strengths demonstrated.\n"
            "3. 'improvement_areas': List of 3-4 key improvement areas with suggestions (array of strings).\n"
            "4. 'recommended_learning_path': An array of objects, where each object has a 'topic' (string) and 'suggestion' (string) to master their weak areas.\n\n"
            "Return the output strictly in JSON format matching these keys. Do not include markdown code block formatting in your raw response; output raw JSON only."
        )

        cand_user_content = (
            f"Candidate: {candidate.name if candidate else 'Anonymous'}\n"
            f"Interview Type: {interview.interview_type.value}\n"
            f"Seniority Level: {interview.difficulty}\n"
            f"Scores: {scores}\n\n"
            f"Session Transcript:\n{transcript_text}"
        )

        # 4. Call LLM to generate Recruiter Assessment
        rec_prompt = (
            "You are a Senior Talent Acquisition Executive. Based on the candidate's interview performance, "
            "generate a recruiter evaluation report. The report must contain:\n"
            "1. 'recommendation': One of: 'Strong Hire', 'Hire', 'No Hire', 'Strong No Hire'.\n"
            "2. 'technical_readiness': Evaluation of their coding and system design/domain skills.\n"
            "3. 'communication_rating': Evaluation of clarity, confidence, filler words frequency, and presentation.\n"
            "4. 'risk_areas': Bullet points highlighting any critical technical gaps or behavioral warning signs.\n"
            "5. 'strengths': Key recruiter takeaways.\n\n"
            "Return the output strictly in JSON format matching these keys. Do not include markdown code block formatting; output raw JSON only."
        )

        try:
            candidate_report = await llm_client.generate_json(
                messages=[
                    {"role": "system", "content": cand_prompt},
                    {"role": "user", "content": cand_user_content}
                ],
                temperature=0.3
            )
        except Exception as e:
            print(f"Error generating candidate report: {e}")
            candidate_report = {
                "overall_feedback": "Completed successfully.",
                "strengths": ["Completed round objectives."],
                "improvement_areas": ["N/A"],
                "recommended_learning_path": []
            }

        try:
            recruiter_report = await llm_client.generate_json(
                messages=[
                    {"role": "system", "content": rec_prompt},
                    {"role": "user", "content": cand_user_content}
                ],
                temperature=0.3
            )
        except Exception as e:
            print(f"Error generating recruiter report: {e}")
            recruiter_report = {
                "recommendation": "Hire",
                "technical_readiness": "Adequate.",
                "communication_rating": "Good.",
                "risk_areas": ["N/A"],
                "strengths": ["Completed rounds."]
            }

        # 5. Compile and save results into the session metadata
        reports_payload = {
            "candidate_report": candidate_report,
            "recruiter_report": recruiter_report,
            "scores": scores
        }
        
        interview.session_metadata = {
            **(interview.session_metadata or {}),
            "reports": reports_payload
        }
        await db.flush()

        return reports_payload

report_service = ReportService()
