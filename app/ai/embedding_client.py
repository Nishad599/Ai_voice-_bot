import httpx
from typing import List
from app.config import settings

class EmbeddingClient:
    """Client for generating text embeddings using BGE-M3."""

    def __init__(self) -> None:
        self.base_url = settings.EMBEDDING_API_URL
        self.timeout = 10.0

    async def get_embedding(self, text: str) -> List[float]:
        """Generate a single vector embedding for the given text."""
        embeddings = await self.get_embeddings([text])
        if not embeddings:
            raise RuntimeError("Failed to generate embedding")
        return embeddings[0]

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate batch vector embeddings for the given list of texts."""
        if not texts:
            return []

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # Try OpenAI compatible endpoint /v1/embeddings
            try:
                response = await client.post(
                    f"{self.base_url.rstrip('/')}/embeddings",
                    json={
                        "input": texts,
                        "model": "bge-m3"
                    }
                )
                if response.status_code == 200:
                    data = response.json()
                    # OpenAI format: {"data": [{"embedding": [...]}, ...]}
                    if "data" in data and isinstance(data["data"], list):
                        return [item["embedding"] for item in data["data"]]
                    # Raw array list format: [[...], [...]]
                    if isinstance(data, list):
                        return data
            except httpx.HTTPError:
                pass

            # Fallback to TEI/custom endpoint format (/embed or /embeddings raw)
            try:
                response = await client.post(
                    f"{self.base_url.rstrip('/')}/embed",
                    json={"inputs": texts}
                )
                if response.status_code == 200:
                    return response.json()
            except httpx.HTTPError as e:
                raise RuntimeError(f"Embedding generation failed after all attempts: {e}")

        raise RuntimeError("Embedding generation service returned invalid status/format")

embedding_client = EmbeddingClient()
