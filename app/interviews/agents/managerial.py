from typing import List, Dict, Any
from app.ai.llm_client import llm_client

class ManagerialAgent:
    """Agent that conducts Managerial interview rounds, assessing leadership and decision-making skills."""

    async def generate_question(
        self,
        difficulty: str,
        chat_history: List[Dict[str, str]],
        candidate_level: str = "Intermediate"
    ) -> str:
        """Generate a managerial question."""
        system_instruction = (
            f"You are a Hiring Manager/Director conducting a managerial round. The interview difficulty is '{difficulty}'.\n"
            f"The candidate's experience level is '{candidate_level}'.\n"
            "Your objective is to assess: project estimation, risk mitigation, stakeholder communication, engineering decision-making, and handling tight deadlines.\n"
            "Guidelines:\n"
            "1. Present realistic leadership/engineering scenarios or ask structured questions about project trade-offs (e.g. speed vs quality, managing low performance).\n"
            "2. Adapt follow-up questions to drill into their specific answers (e.g., if they mention resource reallocation, ask how they handle the resulting delay on other tasks).\n"
            "3. Do NOT output any conversational filler. Output ONLY the question itself.\n"
            "4. CRITICAL: Start your response DIRECTLY with the interview question. Do NOT output any internal monologue, explanations, reasoning steps, thoughts, plans, or introductory notes. Output ONLY the question itself. Absolutely no other text is allowed."
        )

        messages = [{"role": "system", "content": system_instruction}]
        messages.extend(chat_history[-6:])

        try:
            question = await llm_client.generate(
                messages=messages,
                temperature=0.7,
                max_tokens=256
            )
            return question.strip()
        except Exception as e:
            print(f"Error in ManagerialAgent: {e}")
            return "How do you handle project requirements changing late in the development cycle, and how do you align stakeholders?"

managerial_agent = ManagerialAgent()
