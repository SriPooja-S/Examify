"""
Examify - Centralized Grading & Result Recomputation Service
Single source of truth for scoring MCQ, T/F, and AI-evaluated FIB answers,
computing ExamResult, and recomputing after manual faculty grade overrides.
"""
from django.db import transaction
from django.utils import timezone
from apps.exams.models import QuestionOption, StudentAnswer
from apps.exams.services.ai import FIBEvaluator
from apps.results.models import ExamResult


def evaluate_attempt(attempt, answers_dict: dict, auto_submit: bool = False, tab_switches: int = 0) -> ExamResult:
    """
    Grade all questions in an ExamAttempt atomically and create/update its ExamResult.
    """
    exam = attempt.exam
    exam.recalculate_total_marks(save=True)

    with transaction.atomic():
        questions = exam.questions.select_related('fib_answer').prefetch_related('options').all()

        for question in questions:
            qid = str(question.id)
            defaults = {
                'selected_option': None,
                'text_answer': '',
                'is_correct': False,
                'score_awarded': 0.0,
                'ai_similarity_score': None,
                'ai_feedback': '',
                'is_ai_evaluated': False,
            }

            if question.question_type in ('mcq', 'tf'):
                opt_id = answers_dict.get(qid)
                if opt_id:
                    try:
                        option = QuestionOption.objects.get(id=int(opt_id), question=question)
                        defaults['selected_option'] = option
                        defaults['is_correct'] = option.is_correct
                        defaults['score_awarded'] = float(question.marks) if option.is_correct else 0.0
                    except (QuestionOption.DoesNotExist, ValueError, TypeError):
                        pass

            elif question.question_type == 'fib':
                text_ans = str(answers_dict.get(qid, '') or '').strip()
                defaults['text_answer'] = text_ans
                defaults['is_ai_evaluated'] = True
                if hasattr(question, 'fib_answer') and text_ans:
                    ratio, feedback = FIBEvaluator.evaluate(
                        student_answer=text_ans,
                        fib_answer_obj=question.fib_answer,
                        question_text=question.question_text,
                    )
                    defaults['ai_similarity_score'] = ratio
                    defaults['ai_feedback'] = feedback
                    defaults['score_awarded'] = round(question.marks * ratio, 2)
                    defaults['is_correct'] = ratio >= 0.75
                else:
                    defaults['ai_similarity_score'] = 0.0
                    defaults['ai_feedback'] = 'No answer provided.'

            StudentAnswer.objects.update_or_create(
                attempt=attempt,
                question=question,
                defaults=defaults,
            )

        # Combine live logged ProctoringEvents with client-reported tab_switches (take max)
        logged_tab_switches = attempt.proctoring_events.filter(event_type='tab_switch').count()
        final_tab_switches = max(int(tab_switches or 0), logged_tab_switches, attempt.tab_switch_count)

        attempt.status = 'auto_submitted' if auto_submit else 'submitted'
        attempt.submit_time = timezone.now()
        attempt.tab_switch_count = final_tab_switches
        attempt.is_proctoring_flagged = attempt.is_proctoring_flagged or (final_tab_switches >= 3)
        attempt.save(update_fields=['status', 'submit_time', 'tab_switch_count', 'is_proctoring_flagged'])

        return recompute_exam_result(attempt)


def recompute_exam_result(attempt) -> ExamResult:
    """
    Recompute ExamResult from StudentAnswer rows.
    Ensures pass/fail compares obtained_marks against exam.pass_marks (not percentage).
    """
    exam = attempt.exam
    total_marks = exam.recalculate_total_marks(save=True)

    mcq_score = 0.0
    tf_score = 0.0
    fib_score = 0.0

    for ans in attempt.answers.select_related('question').all():
        qtype = ans.question.question_type
        if qtype == 'mcq':
            mcq_score += ans.score_awarded
        elif qtype == 'tf':
            tf_score += ans.score_awarded
        elif qtype == 'fib':
            fib_score += ans.score_awarded

    obtained_marks = round(mcq_score + tf_score + fib_score, 2)
    percentage = round((obtained_marks / total_marks) * 100.0, 2) if total_marks > 0 else 0.0
    grade = ExamResult.compute_grade(percentage)

    # Pass check compares obtained_marks directly against pass_marks (capped at total_marks)
    effective_pass_marks = min(exam.pass_marks, total_marks) if total_marks > 0 else 0
    is_passed = obtained_marks >= effective_pass_marks

    result, _ = ExamResult.objects.update_or_create(
        attempt=attempt,
        defaults={
            'total_marks': total_marks,
            'obtained_marks': obtained_marks,
            'percentage': percentage,
            'grade': grade,
            'is_passed': is_passed,
            'mcq_score': round(mcq_score, 2),
            'fib_score': round(fib_score, 2),
            'tf_score': round(tf_score, 2),
            'time_taken_mins': attempt.duration_taken,
        },
    )
    return result
