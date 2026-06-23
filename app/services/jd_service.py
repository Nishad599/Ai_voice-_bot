import os
import uuid
import aiofiles
from fastapi import UploadFile
from typing import Tuple, Optional
from pypdf import PdfReader
from docx import Document

from app.services.qdrant_service import qdrant_service
from app.ai.embedding_client import embedding_client
from qdrant_client.http import models as qmodels

UPLOAD_DIR = "static/uploads/jds"
os.makedirs(UPLOAD_DIR, exist_ok=True)

class JDService:
    @staticmethod
    async def save_and_extract(file: UploadFile) -> Tuple[str, str, str]:
        file_ext = file.filename.split(".")[-1].lower() if file.filename else "txt"
        file_id = str(uuid.uuid4())
        file_path = os.path.join(UPLOAD_DIR, f"{file_id}.{file_ext}")

        async with aiofiles.open(file_path, 'wb') as out_file:
            content = await file.read()
            await out_file.write(content)

        text = ""
        try:
            if file_ext == "pdf":
                reader = PdfReader(file_path)
                for page in reader.pages:
                    text += page.extract_text() + "\n"
            elif file_ext in ["doc", "docx"]:
                doc = Document(file_path)
                for para in doc.paragraphs:
                    text += para.text + "\n"
            else:
                async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    text = await f.read()
        except Exception as e:
            text = f"Error extracting text: {e}"

        text = text.strip()
        preview = text[:500] if len(text) > 500 else text
        return file_id, file_path, text, preview

    @staticmethod
    async def embed_jd(template_id: str, client_name: str, job_title: str, text: str) -> None:
        if not text.strip():
            return
        # Create chunk
        chunks = [text[i:i+4000] for i in range(0, len(text), 4000)]
        embeddings = await embedding_client.get_embeddings(chunks)
        points = []
        for i, emb in enumerate(embeddings):
            points.append(
                qmodels.PointStruct(
                    id=str(uuid.uuid4()),
                    vector=emb,
                    payload={
                        "template_id": template_id,
                        "client_name": client_name,
                        "job_title": job_title,
                        "chunk_index": i
                    }
                )
            )
        if points:
            await qdrant_service.upsert_points("jd_embeddings", points)

    @staticmethod
    async def embed_question(template_id: str, round_type: str, is_mandatory: bool, question_text: str, question_id: str) -> None:
        emb = await embedding_client.get_embeddings([question_text])
        if emb:
            point = qmodels.PointStruct(
                id=question_id,
                vector=emb[0],
                payload={
                    "template_id": template_id,
                    "round_type": round_type,
                    "is_mandatory": is_mandatory,
                    "text": question_text
                }
            )
            await qdrant_service.upsert_points("question_bank", [point])

    @staticmethod
    async def remove_jd_embeddings(template_id: str) -> None:
        await qdrant_service.delete_points_by_filter(
            "jd_embeddings",
            qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="template_id",
                        match=qmodels.MatchValue(value=template_id)
                    )
                ]
            )
        )
        
    @staticmethod
    async def remove_question_embedding(question_id: str) -> None:
        # qdrant delete by point id
        if qdrant_service.client:
            await qdrant_service.client.delete(
                collection_name="question_bank",
                points_selector=qmodels.PointIdsList(points=[question_id])
            )

jd_service = JDService()
