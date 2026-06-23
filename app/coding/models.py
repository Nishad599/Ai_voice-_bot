import uuid
from typing import Optional
from sqlalchemy import String, ForeignKey, Float, Integer, JSON, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

class CodingQuestion(Base):
    """SQLAlchemy model for database coding challenges."""

    __tablename__ = "coding_questions"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(50), default="Intermediate", nullable=False)
    
    # Starter code mapping: {"python": "def foo()...", "javascript": "function foo()..."}
    starter_code: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    
    # Test cases: [{"input": "5, [1, 2, 3]", "output": "[2, 3]", "is_hidden": false}]
    test_cases: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    def __repr__(self) -> str:
        return f"<CodingQuestion title={self.title} difficulty={self.difficulty}>"


class CodingSubmission(Base):
    """SQLAlchemy model for candidate code executions and evaluations."""

    __tablename__ = "coding_submissions"

    interview_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("coding_questions.id", ondelete="SET NULL"), nullable=True
    )
    language: Mapped[str] = mapped_column(String(50), nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Execution status
    status: Mapped[str] = mapped_column(String(50), default="PENDING", nullable=False)  # SUCCESS, COMPILE_ERROR, RUNTIME_ERROR, TIMEOUT
    passed_test_cases: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_test_cases: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    runtime_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    memory_mb: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # AI assessment scores: {"correctness": 90, "optimization": 80, "style": 95, "overall": 88}
    ai_review: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Relationships
    interview: Mapped["Interview"] = relationship("Interview")
    question: Mapped["CodingQuestion"] = relationship("CodingQuestion")

    def __repr__(self) -> str:
        return f"<CodingSubmission interview_id={self.interview_id} status={self.status} score={self.score}>"
