from typing import Any, List, Optional
from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models

from app.config import settings

VECTOR_DIM = 1024  # BGE-M3 vector dimension size


class QdrantService:
    """Async wrapper for Qdrant vector database operations."""

    def __init__(self) -> None:
        self.client: Optional[AsyncQdrantClient] = None

    async def connect(self) -> None:
        """Initialize AsyncQdrantClient."""
        self.client = AsyncQdrantClient(
            url=settings.QDRANT_URL,
            api_key=settings.QDRANT_API_KEY if settings.QDRANT_API_KEY else None,
        )
        await self.ensure_collections()

    async def disconnect(self) -> None:
        """Close connection."""
        if self.client:
            await self.client.close()

    async def ensure_collections(self) -> None:
        """Create standard collections if they do not exist."""
        if not self.client:
            raise RuntimeError("Qdrant client not initialized.")

        collections = ["resume_embeddings", "interview_memory", "question_bank", "jd_embeddings"]
        for col in collections:
            exists = await self.client.collection_exists(col)
            if not exists:
                await self.client.create_collection(
                    collection_name=col,
                    vectors_config=models.VectorParams(
                        size=VECTOR_DIM, distance=models.Distance.COSINE
                    ),
                )
                # Create category index for query filtering
                await self.client.create_payload_index(
                    collection_name=col,
                    field_name="category",
                    field_schema=models.PayloadSchemaType.KEYWORD,
                )
                
                # If jd_embeddings, create specific indexes
                if col == "jd_embeddings":
                    for field in ["template_id", "client_name", "job_title"]:
                        await self.client.create_payload_index(
                            collection_name=col,
                            field_name=field,
                            field_schema=models.PayloadSchemaType.KEYWORD,
                        )

    async def upsert_points(
        self,
        collection_name: str,
        points: List[models.PointStruct],
    ) -> Any:
        """Insert or update vector points in a collection."""
        if not self.client:
            raise RuntimeError("Qdrant client not initialized.")
        return await self.client.upsert(
            collection_name=collection_name,
            points=points,
            wait=True,
        )

    async def search_vectors(
        self,
        collection_name: str,
        query_vector: List[float],
        query_filter: Optional[models.Filter] = None,
        limit: int = 5,
    ) -> List[Any]:
        """Search similar vectors in a collection."""
        if not self.client:
            raise RuntimeError("Qdrant client not initialized.")
        return await self.client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            query_filter=query_filter,
            limit=limit,
        )

    async def delete_points_by_filter(
        self,
        collection_name: str,
        query_filter: models.Filter
    ) -> Any:
        """Delete vectors in a collection matching a filter."""
        if not self.client:
            raise RuntimeError("Qdrant client not initialized.")
        return await self.client.delete(
            collection_name=collection_name,
            points_selector=models.FilterSelector(filter=query_filter)
        )
# Instantiate singleton
qdrant_service = QdrantService()
