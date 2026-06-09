import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict

class ResumeResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    resume_path: str
    skills: List[str]
    experience_summary: str
    level: str
    extracted_info: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ResumeProfile(BaseModel):
    level: str
    skills: List[str]
    experience_summary: str
    extracted_info: Dict[str, Any]
