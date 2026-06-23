import asyncio
from app.ai.llm_client import LLMClient

async def main():
    client = LLMClient()
    try:
        messages = [
            {"role": "system", "content": "You are an assistant."},
            {"role": "user", "content": "Hello!"}
        ]
        res = await client.generate(messages=messages)
        print("Success:", res)
    except Exception as e:
        print("Error:", e)

if __name__ == "__main__":
    asyncio.run(main())
