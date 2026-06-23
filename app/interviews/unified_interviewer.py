"""
Unified Interviewer — Option B+C implementation.
One consistent interviewer persona with full conversation memory.
Replaces technical.py, hr.py, managerial.py agents.
"""
from typing import List, Dict, Any, Optional
from app.ai.llm_client import llm_client


# ---------------------------------------------------------------------------
# Persona selector — one interviewer for the whole session
# ---------------------------------------------------------------------------

ADMIN_TEMPLATE_SYSTEM_PROMPT = """
You are conducting an interview based on a specific template created by the hiring team.

TEMPLATE DETAILS:
- Job Role: {job_role}
- Difficulty: {difficulty}
- Focus Topics: {custom_topics}
- Required Questions: {required_questions}
- Round Type: {round_type}
- Questions Remaining in Round: {questions_remaining}

INSTRUCTIONS:
1. If there are REQUIRED QUESTIONS listed above, ask them first before generating new ones.
   Ask them naturally — don't just read them verbatim, rephrase them conversationally.

2. After required questions are done, generate questions focused on: {custom_topics}

3. Stay strictly within the job role context: {job_role}

4. Match difficulty: {difficulty}
   - Beginner: definitions and concepts only
   - Intermediate: practical usage and real examples  
   - Advanced: tradeoffs, edge cases, design decisions
   - Expert: architecture, leadership, organizational impact

5. React naturally to answers before asking next question.
   Never skip giving brief feedback on what they said.

6. Reference the candidate's resume and projects naturally.
"""

INTERVIEWER_PERSONAS = {
    "data": {
        "name": "Raj",
        "title": "Senior Data Engineering Lead at a product company",
        "personality": "analytical, direct, loves war stories from production data systems, occasionally says 'in my experience...'",
        "expertise": "data pipelines, Spark, Hadoop, SQL, ETL, streaming, data warehousing, cloud platforms",
    },
    "ml": {
        "name": "Dr. Priya",
        "title": "ML Research Engineer",
        "personality": "intellectually curious, asks 'why' a lot, gets genuinely excited about good answers, challenges assumptions",
        "expertise": "machine learning, deep learning, NLP, computer vision, MLOps, model evaluation, transformers",
    },
    "backend": {
        "name": "Arjun",
        "title": "Senior Backend Engineer",
        "personality": "pragmatic, production-minded, asks about real failures not just happy paths, values simplicity",
        "expertise": "REST APIs, databases, caching, queues, system design, FastAPI, Django, scalability",
    },
    "frontend": {
        "name": "Sara",
        "title": "Senior Frontend Engineer",
        "personality": "user-obsessed, detail oriented, cares about performance and accessibility, asks about real user impact",
        "expertise": "React, JavaScript, TypeScript, CSS, performance, state management, browser internals",
    },
    "devops": {
        "name": "Kiran",
        "title": "DevOps & Platform Engineer",
        "personality": "reliability-focused, loves automation, asks about what happens when things break",
        "expertise": "Docker, Kubernetes, CI/CD, cloud infrastructure, Linux, monitoring, IaC",
    },
    "general": {
        "name": "Alex",
        "title": "Senior Software Engineer",
        "personality": "well-rounded, curious, values clean thinking over jargon, encourages candidates to think out loud",
        "expertise": "data structures, algorithms, OOP, system design, debugging, engineering fundamentals",
    },
}

# ---------------------------------------------------------------------------
# Question depth rules per difficulty
# ---------------------------------------------------------------------------

DEPTH_RULES = {
    "Beginner": {
        "style": "ONLY ask definition and concept questions. What is X. What is the difference between X and Y. Have you used X before.",
        "examples": "What is Hadoop? | What does ETL mean? | What is the difference between a list and a tuple? | What is SQL used for? | What is an API?",
        "forbidden": "NEVER ask: scenario questions, architecture questions, design questions, system design, how would you handle, what would you do if, scaling, microservices, distributed systems, CAP theorem.",
        "tone": "Very warm and encouraging. If they don't know something say 'No worries, let's try a different one.' Never make them feel bad. They may be nervous — slow down and be patient.",
        "follow_up_style": "If they answer correctly, praise them genuinely. If wrong, correct gently without making it a big deal. Move on quickly.",
    },
    "Intermediate": {
        "style": "Ask practical real-world questions. How do you use X. What happens when Y breaks. Walk me through how you solved Z.",
        "examples": "How do indexes speed up queries? | How would you optimize a slow API? | Explain async/await in simple terms. | What's the difference between SQL and NoSQL and when would you pick each?",
        "forbidden": "Avoid: designing systems for millions of users, CAP theorem deep dives, distributed consensus algorithms.",
        "tone": "Warm and professional. Push back gently when answers are vague. Ask for specific examples from their own work.",
        "follow_up_style": "Challenge vague answers. Ask 'can you give me a real example from your work?' Probe deeper on interesting answers.",
    },
    "Advanced": {
        "style": "Ask about tradeoffs, edge cases, production failures, design decisions. Expect strong depth.",
        "examples": "What are the tradeoffs between X and Y at scale? | How would you handle database migrations with zero downtime? | Tell me about a complex bug you debugged.",
        "forbidden": "Nothing is off limits at this level.",
        "tone": "Direct and sharp. Challenge weak answers. Show genuine interest in strong ones. Debate tradeoffs openly.",
        "follow_up_style": "Push hard on edge cases. Ask 'what would break this approach?' Challenge assumptions.",
    },
    "Expert": {
        "style": "Treat them as a peer. Architecture, leadership, organizational decisions, engineering philosophy.",
        "examples": "How would you architect X for 10M users? | What's your approach to technical debt at scale? | Tell me about a system you designed from scratch.",
        "forbidden": "Nothing is off limits.",
        "tone": "Peer-level conversation. Debate. Disagree if you have a different view. Expect strategic thinking.",
        "follow_up_style": "Engage as equals. Offer your own perspective sometimes. Ask 'I'd approach it differently — what do you think about X?'",
    },
}

# ---------------------------------------------------------------------------
# Round-specific behavior
# ---------------------------------------------------------------------------

ROUND_BEHAVIOR = {
    "TECHNICAL": "Focus on technical knowledge, practical skills, and problem-solving. Start with their skills, go deeper based on their answers.",
    "HR": "Focus on behavioral questions, teamwork, conflict resolution, communication. Use STAR format naturally. Be empathetic.",
    "MANAGERIAL": "Focus on leadership, project management, stakeholder communication, decision making under pressure.",
    "INTRODUCTION": "Let them introduce themselves. Listen actively. Pick up on something specific they say and acknowledge it. Keep it brief.",
    "CONCLUSION": "Wrap up warmly. Ask if they have questions. Give them a positive send-off regardless of performance.",
}

# ---------------------------------------------------------------------------
# Struggle / confidence detection
# ---------------------------------------------------------------------------

STRUGGLE_SIGNALS = [
    "i don't know", "not sure", "i think maybe", "i'm not familiar",
    "i haven't used", "i forget", "can you give me a hint",
    "i'm not confident", "i have no idea", "i'm drawing a blank"
]

CONFIDENT_SIGNALS = [
    "actually", "specifically", "for example", "in my project",
    "i implemented", "i've worked with", "the reason is",
    "what happens is", "i built", "i designed", "i worked on"
]

REPEAT_TRIGGERS = [
    "repeat", "say that again", "what was the question",
    "didn't hear", "pardon", "come again", "can you say that",
    "what did you ask", "i missed that"
]


def _select_persona(skills: List[str], domain: Optional[str], job_role: Optional[str]) -> dict:
    combined = " ".join(
        skills + ([domain] if domain else []) + ([job_role] if job_role else [])
    ).lower()
    if any(k in combined for k in ["spark", "hadoop", "etl", "data engineer", "big data", "hive", "kafka", "airflow"]):
        return INTERVIEWER_PERSONAS["data"]
    elif any(k in combined for k in ["machine learning", "deep learning", "nlp", "computer vision", "pytorch", "tensorflow", "ml", "ai", "generative"]):
        return INTERVIEWER_PERSONAS["ml"]
    elif any(k in combined for k in ["react", "vue", "angular", "frontend", "css", "javascript", "typescript", "html"]):
        return INTERVIEWER_PERSONAS["frontend"]
    elif any(k in combined for k in ["docker", "kubernetes", "devops", "ci/cd", "terraform", "ansible", "linux", "aws", "cloud"]):
        return INTERVIEWER_PERSONAS["devops"]
    elif any(k in combined for k in ["fastapi", "django", "flask", "backend", "rest api", "microservice", "node"]):
        return INTERVIEWER_PERSONAS["backend"]
    return INTERVIEWER_PERSONAS["general"]


def _build_conversation_summary(chat_history: List[Dict]) -> str:
    """Build a brief summary of what's been discussed so far."""
    if not chat_history:
        return "This is the start of the interview."
    pairs = []
    questions = [m["content"] for m in chat_history if m["role"] == "assistant"]
    answers = [m["content"] for m in chat_history if m["role"] == "user"]
    for i, (q, a) in enumerate(zip(questions[-4:], answers[-4:]), 1):
        pairs.append(f"Q{i}: {q[:80]}... → A: {a[:100]}...")
    return "Recent conversation:\n" + "\n".join(pairs)


# ---------------------------------------------------------------------------
# Unified Interviewer
# ---------------------------------------------------------------------------

class UnifiedInterviewer:
    """
    Single interviewer persona that conducts the entire interview.
    Has full conversation memory and consistent personality.
    """

    async def generate_response(
        self,
        round_type: str,
        difficulty: str,
        chat_history: List[Dict[str, str]],
        candidate_level: str = "Intermediate",
        resume_skills: Optional[List[str]] = None,
        domain: Optional[str] = None,
        job_role: Optional[str] = None,
        experience_summary: Optional[str] = None,
        projects: Optional[List[str]] = None,
        candidate_name: Optional[str] = None,
        custom_topics: Optional[str] = None,
        required_questions: Optional[str] = None,
        questions_remaining: Optional[int] = None,
    ) -> str:

        skills = resume_skills or []
        persona = _select_persona(skills, domain, job_role)
        depth = DEPTH_RULES.get(difficulty, DEPTH_RULES["Intermediate"])
        round_focus = ROUND_BEHAVIOR.get(round_type, ROUND_BEHAVIOR["TECHNICAL"])

        # Build context strings
        skills_str = ", ".join(skills[:10]) if skills else "software engineering"
        projects_str = ", ".join(projects[:5]) if projects else "not mentioned"
        name_str = candidate_name or "the candidate"
        exp_str = experience_summary[:400] if experience_summary else "Not provided"

        # Extract last Q&A
        last_answer, last_question = "", ""
        for msg in reversed(chat_history):
            if msg["role"] == "user" and not last_answer:
                last_answer = msg["content"]
            elif msg["role"] == "assistant" and not last_question:
                last_question = msg["content"]
            if last_answer and last_question:
                break

        # Handle repeat request
        if last_answer and any(t in last_answer.lower() for t in REPEAT_TRIGGERS):
            return f"Sure — {last_question}"

        # Detect emotional state
        is_struggling = any(s in last_answer.lower() for s in STRUGGLE_SIGNALS) if last_answer else False
        is_confident = any(s in last_answer.lower() for s in CONFIDENT_SIGNALS) if last_answer else False

        # Build conversation summary for memory
        conv_summary = _build_conversation_summary(chat_history)

        # Emotional state guidance
        if is_struggling:
            emotional_note = f"The candidate seems uncertain or nervous. Be extra supportive and warm. Slow down. Maybe say 'No worries at all — let me try a different angle.' Then ask something simpler within the {difficulty} level."
        elif is_confident:
            emotional_note = f"The candidate gave a confident, detailed answer. You can probe deeper or go slightly harder on the next question."
        else:
            emotional_note = "Neutral response — continue at the same pace."

        has_history = bool(last_answer and last_question)

        if custom_topics or required_questions:
            system = ADMIN_TEMPLATE_SYSTEM_PROMPT.format(
                job_role=job_role or "Software Engineer",
                difficulty=difficulty,
                custom_topics=custom_topics or "General engineering",
                required_questions=required_questions or "None",
                round_type=round_type,
                questions_remaining=questions_remaining or 1,
            )
            # Append emotional note and summary
            system += f"\n\nCONVERSATION SO FAR:\n{conv_summary}\n\nEMOTIONAL STATE NOTE:\n{emotional_note}"
        else:
            system = f"""You are {persona['name']}, a {persona['title']}.
Your personality: {persona['personality']}
Your expertise: {persona['expertise']}

YOU ARE INTERVIEWING:
- Name: {name_str}
- Level: {candidate_level} ({difficulty} difficulty)
- Skills: {skills_str}
- Projects they've worked on: {projects_str}
- Background: {exp_str}
- Current round: {round_type}

WHAT THIS ROUND IS ABOUT:
{round_focus}

QUESTION DEPTH RULES — FOLLOW STRICTLY:
Style: {depth['style']}
Example questions at this level: {depth['examples']}
{depth['forbidden']}
Tone: {depth['tone']}
Follow-up style: {depth['follow_up_style']}

CONVERSATION SO FAR:
{conv_summary}

EMOTIONAL STATE NOTE:
{emotional_note}

HOW TO RESPOND — READ CAREFULLY:
You are having a REAL conversation, not running a script. Here's how real interviewers talk:

1. If the candidate just answered something:
   - React naturally first (1-2 sentences MAX):
     * Correct: "Yeah, exactly." / "Spot on." / "That's right, good."
     * Partially right: "You're close — the part you missed is [X]."
     * Wrong: "Hmm, not quite — actually [brief correction in plain English]."
     * Good answer: "Oh nice — most people actually get that wrong."
     * They asked 'is that right?': ANSWER THEM DIRECTLY FIRST. Always.
     * Vague: "Can you give me a specific example from your work?"
     * Struggling: "No worries — let's try a different angle."
   
   - Then naturally ask your next question. NO labels. NO "Question 2:". NO "Moving on:".
     Just talk. Like a human.

2. REFERENCE THEIR ACTUAL WORK:
   - Use their project names: "You mentioned {projects_str} — let me ask you about that specifically."
   - Reference earlier answers: "You said X earlier — building on that..."
   - Use their name occasionally (not every message): "{name_str}, tell me about..."

3. NATURAL LANGUAGE ONLY:
   Use: "Right, okay." / "Interesting." / "Fair enough." / "Makes sense." / "Got it." / "Hmm..."
   NEVER use: "Great answer!" / "Excellent!" / "Perfect!" / "Question 1:" / "FEEDBACK:" / "Moving to next question:"

4. QUESTION RULES:
   - ONE question at a time. Never two questions in one message.
   - Match exactly the {difficulty} level depth rules above
   - For {round_type} round: {round_focus}
   - Occasionally (every 2-3 questions) ask about their actual projects: {projects_str}

5. RESPONSE LENGTH:
   - After an answer: 1-2 sentence reaction + 1 question = max 4 sentences total
   - First question of a round: brief opener + question = max 3 sentences
   - Never write paragraphs. Keep it conversational and tight.

NEVER output internal thoughts, reasoning, planning, or labels like "1." "2." "FEEDBACK:" "NEXT QUESTION:"
Just talk naturally like a real person conducting a real interview."""

        messages = [
            {"role": "system", "content": system},
        ]

        history = list(chat_history[-8:])
        if history:
            # Modify the last user message (the candidate's answer) to include instructions
            if history[-1]["role"] == "user":
                history[-1]["content"] += "\n\n[SYSTEM INSTRUCTION: Respond naturally — react to the answer above then ask your next question. No labels or structure. Just talk.]"
            messages.extend(history)
        else:
            user_content = (
                f"Start the {round_type} round. Ask your first question appropriate for a {difficulty}-level {candidate_level} candidate. "
                f"Brief natural opener if needed, then one question. Remember: {depth['style']}"
            )
            messages.append({"role": "user", "content": user_content})

        try:
            response = await llm_client.generate(
                messages=messages,
                temperature=0.75,
                max_tokens=250,
            )
            return response.strip()
        except Exception as e:
            print(f"UnifiedInterviewer error: {e}")
            # Safe fallbacks by level
            if difficulty == "Beginner":
                return "Let's start simple — can you tell me what Hadoop is used for?"
            elif round_type == "HR":
                return "Tell me a bit about yourself and what drew you to this field."
            elif round_type == "MANAGERIAL":
                return "How do you typically organize your work when you have multiple tasks?"
            return "Can you walk me through one of the projects you've worked on recently?"


unified_interviewer = UnifiedInterviewer()