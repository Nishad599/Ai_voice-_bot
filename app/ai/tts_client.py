import httpx
from app.config import settings

class TTSClient:
    """Client for generating Text-to-Speech audio using Kokoro/XTTS."""

    def __init__(self) -> None:
        self.api_url = settings.TTS_API_URL
        self.timeout = 30.0

    async def text_to_speech(
        self,
        text: str,
        voice: str = "af_bella",
        response_format: str = "mp3"
    ) -> bytes:
        """Synthesize text to audio bytes."""
        if not text:
            return b""

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # Try OpenAI compatible endpoint: /v1/audio/speech
            try:
                response = await client.post(
                    f"{self.api_url.rstrip('/')}/audio/speech",
                    json={
                        "model": "kokoro",
                        "input": text,
                        "voice": voice,
                        "response_format": response_format
                    }
                )
                if response.status_code == 200:
                    return response.content
            except httpx.HTTPError:
                pass

            # Fallback to custom/XTTS direct endpoint if configured
            try:
                response = await client.post(
                    f"{self.api_url.rstrip('/')}/tts",
                    json={
                        "text": text,
                        "voice": voice,
                        "format": response_format
                    }
                )
                if response.status_code == 200:
                    return response.content
                else:
                    raise RuntimeError(f"TTS API error {response.status_code}: {response.text}")
            except httpx.HTTPError as e:
                raise RuntimeError(f"TTS synthesis request failed: {e}")

tts_client = TTSClient()
