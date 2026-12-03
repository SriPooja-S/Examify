"""
Tier 2 Optional Free Gemini API Client
Zero local RAM/GPU overhead (pure stdlib urllib REST call).
Activates ONLY when GEMINI_API_KEY is configured in .env; silently falls back
to Tier 1 Local Hybrid NLP on missing key, network failure, or rate limits.
"""
import json
import logging
import urllib.request
import urllib.error
from typing import Optional, Tuple, List
from django.conf import settings

logger = logging.getLogger(__name__)

GEMINI_ENDPOINT_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
)


class GeminiClient:
    TIMEOUT_SECONDS = 6

    @classmethod
    def is_configured(cls) -> bool:
        api_key = getattr(settings, 'GEMINI_API_KEY', '') or ''
        return bool(api_key.strip())

    @classmethod
    def _call_json(cls, prompt: str) -> Optional[dict]:
        if not cls.is_configured():
            return None

        api_key = settings.GEMINI_API_KEY.strip()
        model = getattr(settings, 'GEMINI_MODEL', 'gemini-2.5-flash') or 'gemini-2.5-flash'
        url = GEMINI_ENDPOINT_TEMPLATE.format(model=model, api_key=api_key)

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 256,
                "responseMimeType": "application/json",
            },
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST',
        )

        try:
            with urllib.request.urlopen(req, timeout=cls.TIMEOUT_SECONDS) as resp:
                body = json.loads(resp.read().decode('utf-8'))
            text = body['candidates'][0]['content']['parts'][0]['text']
            return json.loads(text)
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as exc:
            logger.debug("Gemini Tier 2 fallback triggered: %s", exc)
            return None
        except Exception as exc:
            logger.debug("Unexpected Gemini Tier 2 error: %s", exc)
            return None

    @classmethod
    def validate_faculty_answer(
        cls,
        question_text: str,
        answer_text: str,
        question_type: str,
        options: Optional[List[dict]] = None,
    ) -> Optional[dict]:
        """
        Ask Gemini to verify factual and logical consistency of a faculty-entered question & answer.
        Returns normalized validator dict or None on failure.
        """
        opts_str = ''
        if options:
            opts_str = "\nOptions:\n" + "\n".join(
                f"- {o.get('text', '')} {'(marked correct)' if o.get('is_correct') else ''}"
                for o in options if o.get('text')
            )

        prompt = (
            "You are an academic exam quality reviewer. Check whether the faculty's marked answer "
            "is factually and logically consistent with the question.\n"
            f"Question Type: {question_type.upper()}\n"
            f"Question: {question_text}\n"
            f"Marked Correct Answer: {answer_text}{opts_str}\n\n"
            "Respond ONLY with valid JSON with keys:\n"
            '{"is_suspicious": boolean, "confidence": float_0_to_1, '
            '"message": string_short_warning_or_empty, "suggestions": [string]}'
        )

        data = cls._call_json(prompt)
        if not isinstance(data, dict) or 'is_suspicious' not in data:
            return None

        return {
            'is_suspicious': bool(data.get('is_suspicious', False)),
            'confidence': float(data.get('confidence', 0.8)),
            'message': str(data.get('message', '')).strip(),
            'suggestions': [str(s) for s in (data.get('suggestions') or [])[:3]],
            'tier': 'gemini',
        }

    @classmethod
    def evaluate_subjective_answer(
        cls,
        question_text: str,
        correct_answer: str,
        student_answer: str,
    ) -> Optional[Tuple[float, str]]:
        """
        Ask Gemini to grade a subjective / multi-line student answer on conceptual accuracy & relevance.
        Returns (score_ratio in [0.0, 1.0], feedback) or None on failure.
        """
        prompt = (
            "You are a strict but fair university examiner grading a student's subjective/fill-in-the-blank answer.\n"
            f"Question: {question_text or '(Fill in the blank)'}\n"
            f"Reference Correct Answer: {correct_answer}\n"
            f"Student Answer: {student_answer}\n\n"
            "Grading rules:\n"
            "- Award 1.0 for conceptually equivalent answers, valid synonyms, or minor spelling mistakes.\n"
            "- Award 0.5 to 0.85 for partially correct explanations missing some key concepts.\n"
            "- Award 0.0 for unrelated, factually wrong, or overly broad/wrong-category answers.\n"
            "Respond ONLY with valid JSON:\n"
            '{"score_ratio": float_0_to_1, "feedback": "one concise sentence explaining the grade"}'
        )

        data = cls._call_json(prompt)
        if not isinstance(data, dict) or 'score_ratio' not in data:
            return None

        try:
            ratio = max(0.0, min(1.0, float(data['score_ratio'])))
            feedback = str(data.get('feedback', '')).strip() or 'Evaluated by AI.'
            return round(ratio, 3), f"{feedback} (AI Tier 2)"
        except (ValueError, TypeError):
            return None
