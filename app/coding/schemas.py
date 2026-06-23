import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field

class CodingQuestionCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(...)
    difficulty: str = Field(default="Intermediate")
    starter_code: Dict[str, str] = Field(default_factory=dict)
    test_cases: List[Dict[str, Any]] = Field(default_factory=list)

class CodingQuestionResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    difficulty: str
    starter_code: Dict[str, str]
    test_cases: List[Dict[str, Any]]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class CodingSubmissionCreate(BaseModel):
    question_id: Optional[uuid.UUID] = None
    language: str = Field(..., examples=["python", "javascript", "java", "cpp", "sql"])
    code: str = Field(...)

class CodingSubmissionResponse(BaseModel):
    id: uuid.UUID
    interview_id: uuid.UUID
    question_id: Optional[uuid.UUID]
    language: str
    code: str
    status: str
    passed_test_cases: int
    total_test_cases: int
    runtime_ms: float
    memory_mb: float
    error_message: str
    ai_review: Dict[str, Any]
    score: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
