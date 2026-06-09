import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.auth.models import UserRole

class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100, examples=["John Doe"])
    email: Optional[EmailStr] = Field(None, examples=["john.doe@example.com"])
    role: Optional[UserRole] = Field(None, examples=["candidate"])
    is_active: Optional[bool] = Field(None)
    password: Optional[str] = Field(None, min_length=8, max_length=100)

    model_config = ConfigDict(from_attributes=True)
