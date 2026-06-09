from typing import Dict, Any
from app.ai.llm_client import llm_client

class CodingEvaluator:
    """Evaluates programming submissions using static inputs and LLM feedback analysis."""

    async def evaluate_submission(
        self,
        question_title: str,
        question_description: str,
        language: str,
        code: str,
        sandbox_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Perform AI code review assessing readability, optimization, edge cases, and style."""
        system_instruction = (
            "You are a Principal Software Engineer conducting a code review for a candidate submission.\n"
            "Assess the candidate's solution on:\n"
            "1. Correctness: Does it solve the problem logically? (Note the sandbox execution results).\n"
            "2. Optimization: Is it efficient? Are there better algorithms or data structures?\n"
            "3. Readability & Style: Are variable names clear? Is the formatting tidy? Is it well-commented?\n"
            "4. Edge Cases: Does it handle nulls, empty inputs, or overflow?\n\n"
            "You MUST return your output STRICTLY as a JSON object containing:\n"
            "- 'correctness': score from 0 to 100.\n"
            "- 'optimization': score from 0 to 100.\n"
            "- 'style': score from 0 to 100.\n"
            "- 'overall': weighted overall score from 0 to 100.\n"
            "- 'feedback': detailed markdown review highlighting strengths and areas for improvement.\n"
            "- 'complexity': an object with 'time' (e.g. 'O(NlogN)') and 'space' (e.g. 'O(1)').\n"
            "Do not output markdown code blocks. Output raw JSON only."
        )

        sandbox_summary = (
            f"Execution Status: {sandbox_result.get('status')}\n"
            f"Passed Test Cases: {sandbox_result.get('passed_test_cases')}/{sandbox_result.get('total_test_cases')}\n"
            f"Error Message: {sandbox_result.get('error_message')}\n"
            f"Execution Runtime: {sandbox_result.get('runtime_ms')} ms"
        )

        user_content = (
            f"Question Title: {question_title}\n"
            f"Question Description: {question_description}\n"
            f"Language: {language}\n"
            f"Candidate Code:\n```\n{code}\n```\n\n"
            f"Sandbox Runner Metrics:\n{sandbox_summary}"
        )

        try:
            review = await llm_client.generate_json(
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_content}
                ],
                temperature=0.2
            )
            # Ensure defaults
            review.setdefault("correctness", 50)
            review.setdefault("optimization", 50)
            review.setdefault("style", 50)
            review.setdefault("overall", 50)
            review.setdefault("feedback", "AI assessment failed to generate feedback.")
            review.setdefault("complexity", {"time": "Unknown", "space": "Unknown"})
            return review
        except Exception as e:
            print(f"Error in CodingEvaluator: {e}")
            # Safe default fallback
            correctness_score = 100 if sandbox_result.get("status") == "SUCCESS" else 0
            return {
                "correctness": correctness_score,
                "optimization": 50,
                "style": 50,
                "overall": (correctness_score + 50) // 2,
                "feedback": f"Sandbox execution completed with status {sandbox_result.get('status')}. Automated code review error: {e}",
                "complexity": {"time": "Unknown", "space": "Unknown"}
            }

coding_evaluator = CodingEvaluator()
