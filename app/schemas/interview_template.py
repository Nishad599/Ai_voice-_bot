from pydantic import BaseModel, ConfigDict
from typing import List, Optional, Any
from datetime import datetime
import uuid

class JDUploadResponse(BaseModel):
    jd_id: str
    extracted_text: str
    preview: str

class ReorderItem(BaseModel):
    id: uuid.UUID
    order_index: int

class ReorderQuestionsRequest(BaseModel):
    questions: List[ReorderItem]

class BenchmarkQuestionBase(BaseModel):
    round_type: str
    question_text: str
    expected_answer: Optional[str] = None
    scoring_rubric: Optional[dict] = None
    difficulty: str
    is_mandatory: bool = False
    order_index: int = 0

class BenchmarkQuestionCreate(BenchmarkQuestionBase):
    pass

class BenchmarkQuestionUpdate(BaseModel):
    round_type: Optional[str] = None
    question_text: Optional[str] = None
    expected_answer: Optional[str] = None
    scoring_rubric: Optional[dict] = None
    difficulty: Optional[str] = None
    is_mandatory: Optional[bool] = None
    order_index: Optional[int] = None

class BenchmarkQuestionResponse(BenchmarkQuestionBase):
    id: uuid.UUID
    template_id: uuid.UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class InterviewTemplateBase(BaseModel):
    client_name: str
    job_title: str
    rounds: List[str]
    difficulty: str
    time_limit_per_question: int = 120

class InterviewTemplateCreate(InterviewTemplateBase):
    jd_id: str

class InterviewTemplateUpdate(BaseModel):
    rounds: Optional[List[str]] = None
    difficulty: Optional[str] = None
    time_limit_per_question: Optional[int] = None
    is_active: Optional[bool] = None
    jd_id: Optional[str] = None # Added for if they upload a new one

class InterviewTemplateResponse(InterviewTemplateBase):
    id: uuid.UUID
    admin_id: uuid.UUID
    jd_raw_text: Optional[str] = None
    jd_file_path: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    questions: Optional[List[BenchmarkQuestionResponse]] = None
    model_config = ConfigDict(from_attributes=True)

class TemplateListResponse(BaseModel):
    items: List[InterviewTemplateResponse]
    total: int
    page: int
    size: int
