import uuid
from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.study.schemas import StudyDocumentResponse, StudyChatRequest, StudyChatResponse
from app.study.service import StudyService
from app.ai.llm_client import LLMClient

router = APIRouter(prefix="/api/study", tags=["study"])

# Dependency
def get_llm_client():
    return LLMClient()

@router.post("/upload", response_model=StudyDocumentResponse)
async def upload_study_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await StudyService.upload_document(db, current_user.id, file)

@router.get("/documents", response_model=list[StudyDocumentResponse])
async def list_study_documents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await StudyService.get_documents(db, current_user.id)

@router.get("/documents/{doc_id}", response_model=StudyDocumentResponse)
async def get_study_document(
    doc_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await StudyService.get_document(db, doc_id, current_user.id)

@router.post("/documents/{doc_id}/chat", response_model=StudyChatResponse)
async def chat_with_document(
    doc_id: uuid.UUID,
    request: StudyChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    llm_client: LLMClient = Depends(get_llm_client)
):
    response = await StudyService.generate_chat_response(
        db, doc_id, current_user.id, request.query, llm_client
    )
    return StudyChatResponse(response=response)

@router.delete("/documents/{doc_id}")
async def delete_study_document(
    doc_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    await StudyService.delete_document(db, doc_id, current_user.id)
    return {"message": "Document deleted successfully"}
