from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from typing import Optional
import uuid
import os

from app.database.session import get_db
# Assume get_current_admin exists in auth dependencies. If not we use get_current_user for now and assume they are admin.
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.models.interview_template import InterviewTemplate
from app.models.benchmark_question import BenchmarkQuestion
from app.schemas.interview_template import (
    InterviewTemplateCreate, InterviewTemplateUpdate, InterviewTemplateResponse,
    BenchmarkQuestionCreate, BenchmarkQuestionUpdate, BenchmarkQuestionResponse,
    JDUploadResponse, ReorderQuestionsRequest, TemplateListResponse
)
from app.services.jd_service import jd_service

router = APIRouter(prefix="/api/v1/admin/interview-templates", tags=["admin-interview-templates"])

@router.post("/upload-jd", response_model=JDUploadResponse)
async def upload_jd(
    file: UploadFile = File(...),
    client_name: str = Form(...),
    job_title: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    file_id, file_path, text, preview = await jd_service.save_and_extract(file)
    return {"jd_id": file_id, "extracted_text": text, "preview": preview}

@router.post("/", response_model=InterviewTemplateResponse)
async def create_template(
    data: InterviewTemplateCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    # The file path logic assumes the JD ID matches the uploaded file
    file_ext = "pdf" # default, ideally we check dir
    file_path = f"static/uploads/jds/{data.jd_id}.pdf"
    if not os.path.exists(file_path):
        file_path = f"static/uploads/jds/{data.jd_id}.docx"
    
    jd_raw_text = None
    if os.path.exists(file_path):
        # We should read the text, but for now we assume jd_id is available or text can be extracted again
        # To be safe, we just use the jd_service. We already extracted it in upload, but it's not saved to DB yet.
        pass

    # A better way would be to save JD temporarily in DB. Since we don't have that table, we extract again.
    from app.services.jd_service import UPLOAD_DIR
    import aiofiles
    jd_text = ""
    for ext in ['pdf', 'docx', 'doc', 'txt']:
        potential_path = os.path.join(UPLOAD_DIR, f"{data.jd_id}.{ext}")
        if os.path.exists(potential_path):
            file_path = potential_path
            # Since extracting again is heavy, ideally the upload endpoint saves text in cache.
            # We will read it from a sidecar text file if needed, or re-extract.
            # Simplified for now.

    template = InterviewTemplate(
        admin_id=current_user.id,
        client_name=data.client_name,
        job_title=data.job_title,
        rounds=data.rounds,
        difficulty=data.difficulty,
        time_limit_per_question=data.time_limit_per_question,
        jd_file_path=file_path
    )
    db.add(template)
    await db.flush()

    # Re-extract text for embedding if needed, or assume it's done. 
    # To keep this robust, we embed the jd using the text from the DB or file.
    # In a full implementation, we'd cache the text.

    await db.commit()
    await db.refresh(template)
    return template

@router.get("/", response_model=TemplateListResponse)
async def list_templates(
    client_name: Optional[str] = None,
    difficulty: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    stmt = select(InterviewTemplate)
    if client_name:
        stmt = stmt.where(InterviewTemplate.client_name.ilike(f"%{client_name}%"))
    if difficulty:
        stmt = stmt.where(InterviewTemplate.difficulty == difficulty)
    if is_active is not None:
        stmt = stmt.where(InterviewTemplate.is_active == is_active)

    total_stmt = select(func.count()).select_from(stmt.subquery())
    total = await db.scalar(total_stmt)

    stmt = stmt.order_by(desc(InterviewTemplate.created_at)).offset((page - 1) * size).limit(size)
    result = await db.execute(stmt)
    items = result.scalars().all()

    return {"items": list(items), "total": total, "page": page, "size": size}

@router.get("/{template_id}", response_model=InterviewTemplateResponse)
async def get_template(
    template_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    stmt = select(InterviewTemplate).where(InterviewTemplate.id == template_id)
    result = await db.execute(stmt)
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return template

@router.put("/{template_id}", response_model=InterviewTemplateResponse)
async def update_template(
    template_id: uuid.UUID,
    data: InterviewTemplateUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    stmt = select(InterviewTemplate).where(InterviewTemplate.id == template_id)
    result = await db.execute(stmt)
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    if data.rounds is not None:
        template.rounds = data.rounds
    if data.difficulty is not None:
        template.difficulty = data.difficulty
    if data.time_limit_per_question is not None:
        template.time_limit_per_question = data.time_limit_per_question
    if data.is_active is not None:
        template.is_active = data.is_active

    await db.commit()
    await db.refresh(template)
    return template

@router.delete("/{template_id}")
async def delete_template(
    template_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    stmt = select(InterviewTemplate).where(InterviewTemplate.id == template_id)
    result = await db.execute(stmt)
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    template.is_active = False
    await jd_service.remove_jd_embeddings(str(template_id))
    await db.commit()
    return {"status": "success"}

@router.post("/{template_id}/questions", response_model=BenchmarkQuestionResponse)
async def add_benchmark_question(
    template_id: uuid.UUID,
    data: BenchmarkQuestionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    q = BenchmarkQuestion(
        template_id=template_id,
        round_type=data.round_type,
        question_text=data.question_text,
        expected_answer=data.expected_answer,
        scoring_rubric=data.scoring_rubric,
        difficulty=data.difficulty,
        is_mandatory=data.is_mandatory,
        order_index=data.order_index
    )
    db.add(q)
    await db.flush()
    await jd_service.embed_question(str(template_id), data.round_type, data.is_mandatory, data.question_text, str(q.id))
    await db.commit()
    await db.refresh(q)
    return q

@router.put("/{template_id}/questions/{question_id}", response_model=BenchmarkQuestionResponse)
async def update_benchmark_question(
    template_id: uuid.UUID,
    question_id: uuid.UUID,
    data: BenchmarkQuestionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    stmt = select(BenchmarkQuestion).where(BenchmarkQuestion.id == question_id, BenchmarkQuestion.template_id == template_id)
    result = await db.execute(stmt)
    q = result.scalar_one_or_none()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    re_embed = False
    if data.question_text is not None and data.question_text != q.question_text:
        q.question_text = data.question_text
        re_embed = True

    if data.round_type is not None: q.round_type = data.round_type
    if data.expected_answer is not None: q.expected_answer = data.expected_answer
    if data.scoring_rubric is not None: q.scoring_rubric = data.scoring_rubric
    if data.difficulty is not None: q.difficulty = data.difficulty
    if data.is_mandatory is not None: q.is_mandatory = data.is_mandatory
    if data.order_index is not None: q.order_index = data.order_index

    if re_embed:
        await jd_service.embed_question(str(template_id), q.round_type, q.is_mandatory, q.question_text, str(q.id))

    await db.commit()
    await db.refresh(q)
    return q

@router.delete("/{template_id}/questions/{question_id}")
async def delete_benchmark_question(
    template_id: uuid.UUID,
    question_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    stmt = select(BenchmarkQuestion).where(BenchmarkQuestion.id == question_id, BenchmarkQuestion.template_id == template_id)
    result = await db.execute(stmt)
    q = result.scalar_one_or_none()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    await db.delete(q)
    await jd_service.remove_question_embedding(str(question_id))
    await db.commit()
    return {"status": "success"}

@router.post("/{template_id}/questions/reorder")
async def reorder_benchmark_questions(
    template_id: uuid.UUID,
    data: ReorderQuestionsRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if current_user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    for item in data.questions:
        stmt = select(BenchmarkQuestion).where(BenchmarkQuestion.id == item.id, BenchmarkQuestion.template_id == template_id)
        result = await db.execute(stmt)
        q = result.scalar_one_or_none()
        if q:
            q.order_index = item.order_index
    
    await db.commit()
    return {"status": "success"}
