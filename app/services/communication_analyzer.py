import re
from typing import Dict, Any

class CommunicationAnalyzer:
    """Analyzes candidate verbal answers for communication quality, confidence, and verbal hygiene."""

    def __init__(self) -> None:
        # Standard filler words pattern
        self.filler_words = ["um", "umm", "uh", "uhh", "like", "actually", "basically", "you know", "sort of"]
        self.pattern = re.compile(r'\b(' + '|'.join(self.filler_words) + r')\b', re.IGNORECASE)

    def analyze_text(self, transcript: str) -> Dict[str, Any]:
        """
        Analyze transcript for filler words and communication quality indicators.
        Returns: {
            "filler_words_breakdown": {"um": 3, "like": 1},
            "filler_words_count": 4,
            "clarity_rating": int,
            "confidence_rating": int,
            "speech_rate_words_per_minute": int
        }
        """
        if not transcript.strip():
            return {
                "filler_words_breakdown": {},
                "filler_words_count": 0,
                "clarity_rating": 5,
                "confidence_rating": 5,
                "speech_rate_words_per_minute": 0
            }

        # 1. Count filler words
        matches = self.pattern.findall(transcript)
        breakdown = {}
        for match in matches:
            m_lower = match.lower()
            breakdown[m_lower] = breakdown.get(m_lower, 0) + 1

        total_filler_count = len(matches)
        word_count = len(transcript.split())

        # 2. Simple logic for confidence and clarity based on filler word density
        filler_density = total_filler_count / max(1, word_count)
        
        # High density of fillers -> lower confidence
        if filler_density > 0.15:
            confidence = 2
            clarity = 3
        elif filler_density > 0.08:
            confidence = 3
            clarity = 4
        else:
            confidence = 5
            clarity = 5

        # Adjust score if sentence is extremely short
        if word_count < 5:
            clarity = min(clarity, 3)

        return {
            "filler_words_breakdown": breakdown,
            "filler_words_count": total_filler_count,
            "clarity_rating": clarity,
            "confidence_rating": confidence,
            "speech_rate_words_per_minute": 130 # Target average verbal speed placeholder
        }

communication_analyzer = CommunicationAnalyzer()
