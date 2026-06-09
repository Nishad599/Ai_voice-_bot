import httpx
from app.config import settings


def _detect_audio_format(audio_bytes: bytes) -> tuple[str, str]:
    """Detect audio format from file magic bytes and return (filename, mime_type)."""
    if audio_bytes[:4] == b'\x1aE\xdf\xa3':
        # WebM/Matroska container (from browser MediaRecorder)
        return "audio.webm", "audio/webm"
    elif audio_bytes[:4] == b'OggS':
        return "audio.ogg", "audio/ogg"
    elif audio_bytes[:4] == b'fLaC':
        return "audio.flac", "audio/flac"
    elif audio_bytes[:4] == b'RIFF':
        return "audio.wav", "audio/wav"
    elif len(audio_bytes) > 4 and audio_bytes[:3] == b'ID3':
        return "audio.mp3", "audio/mpeg"
    elif len(audio_bytes) > 1 and audio_bytes[0:2] == b'\xff\xfb':
        return "audio.mp3", "audio/mpeg"
    else:
        # Default to webm since browser MediaRecorder typically produces this
        return "audio.webm", "audio/webm"


class STTClient:
    """Client for Whisper Speech-to-Text transcription."""

    def __init__(self) -> None:
        self.api_url = settings.WHISPER_API_URL
        self.timeout = 60.0  # Longer timeout for larger audio files

    async def transcribe(self, audio_bytes: bytes, language: str = "en") -> str:
        """Transcribe audio bytes to text using Whisper API.
        
        Automatically detects audio format from the raw bytes so that
        browser-recorded webm/opus audio and server-side wav/mp3 files
        are both handled correctly.
        """
        if not audio_bytes:
            return ""

        filename, mime_type = _detect_audio_format(audio_bytes)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            files = {
                "file": (filename, audio_bytes, mime_type)
            }
            data = {
                "model": "whisper-1",
                "language": language
            }
            try:
                response = await client.post(
                    f"{self.api_url.rstrip('/')}/audio/transcriptions",
                    files=files,
                    data=data
                )
                if response.status_code == 200:
                    res_json = response.json()
                    return res_json.get("text", "")
                else:
                    raise RuntimeError(f"Whisper API error {response.status_code}: {response.text}")
            except httpx.HTTPError as e:
                raise RuntimeError(f"Whisper transcription request failed: {e}")

stt_client = STTClient()
