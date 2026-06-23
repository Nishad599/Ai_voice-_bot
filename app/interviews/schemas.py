import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.interviews.models import InterviewType, InterviewStatus, RoundType

class InterviewCreate(BaseModel):
    interview_type: InterviewType = Field(default=InterviewType.MIXED)
    difficulty: str = Field(default="Intermediate", examples=["Beginner", "Intermediate", "Advanced", "Expert"])
    duration_minutes: int = Field(default=30, examples=[15, 30, 45, 60])
    domain: Optional[str] = Field(default=None, examples=["Python", "JavaScript", "System Design", "Data Structures"])
    job_role: Optional[str] = Field(default=None, examples=["Backend Dev", "Frontend Dev", "Data Engineer"])
    resume_id: Optional[uuid.UUID] = None

class InterviewQuestionResponse(BaseModel):
    id: uuid.UUID
    interview_id: uuid.UUID
    round_type: RoundType
    question_text: str
    candidate_answer: str
    audio_response_path: str
    evaluator_feedback: str
    score: float
    evaluation_metadata: Dict[str, Any]
    question_index: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class InterviewResponse(BaseModel):
    id: uuid.UUID
    candidate_id: uuid.UUID
    resume_id: Optional[uuid.UUID]
    interview_type: InterviewType
    difficulty: str
    domain: Optional[str]
    job_role: Optional[str]
    duration_minutes: int
    overall_score: float
    status: InterviewStatus
    rounds_config: List[RoundType]
    current_round: RoundType
    current_round_question_limit: int
    current_round_question_count: int
    session_metadata: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class AnswerSubmit(BaseModel):
    answer_text: str = Field(..., examples=["I used Apache Spark to handle large-scale data processing..."])

class StartSessionResponse(BaseModel):
    interview_id: uuid.UUID
    welcome_message: str
    first_question: str
    round_type: RoundType
    rounds_config: List[RoundType]
    first_question_audio: str = ""

class InterviewTemplateCreate(BaseModel):
    name: str
    job_role: str
    difficulty: str
    duration_minutes: int
    rounds_included: List[str]
    questions_per_round: int
    custom_topics: str = ""
    required_questions: str = ""

class InterviewTemplateResponse(BaseModel):
    id: uuid.UUID
    name: str
    job_role: str
    difficulty: str
    duration_minutes: int
    rounds_included: List[str]
    questions_per_round: int
    custom_topics: str
    required_questions: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
