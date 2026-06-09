import asyncio
import uuid
from typing import Dict, Any, Tuple, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.ai.stt_client import stt_client
from app.ai.tts_client import tts_client
from app.services.communication_analyzer import communication_analyzer
from app.interviews.service import interview_service
from app.interviews.schemas import AnswerSubmit


# ---------------------------------------------------------------------------
# Silence / short-answer detection
# ---------------------------------------------------------------------------

FILLER_ONLY = {"um", "uh", "hmm", "ah", "er", "like", "you know", "so", "well"}

def _is_empty_response(transcript: str) -> bool:
    """Return True if transcript is silence, inaudible, or only filler words."""
    if not transcript or not transcript.strip():
        return True
    words = set(transcript.lower().split())
    if words.issubset(FILLER_ONLY):
        return True
    if len(transcript.strip()) < 8:
        return True
    return False

def _is_too_short(transcript: str, min_words: int = 5) -> bool:
    """Return True if the answer is suspiciously short — may need a nudge."""
    return len(transcript.strip().split()) < min_words


# ---------------------------------------------------------------------------
# TTS helpers
# ---------------------------------------------------------------------------

NUDGE_PROMPTS = [
    "Take your time — I'm listening.",
    "Could you elaborate a little more on that?",
    "Feel free to think out loud if you need a moment.",
    "No rush — whenever you're ready.",
]

_nudge_index = 0

async def _get_nudge_audio() -> bytes:
    """Return TTS audio for a gentle nudge when the candidate goes silent."""
    global _nudge_index
    text = NUDGE_PROMPTS[_nudge_index % len(NUDGE_PROMPTS)]
    _nudge_index += 1
    try:
        return await tts_client.text_to_speech(
            text=text, voice="af_bella", response_format="mp3"
        )
    except Exception:
        return b""


async def _synthesize(text: str) -> bytes:
    """Convert text to speech, return empty bytes on failure."""
    if not text:
        return b""
    try:
        return await tts_client.text_to_speech(
            text=text, voice="af_bella", response_format="mp3"
        )
    except Exception as e:
        print(f"TTS warning: {e}")
        return b""


# ---------------------------------------------------------------------------
# Voice Service
# ---------------------------------------------------------------------------

class VoiceService:
    """
    Orchestrates the full voice pipeline:
    1. Transcribe audio (Whisper)
    2. Detect silence / filler-only responses → gentle nudge
    3. Analyze communication traits
    4. Submit answer + evaluate + generate next question (parallel)
    5. Synthesize next question to speech (parallel with evaluation)
    """

    async def process_audio_response(
        self,
        db: AsyncSession,
        interview_id: uuid.UUID,
        current_user: Any,
        audio_bytes: bytes,
        language: str = "en",
    ) -> Tuple[str, Dict[str, Any], str, bytes, str, bool]:
        """
        Returns: (transcript, analysis, next_question, audio_bytes, round_type, is_completed)
        """
        # 1. Transcribe
        transcript = await stt_client.transcribe(audio_bytes, language=language)

        # 2. Handle silence / inaudible
        if _is_empty_response(transcript):
            nudge_audio = await _get_nudge_audio()
            return (
                "[Silence detected]",
                {"filler_words": [], "clarity": 0, "word_count": 0},
                "",        # no new question
                nudge_audio,
                "",
                False,
            )

        # 3. Analyze communication
        analysis = communication_analyzer.analyze_text(transcript)

        # 4. Submit answer → eval + next question (parallel inside service)
        answer_schema = AnswerSubmit(answer_text=transcript)
        result = await interview_service.submit_answer(
            db=db,
            interview_id=interview_id,
            current_user=current_user,
            schema=answer_schema,
        )

        next_question: str = result.get("next_question", "")
        round_type = result.get("round_type")
        is_completed: bool = result.get("is_completed", False)

        # Persist communication analysis on the latest saved question
        from app.interviews.models import InterviewQuestion
        stmt = (
            select(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview_id)
            .order_by(InterviewQuestion.question_index.desc())
        )
        res = await db.execute(stmt)
        current_question = res.scalars().first()
        if current_question:
            current_question.evaluation_metadata = {
                **(current_question.evaluation_metadata or {}),
                "communication_analysis": analysis,
            }
            await db.flush()

        # 5. Synthesize speech for next question (run in parallel with any remaining db work)
        audio_response = await _synthesize(next_question) if not is_completed else b""

        return (
            transcript,
            analysis,
            next_question,
            audio_response,
            round_type.value if round_type else "",
            is_completed,
        )

    async def process_text_response(
        self,
        db: AsyncSession,
        interview_id: uuid.UUID,
        current_user: Any,
        text: str,
    ) -> Tuple[str, str, bytes, str, bool]:
        """
        Lighter pipeline for text-only answers (no STT step).
        Returns: (transcript, next_question, audio_bytes, round_type, is_completed)
        """
        if _is_empty_response(text):
            nudge_audio = await _get_nudge_audio()
            return "[Empty response]", "", nudge_audio, "", False

        answer_schema = AnswerSubmit(answer_text=text)

        # Submit and synthesize in parallel
        submit_coro = interview_service.submit_answer(
            db=db,
            interview_id=interview_id,
            current_user=current_user,
            schema=answer_schema,
        )

        result = await submit_coro
        next_question = result.get("next_question", "")
        round_type = result.get("round_type")
        is_completed = result.get("is_completed", False)

        audio_response = await _synthesize(next_question) if not is_completed else b""

        return (
            text,
            next_question,
            audio_response,
            round_type.value if round_type else "",
            is_completed,
        )


voice_service = VoiceService()