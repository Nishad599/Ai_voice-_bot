import uuid
from datetime import datetime
from pydantic import BaseModel, Field

class StudyDocumentResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    file_type: str
    created_at: datetime

    class Config:
        from_attributes = True

class StudyChatRequest(BaseModel):
    query: str
    mode: str = Field(..., description="NOTES, QUESTION, QUIZ, FLASHCARD, EXPLAIN")

class StudyChatResponse(BaseModel):
    response: str
