"""
Coding challenge generator with strict stdin/stdout format and verified test cases.
"""
import json
from typing import List, Dict, Any, Optional
from app.ai.llm_client import llm_client


async def generate_coding_challenge(
    difficulty: str,
    skills: List[str],
    domain: Optional[str] = None,
    question_index: int = 0,
) -> Dict[str, Any]:
    skills_str = ", ".join(skills[:6]) if skills else "Python, algorithms"
    if domain:
        skills_str += f", {domain}"

    system = (
        "You are creating a coding interview challenge. "
        "Output ONLY a raw JSON object (no markdown) with these exact keys:\n"
        "{\n"
        '  "title": "short title",\n'
        '  "description": "problem statement",\n'
        '  "starter_code": "python starter code with main block that reads stdin",\n'
        '  "language": "python",\n'
        '  "input_format": "exact description of stdin format",\n'
        '  "output_format": "exact description of stdout format",\n'
        '  "test_cases": [\n'
        '    {"input": "exact stdin string", "expected_output": "exact stdout string"},\n'
        '    {"input": "exact stdin string", "expected_output": "exact stdout string"},\n'
        '    {"input": "exact stdin string", "expected_output": "exact stdout string"}\n'
        "  ]\n"
        "}\n\n"
        "STRICT RULES:\n"
        "1. Use ONLY simple stdin formats: integers, space-separated numbers, or one item per line\n"
        "2. NO tuples, NO dicts, NO complex Python literals as input\n"
        "3. expected_output must be EXACTLY what print() produces — compute manually\n"
        "4. Test case 1: normal. Test case 2: edge case. Test case 3: another edge\n"
        "5. starter_code must read from sys.stdin and print the answer\n"
        "6. Standard library only — no numpy, pandas, etc.\n"
        "7. Problem must be solvable in 15 minutes\n\n"
        "GOOD input example: '5\\n3 1 4 1 5' (first line = n, second = numbers)\n"
        "BAD input example: '[(1, Alice, USA)]' (never use complex literals)"
    )

    user = (
        f"Create a '{difficulty}' level Python coding challenge for candidate with skills: {skills_str}.\n"
        "Keep the input/output format dead simple — integers or words only.\n"
        "Manually verify each expected_output is correct before including it."
    )

    # Temporary override: Always use fallback for now
    if question_index > 0:
        return _fallback_challenge(difficulty, language="sql")
    return _fallback_challenge(difficulty)


def _format_description(desc: str, input_fmt: str, output_fmt: str, test_cases: list) -> str:
    """Format a clean problem statement with examples."""
    parts = [desc]
    if input_fmt:
        parts.append(f"\n**Input format:** {input_fmt}")
    if output_fmt:
        parts.append(f"**Output format:** {output_fmt}")
    if test_cases:
        tc = test_cases[0]
        parts.append(f"\n**Example:**\nInput:\n```\n{tc['input']}\n```\nOutput:\n```\n{tc['expected_output']}\n```")
    return "\n".join(parts)


async def _verify_test_cases(
    title: str,
    description: str,
    input_format: str,
    output_format: str,
    test_cases: List[Dict],
) -> List[Dict]:
    """Second-pass LLM verification of expected outputs."""
    if not test_cases:
        return []

    system = (
        "You are verifying test cases for a coding problem. "
        "For each test case, mentally run the correct solution and check the expected_output. "
        "Fix any wrong expected_output values. "
        "Return ONLY a raw JSON array: "
        '[{"input": "...", "expected_output": "..."}, ...] '
        "No markdown, no explanation."
    )

    user = (
        f"Problem: {title}\n"
        f"Description: {description}\n"
        f"Input format: {input_format}\n"
        f"Output format: {output_format}\n\n"
        f"Test cases to verify:\n{json.dumps(test_cases, indent=2)}\n\n"
        "Fix any wrong expected_output values and return the corrected array."
    )

    try:
        result = await llm_client.generate(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.0,
            max_tokens=600,
        )
        clean = result.strip()
        if clean.startswith("["):
            verified = json.loads(clean)
            if isinstance(verified, list) and len(verified) > 0:
                return verified
    except Exception as e:
        print(f"Verification error: {e}")

    return test_cases


def _fallback_challenge(difficulty: str, language: str = "python") -> Dict[str, Any]:
    """Pre-verified fallback challenges with simple stdin format."""
    if language.lower() == "sql":
        return {
            "title": "High Salary Employees",
            "description": (
                "Write an SQL query to find the names of all employees who have a salary greater than 50000.\n\n"
                "**Table:** employees\n"
                "| Column | Type |\n"
                "|---|---|\n"
                "| id | INT |\n"
                "| name | TEXT |\n"
                "| salary | INT |\n\n"
                "**Output format:** Return just the names, one per line."
            ),
            "starter_code": "-- Write your SQL query here\nSELECT name FROM employees WHERE salary > 50000;",
            "language": "sql",
            "test_cases": [
                {
                    "input": "CREATE TABLE employees (id INT, name TEXT, salary INT);\nINSERT INTO employees VALUES (1, 'Alice', 60000), (2, 'Bob', 40000), (3, 'Charlie', 55000);",
                    "expected_output": "Alice\nCharlie"
                }
            ]
        }

    challenges = {
        "Beginner": {
            "title": "Two Sum",
            "description": (
                "Given a list of integers and a target, find two numbers that add up to the target and return their indices.\n\n"
                "**Input format:** First line has N integers space-separated. Second line has the target.\n"
                "**Output format:** Two indices space-separated.\n\n"
                "**Example:**\nInput:\n```\n2 7 11 15\n9\n```\nOutput:\n```\n0 1\n```"
            ),
            "starter_code": "import sys\n\ndef two_sum(nums, target):\n    # Write your solution here\n    pass\n\nif __name__ == '__main__':\n    lines = sys.stdin.read().strip().split('\\n')\n    nums = list(map(int, lines[0].split()))\n    target = int(lines[1])\n    result = two_sum(nums, target)\n    print(result[0], result[1])",
            "language": "python",
            "test_cases": [
                {"input": "2 7 11 15\n9", "expected_output": "0 1"},
                {"input": "3 2 4\n6", "expected_output": "1 2"},
                {"input": "3 3\n6", "expected_output": "0 1"},
            ],
        },
        "Intermediate": {
            "title": "Longest Substring Without Repeating Characters",
            "description": (
                "Find the length of the longest substring without repeating characters.\n\n"
                "**Input format:** A single string.\n"
                "**Output format:** A single integer.\n\n"
                "**Example:**\nInput:\n```\nabcabcbb\n```\nOutput:\n```\n3\n```"
            ),
            "starter_code": "import sys\n\ndef length_of_longest_substring(s):\n    # Write your solution here\n    pass\n\nif __name__ == '__main__':\n    s = sys.stdin.read().strip()\n    print(length_of_longest_substring(s))",
            "language": "python",
            "test_cases": [
                {"input": "abcabcbb", "expected_output": "3"},
                {"input": "bbbbb", "expected_output": "1"},
                {"input": "pwwkew", "expected_output": "3"},
            ],
        },
        "Advanced": {
            "title": "Min Window Substring",
            "description": (
                "Given strings s and t, return the minimum window substring of s containing all characters of t.\n\n"
                "**Input format:** First line is s, second line is t.\n"
                "**Output format:** The minimum window string, or empty string.\n\n"
                "**Example:**\nInput:\n```\nADOBECODEBANC\nABC\n```\nOutput:\n```\nBANC\n```"
            ),
            "starter_code": "import sys\n\ndef min_window(s, t):\n    # Write your solution here\n    pass\n\nif __name__ == '__main__':\n    lines = sys.stdin.read().strip().split('\\n')\n    s, t = lines[0], lines[1]\n    print(min_window(s, t))",
            "language": "python",
            "test_cases": [
                {"input": "ADOBECODEBANC\nABC", "expected_output": "BANC"},
                {"input": "a\na", "expected_output": "a"},
                {"input": "a\nb", "expected_output": ""},
            ],
        },
        "Expert": {
            "title": "LRU Cache",
            "description": (
                "Implement an LRU Cache with get and put operations.\n\n"
                "**Input format:** First line is capacity. Each following line is 'get key' or 'put key value'.\n"
                "**Output format:** Print result of each get (-1 if not found).\n\n"
                "**Example:**\nInput:\n```\n2\nput 1 1\nput 2 2\nget 1\nput 3 3\nget 2\n```\nOutput:\n```\n1\n-1\n```"
            ),
            "starter_code": "import sys\nfrom collections import OrderedDict\n\nclass LRUCache:\n    def __init__(self, capacity):\n        pass\n    def get(self, key):\n        pass\n    def put(self, key, value):\n        pass\n\nif __name__ == '__main__':\n    lines = sys.stdin.read().strip().split('\\n')\n    cache = LRUCache(int(lines[0]))\n    for line in lines[1:]:\n        parts = line.split()\n        if parts[0] == 'get':\n            print(cache.get(int(parts[1])))\n        elif parts[0] == 'put':\n            cache.put(int(parts[1]), int(parts[2]))",
            "language": "python",
            "test_cases": [
                {"input": "2\nput 1 1\nput 2 2\nget 1\nput 3 3\nget 2", "expected_output": "1\n-1"},
                {"input": "1\nput 1 1\nget 1\nput 2 2\nget 1", "expected_output": "1\n-1"},
                {"input": "2\nput 1 1\nget 1\nget 2", "expected_output": "1\n-1"},
            ],
        },
    }
    return challenges.get(difficulty, challenges["Intermediate"])