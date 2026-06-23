import asyncio
import uuid
import json
from typing import List, Dict, Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.interviews.models import Interview, InterviewQuestion, InterviewType, InterviewStatus, RoundType
from app.interviews.unified_interviewer import unified_interviewer
from app.ai.llm_client import llm_client


# ---------------------------------------------------------------------------
# Follow-up decision
# ---------------------------------------------------------------------------

async def _should_follow_up(
    question_text: str,
    answer_text: str,
    round_type: RoundType,
    follow_ups_used: int,
    max_follow_ups: int = 1,
) -> bool:
    if follow_ups_used >= max_follow_ups:
        return False
    if round_type in (RoundType.INTRODUCTION, RoundType.CONCLUSION, RoundType.CODING):
        return False
    prompt = (
        f"Question: {question_text}\nAnswer: {answer_text}\n\n"
        "Is this answer vague, incomplete, or worth probing deeper? Reply YES or NO only."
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


# ---------------------------------------------------------------------------
# Coding challenge generator
# ---------------------------------------------------------------------------

async def _generate_coding_challenge(difficulty: str, skills: List[str]) -> Dict[str, Any]:
    from app.interviews.coding_challenge_generator import generate_coding_challenge
    return await generate_coding_challenge(difficulty=difficulty, skills=skills)


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

async def _evaluate_answer(question: InterviewQuestion, answer_text: str) -> Dict[str, Any]:
    if question.round_type in (RoundType.INTRODUCTION, RoundType.CONCLUSION):
        return {"score": 10.0, "feedback": "Acknowledged.", "analysis": {}}

    system = (
        "You are an expert interviewer. Evaluate the candidate's answer and return ONLY raw JSON "
        "(no markdown) with keys: 'score' (float 0-10), 'feedback' (string), "
        "'analysis' (object with 'clarity' int 1-5, 'confidence' int 1-5, 'depth' int 1-5, 'filler_words_detected' bool)."
    )
    user = f"Question: {question.question_text}\nAnswer: {answer_text}"
    try:
        result = await llm_client.generate_json(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.1,
        )
        return result
    except Exception:
        return {"score": 5.0, "feedback": "Could not evaluate automatically.", "analysis": {}}


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

class InterviewOrchestrator:
    def __init__(self, template_id: Optional[str] = None):
        self.template_id = template_id

    async def initialize_rounds(self, interview: Interview, db: AsyncSession = None, template_id: Optional[str] = None) -> None:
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
            rounds.extend([RoundType.TECHNICAL, RoundType.CODING, RoundType.HR, RoundType.MANAGERIAL])
        rounds.append(RoundType.CONCLUSION)

        interview.rounds_config = [r.value for r in rounds]
        interview.current_round = RoundType.INTRODUCTION
        interview.current_round_question_limit = 1
        interview.current_round_question_count = 0

        meta = {
            **(interview.session_metadata or {}),
            "follow_ups_used": 0,
            "last_question_text": "",
            "last_answer_text": "",
        }

        # Override from template if provided
        if template_id and db:
            from app.models.interview_template import InterviewTemplate
            res = await db.execute(select(InterviewTemplate).where(InterviewTemplate.id == uuid.UUID(template_id)))
            template = res.scalar_one_or_none()
            if template:
                interview.rounds_config = template.rounds
                interview.current_round = RoundType(template.rounds[0]) if template.rounds else RoundType.INTRODUCTION
                interview.difficulty = template.difficulty
                meta["template_id"] = template_id
                meta["time_limit_per_question"] = template.time_limit_per_question

        interview.session_metadata = meta

    def _extract_projects(self, interview: Interview) -> List[str]:
        projects = []
        if interview.resume and interview.resume.extracted_info:
            raw = interview.resume.extracted_info.get("projects", [])
            for p in raw:
                if isinstance(p, dict):
                    name = p.get("name") or p.get("title") or p.get("project_name") or ""
                    if name:
                        projects.append(str(name))
                elif isinstance(p, str) and p:
                    projects.append(p)
        return projects

    def _get_candidate_name(self, interview: Interview) -> Optional[str]:
        if interview.resume and interview.resume.extracted_info:
            return interview.resume.extracted_info.get("name")
        return None

    async def get_next_question(self, db: AsyncSession, interview: Interview) -> str:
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
            q_text = q.question_text if isinstance(q.question_text, str) else str(q.question_text)
            chat_history.append({"role": "assistant", "content": q_text})
            if q.candidate_answer:
                a_text = q.candidate_answer if isinstance(q.candidate_answer, str) else str(q.candidate_answer)
                chat_history.append({"role": "user", "content": a_text})

        meta = interview.session_metadata or {}
        follow_ups_used = meta.get("follow_ups_used", 0)
        last_question = meta.get("last_question_text", "")
        last_answer = meta.get("last_answer_text", "")
        template_id_meta = meta.get("template_id") or self.template_id

        # Check for follow-up
        if last_answer and last_question:
            should_probe = await _should_follow_up(
                question_text=last_question,
                answer_text=last_answer,
                round_type=interview.current_round,
                follow_ups_used=follow_ups_used,
            )
            if should_probe:
                follow_up = await self._generate_response(interview, chat_history)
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

        # Reset follow-ups for new main question
        interview.session_metadata = {**meta, "follow_ups_used": 0, "last_answer_text": ""}

        # Transition round if needed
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
                return "We're all done — you've done really well today. We'll be in touch soon. Thanks so much for your time!"

        # Handle coding round
        if interview.current_round == RoundType.CODING:
            skills = interview.resume.skills if interview.resume else []
            challenge = await _generate_coding_challenge(interview.difficulty, skills)
            interview.session_metadata = {
                **(interview.session_metadata or {}),
                "coding_test_cases": challenge["test_cases"],
                "coding_title": challenge["title"],
                "coding_starter_code": challenge["starter_code"],
                "coding_language": challenge["language"],
            }
            question_text = challenge["description"]
        else:
            # Check for Benchmark Questions if template_id is present
            benchmark_text = None
            scoring_rubric = None
            if template_id_meta and interview.current_round_question_count == 0: # Or check all mandatories
                from app.models.benchmark_question import BenchmarkQuestion
                stmt_bq = select(BenchmarkQuestion).where(
                    BenchmarkQuestion.template_id == uuid.UUID(template_id_meta),
                    BenchmarkQuestion.round_type == interview.current_round.value,
                    BenchmarkQuestion.is_mandatory == True
                ).order_by(BenchmarkQuestion.order_index.asc())
                res_bq = await db.execute(stmt_bq)
                bqs = res_bq.scalars().all()
                if interview.current_round_question_count < len(bqs):
                    bq = bqs[interview.current_round_question_count]
                    benchmark_text = bq.question_text
                    scoring_rubric = bq.scoring_rubric

            if benchmark_text:
                question_text = benchmark_text
            else:
                # Use Qdrant similarity search for context
                context_q = ""
                if template_id_meta:
                    from app.services.jd_service import qdrant_service
                    from qdrant_client.http import models as qmodels
                    # Use a dummy embedding or the previous answer's embedding if available, here we just filter randomly
                    # In a real implementation we'd embed the candidate resume or chat history.
                    try:
                        results = await qdrant_service.client.scroll(
                            collection_name="question_bank",
                            scroll_filter=qmodels.Filter(
                                must=[
                                    qmodels.FieldCondition(key="template_id", match=qmodels.MatchValue(value=str(template_id_meta))),
                                    qmodels.FieldCondition(key="round_type", match=qmodels.MatchValue(value=interview.current_round.value)),
                                    qmodels.FieldCondition(key="is_mandatory", match=qmodels.MatchValue(value=False))
                                ]
                            ),
                            limit=3
                        )
                        if results and results[0]:
                            context_q = " Consider asking one of these: " + " | ".join([p.payload.get("text", "") for p in results[0]])
                    except Exception:
                        pass
                
                # We append context_q to system prompt secretly by modifying session_metadata or passing it down
                if context_q:
                    interview.session_metadata = {**(interview.session_metadata or {}), "custom_topics": str(meta.get("custom_topics", "")) + context_q}
                
                question_text = await self._generate_response(interview, chat_history)

        # Save question
        db_q = InterviewQuestion(
            interview_id=interview.id,
            round_type=interview.current_round,
            question_text=question_text,
            question_index=len(questions) + 1,
        )
        db.add(db_q)
        interview.current_round_question_count += 1
        
        # Save rubric for evaluation later
        meta_update = {
            **(interview.session_metadata or {}),
            "last_question_text": question_text,
            "last_answer_text": "",
        }
        if 'scoring_rubric' in locals() and scoring_rubric:
            meta_update["current_rubric"] = scoring_rubric
            
        interview.session_metadata = meta_update
        await db.flush()
        return question_text

    async def _generate_response(self, interview: Interview, chat_history: List[Dict]) -> str:
        """Route to unified interviewer with full context."""
        skills = interview.resume.skills if interview.resume else []
        level = interview.resume.level if interview.resume else "Intermediate"
        exp_summary = interview.resume.experience_summary if interview.resume else ""
        projects = self._extract_projects(interview)
        candidate_name = self._get_candidate_name(interview)
        domain = interview.domain if hasattr(interview, "domain") else None
        job_role = interview.job_role if hasattr(interview, "job_role") else None

        # Handle introduction and conclusion directly
        if interview.current_round == RoundType.INTRODUCTION:
            # Still use unified interviewer for natural feel
            pass
        elif interview.current_round == RoundType.CONCLUSION:
            pass

        # Extract template parameters from metadata
        meta = interview.session_metadata or {}
        custom_topics = meta.get("custom_topics")
        required_questions = meta.get("required_questions")
        questions_remaining = interview.current_round_question_limit - interview.current_round_question_count

        return await unified_interviewer.generate_response(
            round_type=interview.current_round.value,
            difficulty=interview.difficulty,
            chat_history=chat_history,
            candidate_level=level,
            resume_skills=skills,
            domain=domain,
            job_role=job_role,
            experience_summary=exp_summary,
            projects=projects,
            candidate_name=candidate_name,
            custom_topics=custom_topics,
            required_questions=required_questions,
            questions_remaining=questions_remaining,
        )

    async def evaluate_answer(
        self,
        db: AsyncSession,
        interview: Interview,
        question: InterviewQuestion,
        answer_text: str,
    ) -> None:
        question.candidate_answer = answer_text
        meta = interview.session_metadata or {}
        interview.session_metadata = {
            **meta,
            "last_answer_text": answer_text,
            "last_question_text": question.question_text,
        }
        
        # Pass rubric if available
        current_rubric = meta.get("current_rubric")
        
        # A bit of a hack: if rubric exists, we prepend it to the answer context so _evaluate_answer gets it.
        # Ideally _evaluate_answer would take a rubric parameter.
        eval_text = answer_text
        if current_rubric:
            eval_text += f"\n\n[SCORING RUBRIC: Evaluate against these criteria: {json.dumps(current_rubric)}]"
            
        eval_result = await _evaluate_answer(question, eval_text)
        question.score = float(eval_result.get("score", 7.0))
        question.evaluator_feedback = eval_result.get("feedback", "")
        question.evaluation_metadata = eval_result.get("analysis", {})
        
        # Clear rubric for next question
        if "current_rubric" in interview.session_metadata:
            del interview.session_metadata["current_rubric"]
            
        await db.flush()

    async def evaluate_and_get_next(
        self,
        db: AsyncSession,
        interview: Interview,
        question: InterviewQuestion,
        answer_text: str,
    ) -> str:
        eval_task = asyncio.create_task(
            self.evaluate_answer(db, interview, question, answer_text)
        )
        next_q_task = asyncio.create_task(
            self.get_next_question(db, interview)
        )
        next_question, _ = await asyncio.gather(next_q_task, eval_task)
        return next_question


interview_orchestrator = InterviewOrchestrator()