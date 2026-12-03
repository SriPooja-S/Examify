"""
Examify - AI Services (Backward-compatible facade)
Re-exports the two-tier AnswerValidator and FIBEvaluator from apps.exams.services.ai.
"""
from apps.exams.services.ai import AnswerValidator, FIBEvaluator, GeminiClient

__all__ = ['AnswerValidator', 'FIBEvaluator', 'GeminiClient']
