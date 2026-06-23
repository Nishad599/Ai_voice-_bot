import uuid
from sqlalchemy import String, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.auth.models import User

class StudyDocument(Base):
    """SQLAlchemy model for uploaded study documents."""

    __tablename__ = "study_documents"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Relationships
    user: Mapped[User] = relationship(User)

    def __repr__(self) -> str:
        return f"<StudyDocument id={self.id} title={self.title} user_id={self.user_id}>"
