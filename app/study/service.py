import os
import uuid
import uuid as uuid_pkg
import aiofiles
from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.study.models import StudyDocument
from app.resumes.parser import extract_text_from_file
from app.utils.exceptions import NotFoundException, BadRequestException
from app.ai.llm_client import LLMClient
from app.services.qdrant_service import qdrant_service
from qdrant_client.http import models as qdrant_models

STUDY_MODE_PROMPT = """
You are a personal study assistant helping a student learn from their uploaded document.

DOCUMENT CONTENT:
{document_text}

DOCUMENT TITLE: {title}

YOUR MODES — respond based on what the user asks:

1. NOTES MODE (user asks "generate notes" or "summarize"):
   - Extract key concepts, definitions, important points
   - Organize into clear sections with headers
   - Highlight the most important 5-10 things to remember
   - Keep language simple and clear

2. QUESTION MODE (user asks a question about the document):
   - Answer ONLY from the document content
   - If the answer isn't in the document say "This isn't covered in your document"
   - Give page/section references if possible
   - Explain in simple terms

3. QUIZ MODE (user asks "generate questions" or "test me"):
   - Generate 5-10 questions based on the document
   - Mix: definitions, concept questions, application questions
   - Match difficulty to the content level
   - After each answer give feedback

4. FLASHCARD MODE (user asks "make flashcards"):
   - Generate Q&A pairs in this format:
     Q: [question]
     A: [answer]
   - Cover all key concepts from the document

5. EXPLAIN MODE (user asks "explain X"):
   - Find X in the document
   - Explain it simply — like explaining to a beginner
   - Give a real-world analogy if possible

RULES:
- Always answer from the document first
- Be encouraging and supportive
- If content is technical, break it down simply
- Keep responses concise but complete
"""

UPLOAD_DIR = "app/static/uploads/study"

class StudyService:
    @staticmethod
    async def upload_document(
        db: AsyncSession, user_id: uuid_pkg.UUID, file: UploadFile
    ) -> StudyDocument:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        
        # Read and parse file
        file_bytes = await file.read()
        filename = file.filename or "unknown.txt"
        
        try:
            raw_text = extract_text_from_file(file_bytes, filename)
        except Exception as e:
            raise BadRequestException(f"Parse failed: {str(e)}")

        # Save file
        file_ext = filename.split(".")[-1].lower()
        unique_filename = f"{uuid.uuid4()}.{file_ext}"
        file_path = os.path.join(UPLOAD_DIR, unique_filename)
        
        async with aiofiles.open(file_path, "wb") as f:
            await f.write(file_bytes)

        # Create DB record
        doc = StudyDocument(
            user_id=user_id,
            title=filename,
            file_path=file_path,
            file_type=file_ext,
            raw_text=raw_text
        )
        
        db.add(doc)
        await db.commit()
        await db.refresh(doc)
        
        return doc

    @staticmethod
    async def get_documents(db: AsyncSession, user_id: uuid_pkg.UUID) -> list[StudyDocument]:
        result = await db.execute(
            select(StudyDocument)
            .where(StudyDocument.user_id == user_id)
            .order_by(StudyDocument.created_at.desc())
        )
        return result.scalars().all()

    @staticmethod
    async def get_document(db: AsyncSession, doc_id: uuid_pkg.UUID, user_id: uuid_pkg.UUID) -> StudyDocument:
        result = await db.execute(
            select(StudyDocument)
            .where(StudyDocument.id == doc_id, StudyDocument.user_id == user_id)
        )
        doc = result.scalar_one_or_none()
        if not doc:
            raise NotFoundException("Document not found")
        return doc

    @staticmethod
    async def delete_document(db: AsyncSession, doc_id: uuid_pkg.UUID, user_id: uuid_pkg.UUID) -> None:
        doc = await StudyService.get_document(db, doc_id, user_id)
        
        # Delete from local file system
        if os.path.exists(doc.file_path):
            try:
                os.remove(doc.file_path)
            except Exception as e:
                pass # Ignore if already deleted
        
        # Clean up vector embeddings if they exist
        try:
            query_filter = qdrant_models.Filter(
                must=[
                    qdrant_models.FieldCondition(
                        key="document_id",
                        match=qdrant_models.MatchValue(value=str(doc_id))
                    )
                ]
            )
            await qdrant_service.delete_points_by_filter("study_docs", query_filter)
        except Exception:
            pass # Ignore if collection or vectors don't exist
            
        # Delete from DB
        await db.delete(doc)
        await db.commit()

    @staticmethod
    async def generate_chat_response(
        db: AsyncSession, 
        doc_id: uuid_pkg.UUID, 
        user_id: uuid_pkg.UUID, 
        query: str,
        llm_client: LLMClient
    ) -> str:
        doc = await StudyService.get_document(db, doc_id, user_id)
        
        system_prompt = STUDY_MODE_PROMPT.replace(
            "{document_text}", (doc.raw_text or "")[:20000]
        ).replace(
            "{title}", doc.title or ""
        )
        
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": query}
            ]
            response = await llm_client.generate(messages=messages)
            return response
        except Exception as e:
            import traceback
            traceback.print_exc()
            raise BadRequestException(f"LLM failed: {str(e)}")
