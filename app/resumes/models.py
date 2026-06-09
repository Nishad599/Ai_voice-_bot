import uuid
from sqlalchemy import String, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

class Resume(Base):
    """SQLAlchemy model for uploaded candidate resumes."""

    __tablename__ = "resumes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    resume_path: Mapped[str] = mapped_column(String(512), nullable=False)
    skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    experience_summary: Mapped[str] = mapped_column(String(2048), default="", nullable=False)
    level: Mapped[str] = mapped_column(String(50), default="Intermediate", nullable=False)
    raw_text: Mapped[str] = mapped_column(String, default="", nullable=False)
    extracted_info: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User")

    def __repr__(self) -> str:
        return f"<Resume user_id={self.user_id} level={self.level}>"
