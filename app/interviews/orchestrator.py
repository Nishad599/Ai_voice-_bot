import asyncio
import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.interviews.models import Interview, InterviewQuestion, InterviewType, InterviewStatus, RoundType
from app.interviews.agents.technical import technical_agent
from app.interviews.agents.hr import hr_agent
from app.interviews.agents.managerial import managerial_agent
from app.ai.llm_client import llm_client


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _should_follow_up(
    question_text: str,
    answer_text: str,
    round_type: RoundType,
    follow_ups_used: int,
    max_follow_ups: int = 1,
) -> bool:
    """Ask the LLM whether the candidate's answer deserves a follow-up probe."""
    if follow_ups_used >= max_follow_ups:
        return False
    if round_type in (RoundType.INTRODUCTION, RoundType.CONCLUSION, RoundType.CODING):
        return False

    prompt = (
        "You are evaluating a candidate's interview answer.\n"
        f"Question: {question_text}\n"
        f"Answer: {answer_text}\n\n"
        "Decide if the answer is vague, incomplete, or mentions something worth probing deeper. "
        "Reply with a single word: YES or NO."
    )
    try:
        decision = await llm_client.generate(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=5,
        )
        return "YES" in decision.upper()
    except Exception:
        return False


async def _generate_follow_up(
    question_text: str,
    answer_text: str,
    round_type: RoundType,
    skills: List[str],
) -> str:
    """Generate a targeted follow-up question based on the candidate's answer."""
    skills_str = ", ".join(skills) if skills else "software engineering"
    system = (
        "You are a sharp interviewer who just heard the candidate's answer. "
        "Ask ONE concise follow-up question that digs deeper into what they said — "
        "probe for specifics, edge cases, or reasoning. "
        "Output ONLY the follow-up question, nothing else."
    )
    user = (
        f"Original question: {question_text}\n"
        f"Candidate answered: {answer_text}\n"
        f"Their skills include: {skills_str}"
    )
    try:
        follow_up = await llm_client.generate(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.7,
            max_tokens=128,
        )
        return follow_up.strip()
    except Exception:
        return "Could you elaborate on that a bit more?"


async def _evaluate_answer(
    question: InterviewQuestion,
    answer_text: str,
) -> Dict[str, Any]:
    """Run LLM evaluation and return score + feedback dict."""
    if question.round_type in (RoundType.INTRODUCTION, RoundType.CONCLUSION):
        return {"score": 10.0, "feedback": "Acknowledged.", "analysis": {}}

    system = (
        "You are an expert interviewer. Evaluate the candidate's answer and return ONLY raw JSON "
        "(no markdown) with keys: 'score' (float 0-10), 'feedback' (string), "
        "'analysis' (object with 'clarity' int 1-5, 'depth' int 1-5, 'filler_words_detected' bool)."
    )
    user = f"Question: {question.question_text}\nAnswer: {answer_text}"
    try:
        result = await llm_client.generate_json(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.1,
        )
        return result
    except Exception:
        return {"score": 5.0, "feedback": "Could not evaluate automatically.", "analysis": {}}


async def _generate_coding_challenge(difficulty: str, skills: List[str]) -> str:
    """Dynamically generate a coding challenge tailored to difficulty and skills."""
    skills_str = ", ".join(skills[:5]) if skills else "Python, algorithms"
    system = (
        "You are a technical interviewer creating a coding challenge. "
        "Output ONLY the problem statement — no solution, no hints, no extra text. "
        "Format: function signature on first line, then description, then 2-3 examples."
    )
    user = (
        f"Create a '{difficulty}' level coding challenge for a candidate with skills: {skills_str}. "
        "It should be solvable in 15-20 minutes. Make it practical and realistic."
    )
    try:
        challenge = await llm_client.generate(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.8,
            max_tokens=400,
        )
        return challenge.strip()
    except Exception:
        return (
            "Write a function `two_sum(nums: list[int], target: int) -> list[int]` "
            "that returns indices of two numbers adding up to target.\n"
            "Example: two_sum([2,7,11,15], 9) → [0,1]"
        )


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

class InterviewOrchestrator:
    """
    Manages the interview state machine with:
    - Parallel answer evaluation + next question generation
    - Intelligent follow-up probing
    - Dynamic coding challenge generation
    - Human-like pacing signals
    """

    def initialize_rounds(self, interview: Interview) -> None:
        """Set up the rounds sequence based on interview type."""
        rounds = [RoundType.INTRODUCTION]

        if interview.interview_type == InterviewType.TECHNICAL:
            rounds.append(RoundType.TECHNICAL)
        elif interview.interview_type == InterviewType.CODING:
            rounds.append(RoundType.CODING)
        elif interview.interview_type == InterviewType.HR:
            rounds.append(RoundType.HR)
        elif interview.interview_type == InterviewType.MANAGERIAL:
            rounds.append(RoundType.MANAGERIAL)
        elif interview.interview_type == InterviewType.MIXED:
            rounds.extend([
                RoundType.TECHNICAL,
                RoundType.CODING,
                RoundType.HR,
                RoundType.MANAGERIAL,
            ])

        rounds.append(RoundType.CONCLUSION)
        interview.rounds_config = [r.value for r in rounds]
        interview.current_round = RoundType.INTRODUCTION
        interview.current_round_question_limit = 1
        interview.current_round_question_count = 0

        # Track follow-ups per round in metadata
        if not interview.session_metadata:
            interview.session_metadata = {}
        interview.session_metadata["follow_ups_used"] = 0
        interview.session_metadata["last_question_text"] = ""
        interview.session_metadata["last_answer_text"] = ""

    async def get_next_question(self, db: AsyncSession, interview: Interview) -> str:
        """
        Determine and generate the next question or follow-up.
        Transitions rounds when limits are reached.
        """
        # Load full chat history
        stmt = (
            select(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview.id)
            .order_by(InterviewQuestion.question_index.asc())
        )
        res = await db.execute(stmt)
        questions = res.scalars().all()

        chat_history = []
        for q in questions:
            chat_history.append({"role": "assistant", "content": q.question_text})
            if q.candidate_answer:
                chat_history.append({"role": "user", "content": q.candidate_answer})

        # Check if we should follow up on the last answer
        meta = interview.session_metadata or {}
        follow_ups_used = meta.get("follow_ups_used", 0)
        last_question = meta.get("last_question_text", "")
        last_answer = meta.get("last_answer_text", "")

        if last_answer and last_question:
            should_probe = await _should_follow_up(
                question_text=last_question,
                answer_text=last_answer,
                round_type=interview.current_round,
                follow_ups_used=follow_ups_used,
            )
            if should_probe:
                skills = interview.resume.skills if interview.resume else []
                follow_up = await _generate_follow_up(
                    question_text=last_question,
                    answer_text=last_answer,
                    round_type=interview.current_round,
                    skills=skills,
                )
                # Save follow-up as a question (doesn't count toward round limit)
                db_q = InterviewQuestion(
                    interview_id=interview.id,
                    round_type=interview.current_round,
                    question_text=follow_up,
                    question_index=len(questions) + 1,
                )
                db.add(db_q)
                interview.session_metadata = {
                    **meta,
                    "follow_ups_used": follow_ups_used + 1,
                    "last_question_text": follow_up,
                    "last_answer_text": "",
                }
                await db.flush()
                return follow_up

        # Reset follow-up counter for new main question
        interview.session_metadata = {
            **meta,
            "follow_ups_used": 0,
            "last_answer_text": "",
        }

        # Transition round if question limit reached
        if interview.current_round_question_count >= interview.current_round_question_limit:
            current_idx = interview.rounds_config.index(interview.current_round.value)
            next_idx = current_idx + 1

            if next_idx < len(interview.rounds_config):
                interview.current_round = RoundType(interview.rounds_config[next_idx])
                interview.current_round_question_count = 0

                if interview.current_round in (RoundType.INTRODUCTION, RoundType.CONCLUSION):
                    interview.current_round_question_limit = 1
                elif interview.current_round == RoundType.CODING:
                    interview.current_round_question_limit = 1
                else:
                    interview.current_round_question_limit = 3
            else:
                interview.status = InterviewStatus.COMPLETED
                return "That brings us to the end of our interview. Thank you so much for your time today — we'll be in touch soon!"

        # Generate question for current round
        question_text = await self._generate_for_round(interview, chat_history)

        # Save to DB
        db_q = InterviewQuestion(
            interview_id=interview.id,
            round_type=interview.current_round,
            question_text=question_text,
            question_index=len(questions) + 1,
        )
        db.add(db_q)
        interview.current_round_question_count += 1
        interview.session_metadata = {
            **(interview.session_metadata or {}),
            "last_question_text": question_text,
            "last_answer_text": "",
        }
        await db.flush()
        return question_text

    async def _generate_for_round(
        self, interview: Interview, chat_history: List[Dict]
    ) -> str:
        """Route to the correct generator based on current round."""
        round_type = interview.current_round
        skills = interview.resume.skills if interview.resume else []
        level = interview.resume.level if interview.resume else "Intermediate"

        if round_type == RoundType.INTRODUCTION:
            return (
                "Welcome! Let's get started. Could you please introduce yourself — "
                "walk me through your background, what you've been working on recently, "
                "and what kind of role you're looking for?"
            )

        if round_type == RoundType.CONCLUSION:
            return (
                "We're almost done — you've done really well today. "
                "Do you have any questions for me, or anything else you'd like to add?"
            )

        exp_summary = interview.resume.experience_summary if interview.resume else ""
        domain = interview.domain if hasattr(interview, "domain") else None

        if round_type == RoundType.TECHNICAL:
            return await technical_agent.generate_question(
                resume_skills=skills,
                difficulty=interview.difficulty,
                chat_history=chat_history,
                candidate_level=level,
                domain=domain,
                experience_summary=exp_summary,
            )

        if round_type == RoundType.HR:
            return await hr_agent.generate_question(
                difficulty=interview.difficulty,
                chat_history=chat_history,
                candidate_level=level,
                experience_summary=exp_summary,
            )

        if round_type == RoundType.MANAGERIAL:
            return await managerial_agent.generate_question(
                difficulty=interview.difficulty,
                chat_history=chat_history,
                candidate_level=level,
            )

        if round_type == RoundType.CODING:
            return await _generate_coding_challenge(interview.difficulty, skills)

        return "Could you tell me more about your experience?"

    async def evaluate_answer(
        self,
        db: AsyncSession,
        interview: Interview,
        question: InterviewQuestion,
        answer_text: str,
    ) -> None:
        """
        Evaluate answer in parallel with next-question generation readiness.
        Saves score, feedback, and metadata to DB.
        """
        question.candidate_answer = answer_text

        # Store last answer for follow-up decision
        meta = interview.session_metadata or {}
        interview.session_metadata = {
            **meta,
            "last_answer_text": answer_text,
            "last_question_text": question.question_text,
        }

        # Run evaluation
        eval_result = await _evaluate_answer(question, answer_text)

        question.score = float(eval_result.get("score", 7.0))
        question.evaluator_feedback = eval_result.get("feedback", "")
        question.evaluation_metadata = eval_result.get("analysis", {})
        await db.flush()

    async def evaluate_and_get_next(
        self,
        db: AsyncSession,
        interview: Interview,
        question: InterviewQuestion,
        answer_text: str,
    ) -> str:
        """
        Run evaluation and next-question generation in PARALLEL for speed.
        Returns the next question text.
        """
        eval_task = asyncio.create_task(
            self.evaluate_answer(db, interview, question, answer_text)
        )
        next_q_task = asyncio.create_task(
            self.get_next_question(db, interview)
        )

        # Wait for both — evaluation can finish in background if needed
        next_question, _ = await asyncio.gather(next_q_task, eval_task)
        return next_question


interview_orchestrator = InterviewOrchestrator()