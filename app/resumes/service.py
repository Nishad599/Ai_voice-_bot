import os
import uuid
from typing import Optional, List
from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from qdrant_client.http.models import PointStruct

from app.config import settings
from app.auth.models import User
from app.resumes.models import Resume
from app.resumes.parser import extract_text_from_file
from app.services.resume_analyzer import resume_analyzer
from app.ai.embedding_client import embedding_client
from app.services.qdrant_service import qdrant_service
from app.utils.exceptions import NotFoundException, BadRequestException

class ResumeService:
    """Service to handle resume processing pipeline (file save, parse, analyze, vector upsert)."""

    def __init__(self) -> None:
        self.upload_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "static", "uploads", "resumes"
        )
        os.makedirs(self.upload_dir, exist_ok=True)

    async def get_resume_by_id(self, db: AsyncSession, resume_id: uuid.UUID) -> Optional[Resume]:
        """Fetch resume by ID."""
        stmt = select(Resume).where(Resume.id == resume_id, Resume.is_deleted == False)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_resume_by_user_id(self, db: AsyncSession, user_id: uuid.UUID) -> Optional[Resume]:
        """Fetch resume by user ID."""
        stmt = select(Resume).where(Resume.user_id == user_id, Resume.is_deleted == False)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_resumes(self, db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Resume]:
        """List all active resumes."""
        stmt = select(Resume).where(Resume.is_deleted == False).offset(skip).limit(limit)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def upload_and_process_resume(
        self, db: AsyncSession, user: User, file: UploadFile
    ) -> Resume:
        """Execute the full resume intelligence pipeline."""
        content = await file.read()
        if len(content) > 10 * 1024 * 1024:  # 10MB limit
            raise BadRequestException("File size exceeds the 10MB limit")

        # 1. Save file to disk
        filename = f"{user.id}_{uuid.uuid4().hex[:8]}_{file.filename}"
        file_path = os.path.join(self.upload_dir, filename)
        
        with open(file_path, "wb") as f:
            f.write(content)

        # Relative path for storage
        relative_path = f"/static/uploads/resumes/{filename}"

        try:
            # 2. Extract text from file
            raw_text = extract_text_from_file(content, file.filename)
            
            # 3. Analyze text with LLM
            analysis = await resume_analyzer.analyze(raw_text)
            
            # 4. Check if candidate already has a resume, if so soft delete or overwrite
            existing_resume = await self.get_resume_by_user_id(db, user.id)
            if existing_resume:
                existing_resume.is_deleted = True
                await db.flush()

            raw_skills = analysis.get("skills")
            skills = raw_skills if isinstance(raw_skills, list) else []
            
            raw_info = analysis.get("extracted_info")
            extracted_info = raw_info if isinstance(raw_info, dict) else {}

            # 5. Save record to DB
            new_resume = Resume(
                user_id=user.id,
                resume_path=relative_path,
                skills=skills,
                experience_summary=analysis.get("experience_summary") or "",
                level=analysis.get("level") or "Intermediate",
                raw_text=raw_text,
                extracted_info=extracted_info,
            )
            db.add(new_resume)
            await db.flush()  # Populates new_resume.id
            await db.refresh(new_resume)  # Fetch database-generated fields

            # 6. Generate BGE-M3 embedding for the experience summary & skills context
            # (Non-fatal: resume is saved even if embedding service is unavailable)
            try:
                embedding_text = f"Experience Level: {new_resume.level}. Skills: {', '.join(new_resume.skills)}. Summary: {new_resume.experience_summary}"
                vector = await embedding_client.get_embedding(embedding_text)

                # 7. Index in Qdrant resume_embeddings collection
                point = PointStruct(
                    id=str(new_resume.id),
                    vector=vector,
                    payload={
                        "resume_id": str(new_resume.id),
                        "user_id": str(user.id),
                        "skills": new_resume.skills,
                        "level": new_resume.level,
                        "experience_summary": new_resume.experience_summary,
                    }
                )
                await qdrant_service.upsert_points("resume_embeddings", [point])
            except Exception as embed_err:
                print(f"Warning: Embedding/Qdrant indexing skipped for resume {new_resume.id}: {embed_err}")

            return new_resume

        except Exception as e:
            # Clean up saved file on exception
            if os.path.exists(file_path):
                os.remove(file_path)
            raise BadRequestException(f"Failed to process and register resume: {e}")

    async def delete_resume(self, db: AsyncSession, resume_id: uuid.UUID) -> bool:
        """Soft delete resume and cleanup vector representation."""
        resume = await self.get_resume_by_id(db, resume_id)
        if not resume:
            return False
        resume.is_deleted = True
        await db.flush()
        # Qdrant delete point if client is connected
        try:
            if qdrant_service.client:
                await qdrant_service.client.delete(
                    collection_name="resume_embeddings",
                    points_selector=[str(resume_id)]
                )
        except Exception as e:
            print(f"Warning: Failed to delete Qdrant vector point for resume {resume_id}: {e}")
        return True

resume_service = ResumeService()
