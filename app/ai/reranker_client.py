import httpx
from typing import List, Dict, Any
from app.config import settings

class RerankerClient:
    """Client for reranking query results using BGE Reranker v2."""

    def __init__(self) -> None:
        self.api_url = settings.RERANKER_API_URL
        self.timeout = 10.0

    async def rerank(
        self,
        query: str,
        documents: List[str],
        top_n: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Rank the given documents against the query.
        Returns a list of dicts: [{"index": int, "score": float, "text": str}]
        """
        if not documents:
            return []

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.api_url.rstrip('/')}/rerank",
                    json={
                        "query": query,
                        "documents": documents,
                        "top_n": top_n
                    }
                )
                if response.status_code == 200:
                    data = response.json()
                    # TEI format returns a list of results directly:
                    # [{"index": 0, "score": 0.99}, ...]
                    results = []
                    if isinstance(data, list):
                        for item in data:
                            idx = item.get("index")
                            results.append({
                                "index": idx,
                                "score": item.get("score", 0.0),
                                "text": documents[idx] if idx < len(documents) else ""
                            })
                        return results
                    # Standard dict response: {"results": [{"index": 0, "score": 0.99}, ...]}
                    elif "results" in data:
                        for item in data["results"]:
                            idx = item.get("index")
                            results.append({
                                "index": idx,
                                "score": item.get("score", 0.0),
                                "text": documents[idx] if idx < len(documents) else ""
                            })
                        return results
                else:
                    raise RuntimeError(f"Reranker API error {response.status_code}: {response.text}")
            except httpx.HTTPError as e:
                # Fallback to no-op (return in original order with 1.0 scores)
                print(f"Warning: Reranker request failed, returning unranked items. Error: {e}")
                return [
                    {"index": i, "score": 1.0 - (i * 0.1), "text": doc}
                    for i, doc in enumerate(documents)
                ][:top_n]

        return []

reranker_client = RerankerClient()
