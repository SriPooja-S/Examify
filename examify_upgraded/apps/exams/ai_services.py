"""
Examify - AI Services
─────────────────────
1. AnswerValidator    : Validates faculty-entered answers during exam creation (real-time alert system)
2. FIBEvaluator       : Smartly evaluates student fill-in-the-blank answers
   - Fuzzy matching (Levenshtein)
   - Case/punctuation insensitive comparison
   - Synonym detection (basic WordNet-style)
   - Semantic similarity (optional sentence-transformers)
"""
import re
import difflib
from typing import Tuple


# ─── ANSWER VALIDATION (Faculty) ──────────────────────────────────────────────

class AnswerValidator:
    """
    Real-time AI validation of faculty-entered answers.
    Returns (is_valid: bool, confidence: float, message: str)
    """

    # Patterns that suggest the answer might be wrong
    CONTRADICTION_PATTERNS = [
        # T/F contradictions
        (r'\btrue\b', r'\bfalse\b'),
        (r'\byes\b', r'\bno\b'),
        (r'\balways\b', r'\bnever\b'),
    ]

    # Common MCQ pitfalls
    VAGUE_PHRASES = [
        'none of the above', 'all of the above',
        'both a and b', 'none of these'
    ]

    @classmethod
    def validate(cls, question_text: str, answer_text: str, question_type: str) -> dict:
        """
        Main validation entry point.
        Returns: {is_suspicious, confidence, message, suggestions}
        """
        question_text = question_text.strip().lower()
        answer_text = answer_text.strip().lower()

        if question_type == 'tf':
            return cls._validate_true_false(question_text, answer_text)
        elif question_type == 'mcq':
            return cls._validate_mcq(question_text, answer_text)
        elif question_type == 'fib':
            return cls._validate_fib(question_text, answer_text)
        return cls._ok()

    @classmethod
    def _validate_true_false(cls, question: str, answer: str) -> dict:
        """Check if T/F answer is logically consistent with question phrasing."""
        negation_words = ['not', "n't", 'never', 'no', 'cannot', 'incorrect', 'false', 'wrong']
        has_negation = any(word in question for word in negation_words)

        # Heuristic: negative question + True answer is often a trap
        if has_negation and answer == 'true':
            return {
                'is_suspicious': True,
                'confidence': 0.72,
                'message': "The question contains negation words. Please verify that 'True' is the intended correct answer.",
                'suggestions': ["Double-check the question phrasing for double negatives."]
            }
        return cls._ok()

    @classmethod
    def _validate_mcq(cls, question: str, answer: str) -> dict:
        """Check MCQ answer for obvious semantic mismatches."""
        # Answer too similar to question (might be a distractor, not the answer)
        question_words = set(question.split())
        answer_words = set(answer.split())
        overlap = len(question_words & answer_words) / max(len(question_words), 1)

        if overlap > 0.8 and len(answer.split()) < 4:
            return {
                'is_suspicious': True,
                'confidence': 0.65,
                'message': "The answer closely mirrors the question text. Verify this is the correct answer and not a distractor.",
                'suggestions': ["Consider whether this answer is definitionally accurate."]
            }

        # Check for definition-type questions where answer should contain key terms
        define_pattern = r'\bdefine\b|\bwhat is\b|\bwhich of the following\b'
        if re.search(define_pattern, question) and len(answer.split()) < 2:
            return {
                'is_suspicious': True,
                'confidence': 0.60,
                'message': "Definition/explanation questions typically require more complete answers.",
                'suggestions': ["Expand the answer or verify it is the complete option text."]
            }

        return cls._ok()

    @classmethod
    def _validate_fib(cls, question: str, answer: str) -> dict:
        """Validate FIB answer against question context."""
        # Check blank placeholder exists
        if '_' not in question and 'blank' not in question and '___' not in question:
            return {
                'is_suspicious': True,
                'confidence': 0.55,
                'message': "The question may not have a clear blank indicator (__, ___). Consider adding one.",
                'suggestions': ["Add '____' to indicate where the answer goes."]
            }

        # Check answer isn't suspiciously long (FIB should be concise)
        if len(answer.split()) > 20:
            return {
                'is_suspicious': True,
                'confidence': 0.60,
                'message': "Fill-in-the-blank answers are typically concise. This answer appears unusually long.",
                'suggestions': [
                    "If this is a multi-line conceptual answer, consider using an Essay/Subjective type instead.",
                    "Or list accepted short keywords as pipe-separated variants."
                ]
            }

        return cls._ok()

    @staticmethod
    def _ok():
        return {'is_suspicious': False, 'confidence': 1.0, 'message': '', 'suggestions': []}


# ─── FIB SMART EVALUATION (Student Answers) ───────────────────────────────────

class FIBEvaluator:
    """
    Evaluates student's FIB text answer against accepted answers.
    Returns a score ratio (0.0 - 1.0) and feedback.
    """

    # Basic synonym map for common CS/tech terms
    SYNONYM_MAP = {
        'machine learning': ['ml', 'statistical learning'],
        'artificial intelligence': ['ai', 'artificial intelligence'],
        'database': ['db', 'data store', 'data storage'],
        'operating system': ['os'],
        'object oriented programming': ['oop', 'oops', 'object-oriented'],
        'hypertext markup language': ['html'],
        'cascading style sheets': ['css'],
        'primary key': ['pk'],
        'foreign key': ['fk'],
        'structured query language': ['sql'],
        'application programming interface': ['api'],
        'central processing unit': ['cpu', 'processor'],
        'random access memory': ['ram', 'memory'],
        'local area network': ['lan'],
        'wide area network': ['wan'],
        'world wide web': ['www', 'web'],
    }

    @classmethod
    def evaluate(cls, student_answer: str, fib_answer_obj) -> Tuple[float, str]:
        """
        Main evaluation method.
        Returns (score_ratio: float, feedback: str)
        score_ratio: 0.0 = wrong, 1.0 = perfect, 0.5 = partial
        """
        if not student_answer or not student_answer.strip():
            return 0.0, "No answer provided."

        accepted = fib_answer_obj.get_accepted_list()
        mode = fib_answer_obj.evaluation_mode
        student_clean = cls._normalize(student_answer)

        best_score = 0.0
        best_match = ''

        for correct in accepted:
            correct_clean = cls._normalize(correct)

            if mode == 'exact':
                score = 1.0 if student_clean == correct_clean else 0.0
            elif mode == 'fuzzy':
                score = cls._fuzzy_score(student_clean, correct_clean)
            else:  # semantic (default)
                score = cls._semantic_score(student_clean, correct_clean)

            if score > best_score:
                best_score = score
                best_match = correct

        feedback = cls._generate_feedback(best_score, student_answer, best_match, mode)

        # Apply partial credit threshold
        if not fib_answer_obj.partial_credit and best_score < 1.0:
            best_score = 0.0

        return round(best_score, 3), feedback

    @staticmethod
    def _normalize(text: str) -> str:
        """Case-fold, strip punctuation, collapse whitespace."""
        text = text.lower().strip()
        text = re.sub(r'[^\w\s]', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text

    @classmethod
    def _fuzzy_score(cls, a: str, b: str) -> float:
        """SequenceMatcher-based Levenshtein-like ratio."""
        return difflib.SequenceMatcher(None, a, b).ratio()

    @classmethod
    def _semantic_score(cls, student: str, correct: str) -> float:
        """
        Multi-level semantic evaluation:
        1. Exact match → 1.0
        2. Synonym match → 0.95
        3. Contains all key words → 0.80
        4. Fuzzy ratio → scaled
        5. Partial word overlap → 0.40-0.60
        """
        if student == correct:
            return 1.0

        # Check synonym mapping
        if cls._check_synonym(student, correct):
            return 0.95

        # Key word containment
        correct_words = set(correct.split())
        student_words = set(student.split())
        if len(correct_words) > 0:
            word_overlap = len(correct_words & student_words) / len(correct_words)
        else:
            word_overlap = 0

        if word_overlap == 1.0:
            return 0.90  # All correct words present (possibly more words)
        if word_overlap >= 0.75:
            return 0.75

        # Fuzzy fallback
        fuzzy = cls._fuzzy_score(student, correct)
        if fuzzy >= 0.85:
            return fuzzy * 0.9  # Cap slightly below exact

        # Partial word overlap
        if word_overlap >= 0.5:
            return 0.50 + (word_overlap - 0.5) * 0.4

        return max(fuzzy * 0.6, word_overlap * 0.5)

    @classmethod
    def _check_synonym(cls, student: str, correct: str) -> bool:
        """Check if student's answer is a known synonym of the correct answer."""
        for canonical, synonyms in cls.SYNONYM_MAP.items():
            all_forms = [canonical] + synonyms
            if correct in all_forms and student in all_forms:
                return True
        return False

    @staticmethod
    def _generate_feedback(score: float, student_answer: str, best_match: str, mode: str) -> str:
        if score >= 0.95:
            return "Correct! ✓"
        elif score >= 0.75:
            return f"Partially correct. Your answer '{student_answer}' closely matches the expected answer."
        elif score >= 0.50:
            return f"Your answer partially captures the concept, but '{best_match}' would be more precise."
        elif score > 0:
            return f"Incorrect. The expected answer was '{best_match}'."
        else:
            return f"Incorrect. The expected answer was '{best_match}'."
