from typing import List, Dict, Any, Optional
from app.ai.llm_client import llm_client


# ---------------------------------------------------------------------------
# Persona selector — picks the right interviewer based on role/skills/level
# ---------------------------------------------------------------------------

PERSONAS = {
    "data": {
        "name": "Raj",
        "title": "Senior Data Engineering Lead",
        "style": "analytical, precise, loves asking about pipelines, distributed systems, and data modeling",
        "topics": "data pipelines, Spark, Hadoop, SQL optimization, ETL, streaming, data warehousing, cloud data platforms",
    },
    "ml": {
        "name": "Dr. Priya",
        "title": "ML Research Engineer",
        "style": "curious, deep, asks about model internals, math intuition, and real-world deployment tradeoffs",
        "topics": "machine learning, deep learning, model evaluation, feature engineering, MLOps, transformers, computer vision, NLP",
    },
    "backend": {
        "name": "Arjun",
        "title": "Senior Backend Engineer",
        "style": "pragmatic, system-focused, asks about APIs, databases, scalability, and production reliability",
        "topics": "REST APIs, databases, caching, message queues, microservices, system design, FastAPI, Django, Node.js",
    },
    "frontend": {
        "name": "Sara",
        "title": "Senior Frontend Engineer",
        "style": "user-focused, detail-oriented, asks about performance, state management, and browser internals",
        "topics": "React, JavaScript, TypeScript, CSS, performance optimization, accessibility, state management",
    },
    "devops": {
        "name": "Kiran",
        "title": "DevOps & Platform Engineer",
        "style": "infrastructure-minded, asks about CI/CD, containers, reliability, and automation",
        "topics": "Docker, Kubernetes, CI/CD, cloud infrastructure, monitoring, Linux, networking, IaC",
    },
    "fullstack": {
        "name": "Arjun",
        "title": "Senior Full Stack Engineer",
        "style": "broad, practical, covers both frontend and backend with system design awareness",
        "topics": "REST APIs, React, databases, authentication, deployment, system design",
    },
    "general": {
        "name": "Alex",
        "title": "Senior Software Engineer",
        "style": "well-rounded, asks about fundamentals, problem-solving approach, and engineering best practices",
        "topics": "data structures, algorithms, system design, OOP, clean code, debugging",
    },
}

LEVEL_STYLE = {
    "Beginner": "Ask simple, foundational questions. Be encouraging and patient. Avoid jargon.",
    "Intermediate": "Ask practical questions about real-world usage. Expect working knowledge but not mastery.",
    "Advanced": "Dig into edge cases, tradeoffs, and design decisions. Expect strong depth.",
    "Expert": "Challenge them on architecture, leadership decisions, and deep internals. Treat them as a peer.",
}


def _select_persona(skills: List[str], domain: Optional[str], level: str) -> dict:
    """Pick the most appropriate interviewer persona based on skills and domain."""
    combined = " ".join(skills + ([domain] if domain else [])).lower()

    if any(k in combined for k in ["spark", "hadoop", "etl", "data engineer", "big data", "hive", "kafka", "airflow"]):
        persona = PERSONAS["data"]
    elif any(k in combined for k in ["machine learning", "deep learning", "nlp", "computer vision", "pytorch", "tensorflow", "ml", "ai", "generative"]):
        persona = PERSONAS["ml"]
    elif any(k in combined for k in ["react", "vue", "angular", "frontend", "css", "javascript", "typescript", "html"]):
        persona = PERSONAS["frontend"]
    elif any(k in combined for k in ["docker", "kubernetes", "devops", "ci/cd", "terraform", "ansible", "linux", "aws", "cloud"]):
        persona = PERSONAS["devops"]
    elif any(k in combined for k in ["fastapi", "django", "flask", "backend", "rest api", "microservice", "node"]):
        persona = PERSONAS["backend"]
    elif any(k in combined for k in ["full stack", "fullstack"]):
        persona = PERSONAS["fullstack"]
    else:
        persona = PERSONAS["general"]

    return persona


# ---------------------------------------------------------------------------
# Technical Agent
# ---------------------------------------------------------------------------

class TechnicalAgent:
    """
    Conducts technical interviews with a persona matched to the candidate's
    actual role/skills. Reacts to answers like a real human interviewer.
    """

    async def generate_question(
        self,
        resume_skills: List[str],
        difficulty: str,
        chat_history: List[Dict[str, str]],
        candidate_level: str = "Intermediate",
        domain: Optional[str] = None,
        experience_summary: Optional[str] = None,
    ) -> str:

        persona = _select_persona(resume_skills, domain, candidate_level)
        skills_str = ", ".join(resume_skills[:10]) if resume_skills else "software engineering"
        level_guidance = LEVEL_STYLE.get(difficulty, LEVEL_STYLE["Intermediate"])

        # Extract last Q&A from history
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
                f"You are {persona['name']}, a {persona['title']}. "
                f"You are interviewing a {difficulty}-level candidate ({candidate_level} experience).\n"
                f"Your interview style: {persona['style']}.\n"
                f"Question difficulty guidance: {level_guidance}\n"
                f"Relevant topics for this candidate: {persona['topics']}.\n"
                f"Candidate skills: {skills_str}.\n\n"
                "The candidate just answered your question. Respond EXACTLY like a real human interviewer:\n\n"
                "STEP 1 — React to their answer (1-2 sentences):\n"
                "  • If correct: confirm naturally. 'Yeah, exactly.' / 'That's right.' / 'Spot on.'\n"
                "  • If partially correct: 'You're on the right track — the one thing you missed is [X].'\n"
                "  • If wrong: 'Hmm, not quite — actually [brief correction in 1 sentence].'\n"
                "  • If they asked 'is that right?' or 'am I correct?': answer them DIRECTLY first.\n"
                "  • If vague or too short: 'Can you give me a concrete example of that?'\n"
                "  • If excellent: show genuine enthusiasm. 'Oh nice, you actually know that — most people don't.'\n\n"
                "STEP 2 — Flow into the next question naturally (no 'Next question:' label):\n"
                "  • Build on what they said if possible\n"
                "  • Match the difficulty to their level\n"
                "  • Stay in your domain — don't ask architecture questions to a junior dev\n\n"
                "TOTAL RESPONSE: max 4 sentences. Warm, sharp, conversational.\n"
                "NEVER show internal thoughts, reasoning steps, or planning. Talk directly to the candidate."
            )
            user_content = (
                f"Your last question: {last_question}\n"
                f"Candidate's answer: {last_answer}\n\n"
                "Respond naturally — react to their answer, then ask the next question."
            )
            messages = [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_content},
            ]

        else:
            # First question — no answer to react to yet
            exp_context = f"\nTheir background: {experience_summary[:300]}" if experience_summary else ""
            system_instruction = (
                f"You are {persona['name']}, a {persona['title']}.\n"
                f"You are starting a {difficulty}-level technical interview with a {candidate_level} candidate.\n"
                f"Your style: {persona['style']}.\n"
                f"Question difficulty guidance: {level_guidance}\n"
                f"Candidate's skills: {skills_str}.{exp_context}\n\n"
                "Ask your FIRST technical question. Keep it natural:\n"
                "• One brief opener sentence (optional): 'Alright, let's get into the technical side.'\n"
                "• Then ONE clear, focused question relevant to their actual skills and level.\n"
                "• DO NOT ask architecture questions to beginners.\n"
                "• DO NOT ask basic syntax questions to experts.\n"
                "• Max 3 sentences total.\n"
                "NEVER show internal thoughts."
            )
            messages = [
                {"role": "system", "content": system_instruction},
                *chat_history[-4:],
            ]

        try:
            response = await llm_client.generate(
                messages=messages,
                temperature=0.75,
                max_tokens=220,
            )
            return response.strip()
        except Exception as e:
            print(f"TechnicalAgent error: {e}")
            return "Alright, let's start with something practical — can you walk me through how you'd design a scalable data ingestion pipeline?"


technical_agent = TechnicalAgent()