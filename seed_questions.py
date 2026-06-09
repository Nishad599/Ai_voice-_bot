import asyncio
from app.database.engine import AsyncSessionLocal
from app.auth.models import User
from app.resumes.models import Resume
from app.interviews.models import Interview, InterviewQuestion
from app.coding.models import CodingQuestion, CodingSubmission
from sqlalchemy import select

async def main():
    async with AsyncSessionLocal() as db:
        # Check if already seeded
        result = await db.execute(select(CodingQuestion))
        if len(result.scalars().all()) > 0:
            print("Coding questions already seeded.")
            return

        questions = [
            CodingQuestion(
                title="Two Sum",
                description=(
                    "Write a function `two_sum(nums, target)` that returns the indices of "
                    "the two numbers such that they add up to the target. You may assume "
                    "that each input would have exactly one solution, and you may not use "
                    "the same element twice. Return the indices as a list/array."
                ),
                difficulty="Beginner",
                starter_code={
                    "python": "def two_sum(nums, target):\n    # Write your solution here\n    pass\n",
                    "javascript": "function twoSum(nums, target) {\n    // Write your solution here\n    return [];\n}\nmodule.exports = { twoSum };\n"
                },
                test_cases=[
                    {"input": "[2, 7, 11, 15], 9", "output": "[0, 1]"},
                    {"input": "[3, 2, 4], 6", "output": "[1, 2]"},
                    {"input": "[3, 3], 6", "output": "[0, 1]"}
                ]
            ),
            CodingQuestion(
                title="Longest Substring Without Repeating Characters",
                description=(
                    "Write a function `length_of_longest_substring(s)` that finds the length "
                    "of the longest substring without repeating characters."
                ),
                difficulty="Intermediate",
                starter_code={
                    "python": "def length_of_longest_substring(s):\n    # Write your solution here\n    pass\n",
                    "javascript": "function lengthOfLongestSubstring(s) {\n    // Write your solution here\n    return 0;\n}\nmodule.exports = { lengthOfLongestSubstring };\n"
                },
                test_cases=[
                    {"input": "'abcabcbb'", "output": "3"},
                    {"input": "'bbbbb'", "output": "1"},
                    {"input": "'pwwkew'", "output": "3"}
                ]
            ),
            CodingQuestion(
                title="Reverse String",
                description=(
                    "Write a function `reverse_string(s)` that takes a string and returns "
                    "its characters in reverse order."
                ),
                difficulty="Beginner",
                starter_code={
                    "python": "def reverse_string(s):\n    # Write your solution here\n    pass\n",
                    "javascript": "function reverseString(s) {\n    // Write your solution here\n    return '';\n}\nmodule.exports = { reverseString };\n"
                },
                test_cases=[
                    {"input": "'hello'", "output": "'olleh'"},
                    {"input": "'Hannah'", "output": "'hannaH'"}
                ]
            )
        ]

        for q in questions:
            db.add(q)
        await db.commit()
        print("Coding questions seeded successfully!")

if __name__ == "__main__":
    asyncio.run(main())
