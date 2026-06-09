from typing import List, Dict, Any, Optional
from app.ai.llm_client import llm_client


LEVEL_TONE = {
    "Beginner": "Be encouraging and gentle. Ask simple situational questions. Don't overwhelm them.",
    "Intermediate": "Be warm but professional. Ask standard behavioral questions with some depth.",
    "Advanced": "Be direct and expect detailed, structured answers. Probe for leadership and ownership.",
    "Expert": "Treat them as a peer. Ask about organizational impact, vision, and culture building.",
}


class HRAgent:
    """
    Conducts HR rounds like a real HR director — empathetic, warm,
    acknowledging answers and reacting like a human before the next question.
    """

    async def generate_question(
        self,
        difficulty: str,
        chat_history: List[Dict[str, str]],
        candidate_name: str = "the candidate",
        candidate_level: str = "Intermediate",
        experience_summary: Optional[str] = None,
    ) -> str:

        level_tone = LEVEL_TONE.get(difficulty, LEVEL_TONE["Intermediate"])

        last_answer = ""
        last_question = ""
        for msg in reversed(chat_history):
            if msg["role"] == "user" and not last_answer:
                last_answer = msg["content"]
            elif msg["role"] == "assistant" and not last_question:
                last_question = msg["content"]
            if last_answer and last_question:
                break

        has_history = bool(last_answer and last_question)

        if has_history:
            system_instruction = (
                "You are Sarah, an experienced HR Director conducting a behavioral interview.\n"
                f"Candidate level: {candidate_level}. Tone guidance: {level_tone}\n\n"
                "The candidate just answered. Respond like a real human HR interviewer:\n\n"
                "STEP 1 — Acknowledge their answer (1-2 sentences):\n"
                "  • Positive/strong answer: 'That sounds like a really tough situation — good on you for handling it that way.'\n"
                "  • Vague answer: 'I appreciate that — could you give me a specific example?'\n"
                "  • If they asked 'is that right?' or 'was that okay?': reassure them directly first.\n"
                "  • Honest/vulnerable answer: 'I really appreciate you being candid about that.'\n"
                "  • Short answer: 'Interesting — tell me a bit more about that.'\n\n"
                "STEP 2 — Flow naturally into the next behavioral question:\n"
                "  • Use STAR-style prompts: 'Tell me about a time when...', 'How did you handle...'\n"
                "  • Match depth to their level\n"
                "  • Don't repeat topics already covered\n\n"
                "Max 4 sentences total. Warm, human, conversational.\n"
                "NEVER show internal thoughts or reasoning."
            )
            user_content = (
                f"Your last question: {last_question}\n"
                f"Candidate answered: {last_answer}\n\n"
                "Acknowledge their answer and ask the next HR question naturally."
            )
            messages = [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_content},
            ]
        else:
            exp_context = f"\nTheir background: {experience_summary[:200]}" if experience_summary else ""
            system_instruction = (
                "You are Sarah, an experienced HR Director starting a behavioral interview.\n"
                f"Candidate level: {candidate_level}. Tone: {level_tone}{exp_context}\n\n"
                "Start naturally and ask your first behavioral question.\n"
                "Optional brief opener (1 sentence), then the question. Max 3 sentences.\n"
                "Tone: warm, professional. NEVER show internal thoughts."
            )
            messages = [
                {"role": "system", "content": system_instruction},
                *chat_history[-4:],
            ]

        try:
            response = await llm_client.generate(
                messages=messages,
                temperature=0.75,
                max_tokens=200,
            )
            return response.strip()
        except Exception as e:
            print(f"HRAgent error: {e}")
            return "That's really helpful to know. Can you tell me about a time you had to navigate a difficult situation with a teammate or manager?"


hr_agent = HRAgent()