from typing import Dict, Any
from app.ai.llm_client import llm_client

class ResumeAnalyzer:
    """Analyze resume raw text and extract structured profile data using LLM."""

    async def analyze(self, raw_text: str) -> Dict[str, Any]:
        """
        Analyze resume text and output JSON containing experience level, skills,
        experience summary, and structured info (education, projects, certs).
        """
        if not raw_text.strip():
            return {
                "level": "Beginner",
                "skills": [],
                "experience_summary": "Empty resume provided.",
                "extracted_info": {"education": [], "experience": [], "projects": [], "certifications": []}
            }

        system_instruction = (
            "You are an expert AI recruiter and resume parser. Your job is to extract comprehensive, "
            "accurate information from a candidate's resume and determine their overall seniority level "
            "and skill set. You must return your response STRICTLY as a JSON object with the following fields:\n"
            "1. 'level': A single string indicating experience level (must be one of: 'Beginner', 'Intermediate', 'Advanced', 'Expert').\n"
            "2. 'skills': A list of strings of technical skills, frameworks, tools, databases, and methodologies.\n"
            "3. 'experience_summary': A paragraph summarizing the candidate's career, key areas of expertise, and overall years of experience.\n"
            "4. 'extracted_info': An object containing lists/sub-objects for 'education' (list of schools, degrees, graduation years), "
            "'experience' (list of company names, roles, start/end dates, key achievements), "
            "'projects' (list of project names, descriptions, tech stacks used), and "
            "'certifications' (list of certificates/licences).\n\n"
            "Ensure the output conforms exactly to this structure. Return only valid JSON. Do not include markdown code block formatting in your raw response; output raw JSON only."
        )

        user_content = f"Here is the candidate's resume text:\n\n{raw_text}"

        messages = [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": user_content}
        ]

        try:
            profile = await llm_client.generate_json(
                messages=messages,
                temperature=0.1,  # Keep output deterministic
                max_tokens=2500
            )
            # Ensure fallback keys exist in case LLM misses any fields
            profile.setdefault("level", "Intermediate")
            profile.setdefault("skills", [])
            profile.setdefault("experience_summary", "")
            profile.setdefault("extracted_info", {})
            profile["extracted_info"].setdefault("education", [])
            profile["extracted_info"].setdefault("experience", [])
            profile["extracted_info"].setdefault("projects", [])
            profile["extracted_info"].setdefault("certifications", [])
            return profile
        except Exception as e:
            # Fallback parsing in case of failures
            print(f"Error in ResumeAnalyzer LLM processing: {e}")
            return {
                "level": "Intermediate",
                "skills": [],
                "experience_summary": "Failed to fully parse experience summary automatically.",
                "extracted_info": {"education": [], "experience": [], "projects": [], "certifications": []}
            }

resume_analyzer = ResumeAnalyzer()
