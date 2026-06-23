from openai import AsyncOpenAI
from typing import AsyncGenerator, Dict, Any, List, Optional
import json
import re

from app.config import settings


def _strip_thinking_tags(text: str) -> str:
    """Remove Qwen3 <think>...</think> reasoning blocks from model output.
    
    Qwen3 models produce internal chain-of-thought wrapped in <think> tags
    before the actual response. This strips all such blocks so only the
    user-facing answer remains.
    """
    # Remove <think>...</think> blocks (including multi-line, greedy)
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    return cleaned.strip()


class LLMClient:
    """Async wrapper for the OpenAI-compatible vLLM server."""

    def __init__(self) -> None:
        self.client = AsyncOpenAI(
            base_url=settings.VLLM_BASE_URL,
            api_key="local-vllm-key"
        )
        self.default_model = settings.VLLM_MODEL_NAME

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1024,
        response_format: Optional[Dict[str, Any]] = None,
        model: Optional[str] = None,
    ) -> str:
        """Generate a response for the given conversation messages."""
        try:
            response = await self.client.chat.completions.create(
                model=model or self.default_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": False}
                },
            )
            raw = response.choices[0].message.content or ""
            return _strip_thinking_tags(raw)
        except Exception as e:
            # Fallback/logging could be added here
            raise RuntimeError(f"LLM Generation failed: {e}")

    async def generate_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 2048,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate and parse a structured JSON response from the LLM."""
        response_text = await self.generate(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            model=model,
        )
        cleaned = _strip_thinking_tags(response_text).strip()
        
        import re
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
        if match:
            cleaned = match.group(1).strip()
        else:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end != -1 and end > start:
                cleaned = cleaned[start:end+1]
            
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"LLM returned invalid JSON: {cleaned}. Error: {e}")

    async def generate_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1024,
        model: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """Stream the generated response tokens as they arrive."""
        try:
            stream = await self.client.chat.completions.create(
                model=model or self.default_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": False}
                },
            )
            buffer = ""
            inside_think = False
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    token = chunk.choices[0].delta.content
                    buffer += token
                    # Simple state: skip tokens inside <think> blocks
                    if "<think>" in buffer and not inside_think:
                        inside_think = True
                    if inside_think and "</think>" in buffer:
                        # Strip the entire thinking block and yield remainder
                        buffer = re.sub(r"<think>.*?</think>", "", buffer, flags=re.DOTALL)
                        inside_think = False
                    if not inside_think and buffer:
                        yield buffer
                        buffer = ""
            # Flush remaining buffer
            if buffer and not inside_think:
                yield _strip_thinking_tags(buffer)
        except Exception as e:
            raise RuntimeError(f"LLM Streaming failed: {e}")

llm_client = LLMClient()
