import uuid
import enum
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, ForeignKey, Float, Integer, JSON, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.auth.models import User
    from app.resumes.models import Resume

class InterviewType(str, enum.Enum):
    TECHNICAL = "technical"
    CODING = "coding"
    HR = "hr"
    MANAGERIAL = "managerial"
    MIXED = "mixed"

class InterviewStatus(str, enum.Enum):
    CREATED = "created"
    RUNNING = "running"
    EVALUATING = "evaluating"
    COMPLETED = "completed"
    FAILED = "failed"

class RoundType(str, enum.Enum):
    INTRODUCTION = "introduction"
    TECHNICAL = "technical"
    CODING = "coding"
    HR = "hr"
    MANAGERIAL = "managerial"
    CONCLUSION = "conclusion"

class Interview(Base):
    """SQLAlchemy model for interview simulation sessions."""

    __tablename__ = "interviews"

    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True
    )
    interview_type: Mapped[InterviewType] = mapped_column(
        Enum(InterviewType), default=InterviewType.MIXED, nullable=False
    )
    difficulty: Mapped[str] = mapped_column(String(50), default="Intermediate", nullable=False)
    domain: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    job_role: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[InterviewStatus] = mapped_column(
        Enum(InterviewStatus), default=InterviewStatus.CREATED, nullable=False
    )
    
    # State tracking configuration
    rounds_config: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    current_round: Mapped[RoundType] = mapped_column(
        Enum(RoundType), default=RoundType.INTRODUCTION, nullable=False
    )
    current_round_question_limit: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    current_round_question_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    
    # Session storage for agents, prompt memories, custom parameters
    
    # In app/interviews/models.py
    session_metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=dict)

    # Relationships
    candidate: Mapped["User"] = relationship("User", foreign_keys=[candidate_id])
    resume: Mapped["Resume"] = relationship("Resume")
    questions: Mapped[list["InterviewQuestion"]] = relationship(
        "InterviewQuestion", back_populates="interview", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Interview candidate_id={self.candidate_id} status={self.status} type={self.interview_type}>"


class InterviewQuestion(Base):
    """SQLAlchemy model for individual questions asked during an interview."""

    __tablename__ = "interview_questions"

    interview_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False
    )
    round_type: Mapped[RoundType] = mapped_column(
        Enum(RoundType), nullable=False
    )
    question_text: Mapped[str] = mapped_column(String, nullable=False)
    candidate_answer: Mapped[str] = mapped_column(String, default="", nullable=False)
    audio_response_path: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    
    # AI Assessment fields
    evaluator_feedback: Mapped[str] = mapped_column(String, default="", nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    
    # Detailed scoring metadata (e.g. filler words, time complexity details, language, etc.)
    evaluation_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    question_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    interview: Mapped["Interview"] = relationship("Interview", back_populates="questions")

    def __repr__(self) -> str:
        return f"<InterviewQuestion interview_id={self.interview_id} round={self.round_type} index={self.question_index}>"


