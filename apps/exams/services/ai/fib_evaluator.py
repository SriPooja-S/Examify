"""
Two-Tier FIBEvaluator (Student Smart Fill-in-the-Blank & Subjective Evaluation)
────────────────────────────────────────────────────────────────────────────────
Tier 1 (Default, Local CPU):
  - Case & punctuation insensitive normalization
  - Exact match → 1.0
  - Synonym & automatic acronym match ("ML" ↔ "Machine Learning") → 1.0
  - Typo tolerance via rapidfuzz ("machine learing" ↔ "Machine Learning") → 1.0
  - Multi-line conceptual & explanation quality scoring (stemmed concept recall +
    fuzzy token matching + TF-IDF cosine similarity + relevance guard)
  - Strict min_score_ratio cutoff so unrelated answers ("Deep Neural Networks") → 0.0

Tier 2 (Optional Free Gemini API via GEMINI_API_KEY in .env):
  - Used selectively for multi-line explanations when Tier 1 score is borderline,
    with silent fallback to Tier 1 if unconfigured or offline.
"""
from typing import Tuple
from .text_utils import (
    normalize,
    tokenize_content_words,
    stem_tokens,
    fuzzy_ratio,
    token_sort_ratio,
    is_synonym_or_acronym,
    tfidf_cosine_similarity,
)
from .gemini_client import GeminiClient


class FIBEvaluator:
    TYPO_FULL_MARK_THRESHOLD = 0.88
    WORD_FUZZY_MATCH_THRESHOLD = 0.84

    @classmethod
    def evaluate(cls, student_answer: str, fib_answer_obj, question_text: str = '') -> Tuple[float, str]:
        """
        Evaluate a student's FIB / subjective answer against FIBAnswer config.
        Returns (score_ratio: float in [0.0, 1.0], feedback: str).
        """
        if not student_answer or not student_answer.strip():
            return 0.0, "No answer provided."

        accepted = fib_answer_obj.get_accepted_list()
        mode = getattr(fib_answer_obj, 'evaluation_mode', 'semantic') or 'semantic'
        partial_credit = getattr(fib_answer_obj, 'partial_credit', True)
        min_ratio = float(getattr(fib_answer_obj, 'min_score_ratio', 0.5) or 0.5)

        student_clean = normalize(student_answer)
        if not student_clean:
            return 0.0, "No valid answer provided."

        best_score = 0.0
        best_match = accepted[0] if accepted else ''
        best_reason = ''

        for correct in accepted:
            correct_clean = normalize(correct)
            if not correct_clean:
                continue

            if mode == 'exact':
                score, reason = (1.0, 'exact') if student_clean == correct_clean else (0.0, 'mismatch')
            elif mode == 'fuzzy':
                score, reason = cls._evaluate_fuzzy(student_clean, correct_clean)
            else:
                score, reason = cls._evaluate_semantic(
                    student_raw=student_answer,
                    student_clean=student_clean,
                    correct_raw=correct,
                    correct_clean=correct_clean,
                    question_text=question_text,
                )

            if score > best_score:
                best_score = score
                best_match = correct
                best_reason = reason

        # Enforce min_score_ratio cutoff (unrelated answers strictly receive 0.0)
        if best_score < min_ratio:
            best_score = 0.0
            best_reason = 'below_threshold'

        # Enforce partial_credit toggle
        if not partial_credit and best_score < 1.0:
            best_score = 0.0
            best_reason = 'no_partial_credit'

        best_score = round(best_score, 3)
        feedback = cls._generate_feedback(best_score, student_answer.strip(), best_match, best_reason)
        return best_score, feedback

    @classmethod
    def _evaluate_fuzzy(cls, student_clean: str, correct_clean: str) -> Tuple[float, str]:
        if student_clean == correct_clean:
            return 1.0, 'exact'
        sim = max(fuzzy_ratio(student_clean, correct_clean), token_sort_ratio(student_clean, correct_clean))
        if sim >= cls.TYPO_FULL_MARK_THRESHOLD:
            return 1.0, 'typo_full'
        return sim, 'fuzzy_partial'

    @classmethod
    def _evaluate_semantic(
        cls,
        student_raw: str,
        student_clean: str,
        correct_raw: str,
        correct_clean: str,
        question_text: str = '',
    ) -> Tuple[float, str]:
        # 1. Exact normalized match
        if student_clean == correct_clean:
            return 1.0, 'exact'

        # 2. Synonym or automatic acronym match ("ML" <-> "Machine Learning")
        if is_synonym_or_acronym(student_clean, correct_clean):
            return 1.0, 'synonym'

        correct_content = tokenize_content_words(correct_clean)
        student_content = tokenize_content_words(student_clean)

        # Short-answer path (1..4 content words in reference, e.g., "Machine Learning", "Primary Key")
        if len(correct_content) <= 4:
            return cls._score_short_answer(student_clean, correct_clean, student_content, correct_content)

        # Multi-line / Conceptual explanation path (> 4 content words in reference)
        local_score, reason = cls._score_multiline_explanation(
            student_raw, correct_raw, student_content, correct_content
        )

        # Tier 2 Gemini API escalation ONLY for borderline multi-line answers when configured
        if 0.25 <= local_score <= 0.85 and GeminiClient.is_configured():
            gemini_res = GeminiClient.evaluate_subjective_answer(
                question_text=question_text,
                correct_answer=correct_raw,
                student_answer=student_raw,
            )
            if gemini_res is not None:
                return gemini_res[0], f"gemini:{gemini_res[1]}"

        return local_score, reason

    @classmethod
    def _score_short_answer(
        cls,
        student_clean: str,
        correct_clean: str,
        student_content: list,
        correct_content: list,
    ) -> Tuple[float, str]:
        # High-similarity typo tolerance -> FULL MARK ("machine learing" -> 1.0)
        char_sim = fuzzy_ratio(student_clean, correct_clean)
        sort_sim = token_sort_ratio(student_clean, correct_clean)
        if char_sim >= cls.TYPO_FULL_MARK_THRESHOLD or sort_sim >= 0.90:
            return 1.0, 'typo_full'

        if not correct_content or not student_content:
            return 0.0, 'mismatch'

        # Per-word fuzzy/stem concept recall (handles typos in multi-word phrases)
        c_stems = stem_tokens(correct_content)
        s_stems = stem_tokens(student_content)

        matched = 0
        for cw, cs in zip(correct_content, c_stems):
            if any(
                cs == ss or fuzzy_ratio(cw, sw) >= cls.WORD_FUZZY_MATCH_THRESHOLD
                for sw, ss in zip(student_content, s_stems)
            ):
                matched += 1

        recall = matched / len(correct_content)
        precision = matched / len(student_content)

        if recall == 1.0:
            # All reference words matched; if student didn't pad with lots of unrelated words -> full mark
            if precision >= 0.65:
                return 1.0, 'typo_full'
            return 0.85, 'concept_superset'

        if recall >= 0.5:
            # Blend recall & precision so partial matches get fair partial credit
            f1 = (2 * recall * precision) / max(recall + precision, 1e-6)
            return round(0.5 * recall + 0.5 * f1, 3), 'concept_partial'

        # Low concept overlap: return 0.0 unless very close string similarity
        if char_sim >= 0.72:
            return round(char_sim * 0.85, 3), 'fuzzy_partial'
        return 0.0, 'mismatch'

    @classmethod
    def _score_multiline_explanation(
        cls,
        student_raw: str,
        correct_raw: str,
        student_content: list,
        correct_content: list,
    ) -> Tuple[float, str]:
        if not correct_content or not student_content:
            return 0.0, 'mismatch'

        c_stems = list(dict.fromkeys(stem_tokens(correct_content)))  # unique key concepts
        s_stems = stem_tokens(student_content)
        s_set = set(s_stems)

        matched_concepts = 0
        for cs in c_stems:
            if cs in s_set or any(fuzzy_ratio(cs, ss) >= cls.WORD_FUZZY_MATCH_THRESHOLD for ss in s_set):
                matched_concepts += 1

        concept_recall = matched_concepts / len(c_stems)
        cosine = tfidf_cosine_similarity(student_raw, correct_raw)

        # Depth/completeness bonus for well-formed explanations covering concepts clearly
        length_ratio = min(1.0, len(student_content) / max(len(correct_content) * 0.6, 1.0))

        combined = (0.60 * concept_recall) + (0.30 * cosine) + (0.10 * length_ratio)

        if concept_recall >= 0.80 and combined >= 0.78:
            return 1.0, 'explanation_strong'
        if concept_recall >= 0.68 and cosine >= 0.60:
            return round(min(0.95, max(combined, 0.80)), 3), 'explanation_strong'
        if combined >= 0.45:
            return round(min(0.90, combined), 3), 'explanation_partial'
        return round(combined, 3), 'mismatch'

    @staticmethod
    def _generate_feedback(score: float, student_answer: str, best_match: str, reason: str) -> str:
        if reason.startswith('gemini:'):
            return reason[len('gemini:'):]
        if score >= 1.0:
            if reason == 'synonym':
                return f"Correct! Accepted synonym/abbreviation for '{best_match}'."
            if reason == 'typo_full':
                return f"Correct! Minor spelling variation accepted (expected '{best_match}')."
            if reason == 'explanation_strong':
                return "Correct! Your explanation accurately covers the key concepts."
            return "Correct! ✓"
        if score >= 0.75:
            return f"Mostly correct ({int(score * 100)}%). Your answer closely captures '{best_match}'."
        if score >= 0.50:
            return f"Partially correct ({int(score * 100)}%). Captures some key concepts; expected '{best_match}'."
        return f"Incorrect. Expected answer: '{best_match}'."
