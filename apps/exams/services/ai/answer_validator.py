"""
Two-Tier AnswerValidator (Faculty Real-Time Question & Answer Validation)
─────────────────────────────────────────────────────────────────────────
Tier 1 (Default, Local CPU — <2 ms):
  - True/False: negation traps, absolute/contradiction cues
  - MCQ: full option-set checks (missing correct option, <2 options, duplicates,
    vague phrases), answer mirroring question, question-intent vs answer-type checks
  - FIB: blank indicator check, empty/too-short check, question-intent vs answer-type checks

Tier 2 (Optional Free Gemini API via GEMINI_API_KEY in .env):
  - Factual & logical correctness verification when Tier 1 finds no structural issue,
    with silent fallback to Tier 1 if unconfigured or offline.
"""
import re
from typing import List, Optional
from .text_utils import normalize, tokenize_content_words
from .gemini_client import GeminiClient


class AnswerValidator:
    CONTRADICTION_PATTERNS = [
        (r'\btrue\b', r'\bfalse\b'),
        (r'\byes\b', r'\bno\b'),
        (r'\balways\b', r'\bnever\b'),
        (r'\bincrease[sd]?\b', r'\bdecrease[sd]?\b'),
        (r'\bmutable\b', r'\bimmutable\b'),
    ]

    VAGUE_PHRASES = [
        'none of the above',
        'all of the above',
        'both a and b',
        'none of these',
    ]

    NEGATION_WORDS = [
        r'\bnot\b', r"n't\b", r'\bnever\b', r'\bno\b', r'\bcannot\b',
        r'\bincorrect\b', r'\bfalse\b', r'\bwrong\b', r'\bexcept\b', r'\bneither\b',
    ]

    NUMERIC_WORDS = {
        'zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight',
        'nine', 'ten', 'hundred', 'thousand', 'million', 'first', 'second', 'third',
    }

    @classmethod
    def validate(
        cls,
        question_text: str,
        answer_text: str,
        question_type: str,
        options: Optional[List[dict]] = None,
    ) -> dict:
        """
        Main validation entry point.
        Returns: {is_suspicious, confidence, message, suggestions, tier}
        """
        q_raw = (question_text or '').strip()
        a_raw = (answer_text or '').strip()
        q_lower = q_raw.lower()
        a_lower = a_raw.lower()

        if not q_lower:
            return cls._ok()

        # Tier 1: Fast local structural, logical & intent validation
        if question_type == 'tf':
            tier1 = cls._validate_true_false(q_lower, a_lower)
        elif question_type == 'mcq':
            tier1 = cls._validate_mcq(q_lower, a_lower, options=options)
        elif question_type == 'fib':
            tier1 = cls._validate_fib(q_lower, a_lower)
        else:
            tier1 = cls._ok()

        if tier1['is_suspicious']:
            return tier1

        # Tier 2: Optional Gemini factual/logical validation when configured
        if a_raw and GeminiClient.is_configured():
            gemini_res = GeminiClient.validate_faculty_answer(
                question_text=q_raw,
                answer_text=a_raw,
                question_type=question_type,
                options=options,
            )
            if gemini_res is not None:
                return gemini_res

        return tier1

    @classmethod
    def _validate_true_false(cls, question: str, answer: str) -> dict:
        has_negation = any(re.search(pat, question) for pat in cls.NEGATION_WORDS)

        if has_negation and answer == 'true':
            return cls._warn(
                confidence=0.75,
                message="The question contains negation words while 'True' is marked correct. Please verify there is no double-negative trap.",
                suggestions=[
                    "Re-read the negation carefully to confirm 'True' is the intended answer.",
                    "Consider rephrasing the statement positively for clarity.",
                ],
            )

        # Absolute qualifiers like "always" / "never" in T/F statements are frequently false
        if re.search(r'\balways\b|\bevery\b|\ball\b', question) and answer == 'true':
            return cls._warn(
                confidence=0.58,
                message="The statement uses an absolute qualifier ('always'/'every'/'all') marked as True. Ensure there are no counterexamples.",
                suggestions=["Verify that the statement holds in all cases without exceptions."],
            )

        return cls._ok()

    @classmethod
    def _validate_mcq(cls, question: str, answer: str, options: Optional[List[dict]] = None) -> dict:
        # 1. Full option-set validation if options provided
        if options is not None:
            non_empty = [o for o in options if (o.get('text') or '').strip()]
            if len(non_empty) < 2:
                return cls._warn(
                    confidence=0.90,
                    message="MCQ questions should have at least 2 distinct answer options.",
                    suggestions=["Add at least one more distractor option."],
                )

            norm_texts = [normalize(o['text']) for o in non_empty]
            if len(set(norm_texts)) < len(norm_texts):
                return cls._warn(
                    confidence=0.92,
                    message="Duplicate MCQ options detected. Two or more options have identical text.",
                    suggestions=["Make each option distinct so students aren't confused."],
                )

            correct_opts = [o for o in non_empty if o.get('is_correct')]
            if len(correct_opts) == 0:
                return cls._warn(
                    confidence=0.95,
                    message="No option is marked as the correct answer.",
                    suggestions=["Select the radio button next to the correct option."],
                )

            # Check vague phrases when options will be shuffled
            if any(phrase in normalize(o['text']) for o in non_empty for phrase in cls.VAGUE_PHRASES):
                return cls._warn(
                    confidence=0.68,
                    message="An option uses a position-dependent phrase (e.g., 'All of the above' / 'Both A and B'), which can break when options are shuffled.",
                    suggestions=[
                        "Replace position-dependent phrases with explicit option text, or disable option shuffling for this exam."
                    ],
                )

        if not answer:
            return cls._ok()

        # 2. Direct contradiction check between question premise and answer
        for pat_a, pat_b in cls.CONTRADICTION_PATTERNS:
            if re.search(pat_a, question) and re.search(pat_b, answer):
                return cls._warn(
                    confidence=0.65,
                    message="Potential logical contradiction detected between the question wording and the selected answer.",
                    suggestions=["Double-check that the selected option aligns with the question."],
                )

        # 3. Question-intent vs. answer-type check
        intent_warn = cls._check_question_intent(question, answer)
        if intent_warn:
            return intent_warn

        # 4. Answer mirroring question text
        q_words = set(tokenize_content_words(question))
        a_words = set(tokenize_content_words(answer))
        if q_words and a_words and len(a_words) <= 3:
            overlap = len(q_words & a_words) / len(a_words)
            if overlap >= 0.9 and len(q_words) > len(a_words):
                return cls._warn(
                    confidence=0.62,
                    message="The selected answer only repeats words from the question text. Verify it is the intended answer.",
                    suggestions=["Confirm this option actually answers the question rather than echoing it."],
                )

        return cls._ok()

    @classmethod
    def _validate_fib(cls, question: str, answer: str) -> dict:
        if not answer or not normalize(answer):
            return cls._warn(
                confidence=0.90,
                message="The fill-in-the-blank correct answer appears empty.",
                suggestions=["Enter a primary correct answer."],
            )

        # Check question-intent vs answer-type mismatch
        intent_warn = cls._check_question_intent(question, answer)
        if intent_warn:
            return intent_warn

        # Check blank indicator for classic short FIB questions
        is_explanation_prompt = bool(re.search(r'\b(explain|describe|why|define|compare|discuss)\b', question))
        if not is_explanation_prompt and '_' not in question and 'blank' not in question:
            return cls._warn(
                confidence=0.55,
                message="This fill-in-the-blank question has no blank placeholder (e.g. '____').",
                suggestions=["Add '____' where the student's answer belongs."],
            )

        return cls._ok()

    @classmethod
    def _check_question_intent(cls, question: str, answer: str) -> Optional[dict]:
        """Detect obvious mismatches between question intent (When/How many/Define) and answer."""
        # "How many..." expects a number
        if re.search(r'\bhow many\b|\bnumber of\b|\bcount of\b', question):
            has_num = bool(re.search(r'\d', answer)) or any(w in cls.NUMERIC_WORDS for w in normalize(answer).split())
            if not has_num:
                return cls._warn(
                    confidence=0.74,
                    message="The question asks for a quantity ('How many' / 'number of'), but the answer does not contain a number.",
                    suggestions=["Verify whether a numeric value is expected for this question."],
                )

        # "In which year..." / "When was..." expects a year/date/time
        if re.search(r'\bin which year\b|\bwhat year\b', question):
            if not re.search(r'\b(1\d{3}|20\d{2})\b', answer):
                return cls._warn(
                    confidence=0.76,
                    message="The question asks for a year, but the marked answer does not contain a 4-digit year.",
                    suggestions=["Check that the answer is a valid year (e.g., 1991)."],
                )

        # "Define..." / "Explain..." with a single-word answer
        if re.search(r'\bdefine\b|\bexplain\b', question) and len(answer.split()) < 2:
            return cls._warn(
                confidence=0.62,
                message="Definition/explanation questions usually require more than a single word.",
                suggestions=["Expand the reference answer or add key concepts for semantic grading."],
            )

        return None

    @staticmethod
    def _warn(confidence: float, message: str, suggestions: List[str]) -> dict:
        return {
            'is_suspicious': True,
            'confidence': round(confidence, 2),
            'message': message,
            'suggestions': suggestions,
            'tier': 'local',
        }

    @staticmethod
    def _ok() -> dict:
        return {
            'is_suspicious': False,
            'confidence': 1.0,
            'message': '',
            'suggestions': [],
            'tier': 'local',
        }
