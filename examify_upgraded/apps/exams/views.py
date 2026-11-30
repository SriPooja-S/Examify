"""
Examify - Faculty & Student Views
"""
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction
from datetime import datetime

from apps.exams.models import (
    Exam, Question, QuestionOption, FIBAnswer,
    ExamAttempt, StudentAnswer
)
from apps.exams.ai_services import AnswerValidator, FIBEvaluator
from apps.courses.models import BatchSubject, FacultySubjectAllocation
from apps.results.models import ExamResult


# ── Decorators ────────────────────────────────────────────────────────────────

def faculty_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if request.user.role not in ('faculty', 'admin'):
            messages.error(request, 'Faculty access required.')
            return redirect('student:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


def student_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if request.user.role not in ('student',):
            return redirect('faculty:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


# ── Faculty Views ─────────────────────────────────────────────────────────────

@login_required
@faculty_required
def faculty_dashboard(request):
    allocations = FacultySubjectAllocation.objects.filter(
        faculty=request.user
    ).select_related('batch_subject__semester__batch__course')

    recent_exams = Exam.objects.filter(
        created_by=request.user
    ).select_related('batch_subject').order_by('-created_at')[:10]

    hour = timezone.localtime(timezone.now()).hour
    if hour < 12:
        greeting = 'morning'
    elif hour < 17:
        greeting = 'afternoon'
    else:
        greeting = 'evening'

    context = {
        'allocations':    allocations,
        'recent_exams':   recent_exams,
        'total_exams':    Exam.objects.filter(created_by=request.user).count(),
        'active_exams':   Exam.objects.filter(created_by=request.user, status='active').count(),
        'total_students': _count_students_for_faculty(request.user),
        'greeting':       greeting,
    }
    return render(request, 'faculty/dashboard.html', context)


@login_required
@faculty_required
def create_exam(request):
    allocated_subjects = BatchSubject.objects.filter(
        faculty_allocations__faculty=request.user
    ).select_related('semester__batch__course', 'subject_template')

    if request.method == 'POST':
        subject_id = request.POST.get('batch_subject')
        if not subject_id:
            messages.error(request, 'Please select a subject.')
            return render(request, 'faculty/create_exam.html', {'subjects': allocated_subjects})

        subject = get_object_or_404(BatchSubject, id=subject_id)
        exam = Exam.objects.create(
            title            = request.POST.get('title', 'Untitled Exam'),
            batch_subject    = subject,
            created_by       = request.user,
            instructions     = request.POST.get('instructions', ''),
            duration_minutes = int(request.POST.get('duration', 60)),
            total_marks      = int(request.POST.get('total_marks', 100)),
            pass_marks       = int(request.POST.get('pass_marks', 40)),
            shuffle_questions = request.POST.get('shuffle_questions') == 'on',
            shuffle_options   = request.POST.get('shuffle_options') == 'on',
        )
        messages.success(request, f'Exam "{exam.title}" created! Now add questions.')
        return redirect('faculty:add_question', exam_id=exam.id)

    return render(request, 'faculty/create_exam.html', {'subjects': allocated_subjects})


@login_required
@faculty_required
def add_question(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    questions = exam.questions.prefetch_related('options').all()
    return render(request, 'faculty/add_question.html', {
        'exam':                  exam,
        'questions':             questions,
        'ai_validation_enabled': request.user.ai_validation_enabled,
    })


@require_POST
@login_required
@faculty_required
def save_question(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)

    q_type       = request.POST.get('question_type', 'mcq')
    question_text = request.POST.get('question_text', '').strip()
    ai_override  = request.POST.get('ai_override') == 'true'

    if not question_text:
        return JsonResponse({'success': False, 'error': 'Question text is required.'})

    with transaction.atomic():
        question = Question.objects.create(
            exam              = exam,
            question_text     = question_text,
            question_type     = q_type,
            marks             = int(request.POST.get('marks', 2)),
            difficulty        = request.POST.get('difficulty', 'medium'),
            explanation       = request.POST.get('explanation', ''),
            faculty_overrode_ai = ai_override,
            order             = exam.questions.count() + 1,
        )

        if q_type in ('mcq', 'tf'):
            try:
                options_data = json.loads(request.POST.get('options_json', '[]'))
            except (json.JSONDecodeError, TypeError):
                options_data = []
            for i, opt in enumerate(options_data):
                if opt.get('text', '').strip():
                    QuestionOption.objects.create(
                        question    = question,
                        option_text = opt['text'].strip(),
                        is_correct  = bool(opt.get('is_correct', False)),
                        order       = i,
                    )

        elif q_type == 'fib':
            FIBAnswer.objects.create(
                question         = question,
                correct_answer   = request.POST.get('correct_answer', ''),
                accepted_answers = request.POST.get('accepted_answers', ''),
                evaluation_mode  = request.POST.get('eval_mode', 'semantic'),
                partial_credit   = request.POST.get('partial_credit') != 'false',
            )

    return JsonResponse({'success': True, 'question_id': question.id, 'total': exam.question_count})


@require_POST
@login_required
def validate_answer_api(request):
    if not request.user.is_authenticated or not request.user.ai_validation_enabled:
        return JsonResponse({'is_suspicious': False, 'message': ''})
    try:
        data   = json.loads(request.body)
        result = AnswerValidator.validate(
            question_text = data.get('question_text', ''),
            answer_text   = data.get('answer_text', ''),
            question_type = data.get('question_type', 'mcq'),
        )
        return JsonResponse(result)
    except Exception:
        return JsonResponse({'is_suspicious': False, 'message': ''})


@require_POST
@login_required
@faculty_required
def publish_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    if exam.question_count == 0:
        messages.error(request, 'Cannot publish an exam with no questions.')
        return redirect('faculty:add_question', exam_id=exam_id)

    start_str = request.POST.get('start_time', '')
    end_str   = request.POST.get('end_time', '')

    try:
        if start_str:
            exam.start_time = datetime.fromisoformat(start_str)
        if end_str:
            exam.end_time = datetime.fromisoformat(end_str)
        exam.status = 'published'
        exam.save()
        messages.success(request, f'"{exam.title}" published successfully!')
    except (ValueError, TypeError) as e:
        messages.error(request, f'Invalid date format: {e}')

    return redirect('faculty:dashboard')


@login_required
@faculty_required
def exam_results_view(request, exam_id):
    exam     = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    attempts = exam.attempts.filter(
        status__in=['submitted', 'auto_submitted']
    ).select_related('student').prefetch_related('result')
    return render(request, 'faculty/exam_results.html', {'exam': exam, 'attempts': attempts})


@require_POST
@login_required
@faculty_required
def toggle_ai_validation(request):
    user = request.user
    user.ai_validation_enabled = not user.ai_validation_enabled
    user.save(update_fields=['ai_validation_enabled'])
    return JsonResponse({'enabled': user.ai_validation_enabled})


@login_required
@faculty_required
def delete_question(request, question_id):
    q = get_object_or_404(Question, id=question_id, exam__created_by=request.user)
    exam_id = q.exam_id
    q.delete()
    return JsonResponse({'success': True})


# ── Student Views ─────────────────────────────────────────────────────────────

@login_required
@student_required
def student_dashboard(request):
    from apps.courses.models import StudentBatch
    enrollment = StudentBatch.objects.filter(
        student=request.user
    ).select_related('batch__course').first()

    available_exams = []
    past_attempts   = request.user.attempts.select_related(
        'exam', 'exam__batch_subject'
    ).prefetch_related('result').order_by('-start_time')[:10]

    if enrollment:
        batch_subjects = BatchSubject.objects.filter(semester__batch=enrollment.batch)
        available_exams = Exam.objects.filter(
            batch_subject__in=batch_subjects,
            status__in=['published', 'active'],
        ).exclude(
            attempts__student=request.user
        ).select_related('batch_subject')

    return render(request, 'student/dashboard.html', {
        'enrollment':     enrollment,
        'available_exams': available_exams,
        'past_attempts':  past_attempts,
    })


@login_required
@student_required
def start_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)
    if ExamAttempt.objects.filter(student=request.user, exam=exam).exists():
        messages.warning(request, 'You have already attempted this exam.')
        return redirect('student:dashboard')

    attempt = ExamAttempt.objects.create(
        student    = request.user,
        exam       = exam,
        ip_address = request.META.get('REMOTE_ADDR'),
    )
    return redirect('student:take_exam', attempt_id=attempt.id)


@login_required
def take_exam(request, attempt_id):
    attempt = get_object_or_404(ExamAttempt, id=attempt_id, student=request.user)
    if attempt.status != 'in_progress':
        return redirect('student:view_result', attempt_id=attempt_id)

    import random
    questions = list(attempt.exam.questions.prefetch_related('options').all())
    if attempt.exam.shuffle_questions:
        random.shuffle(questions)

    return render(request, 'student/take_exam.html', {
        'attempt':          attempt,
        'questions':        questions,
        'exam':             attempt.exam,
        'duration_seconds': attempt.exam.duration_minutes * 60,
    })


@require_POST
@login_required
def submit_exam(request, attempt_id):
    attempt = get_object_or_404(ExamAttempt, id=attempt_id, student=request.user, status='in_progress')

    try:
        data    = json.loads(request.body)
        answers = data.get('answers', {})
        tab_switches = int(data.get('tab_switch_count', 0))
    except (json.JSONDecodeError, ValueError):
        answers = {}
        tab_switches = 0

    total_score = fib_score = mcq_score = tf_score = 0.0

    with transaction.atomic():
        for question in attempt.exam.questions.all():
            qid = str(question.id)
            student_ans = StudentAnswer(attempt=attempt, question=question)

            if question.question_type in ('mcq', 'tf'):
                opt_id = answers.get(qid)
                if opt_id:
                    try:
                        option = QuestionOption.objects.get(id=opt_id, question=question)
                        student_ans.selected_option = option
                        student_ans.is_correct      = option.is_correct
                        student_ans.score_awarded   = float(question.marks) if option.is_correct else 0.0
                    except QuestionOption.DoesNotExist:
                        student_ans.is_correct    = False
                        student_ans.score_awarded = 0.0
                else:
                    student_ans.is_correct    = False
                    student_ans.score_awarded = 0.0

                if question.question_type == 'mcq':
                    mcq_score += student_ans.score_awarded
                else:
                    tf_score  += student_ans.score_awarded

            elif question.question_type == 'fib':
                text_ans               = answers.get(qid, '').strip()
                student_ans.text_answer    = text_ans
                student_ans.is_ai_evaluated = True
                if hasattr(question, 'fib_answer') and text_ans:
                    ratio, feedback = FIBEvaluator.evaluate(text_ans, question.fib_answer)
                    student_ans.ai_similarity_score = ratio
                    student_ans.ai_feedback         = feedback
                    student_ans.score_awarded       = round(question.marks * ratio, 2)
                    student_ans.is_correct          = ratio >= 0.75
                    fib_score += student_ans.score_awarded
                else:
                    student_ans.score_awarded = 0.0
                    student_ans.is_correct    = False
                    student_ans.ai_feedback   = 'No answer provided.'

            total_score += student_ans.score_awarded
            student_ans.save()

        attempt.status          = 'submitted' if not data.get('auto_submit') else 'auto_submitted'
        attempt.submit_time     = timezone.now()
        attempt.tab_switch_count = tab_switches
        attempt.is_proctoring_flagged = tab_switches >= 3
        attempt.save()

        total_marks = attempt.exam.total_marks
        percentage  = round((total_score / total_marks) * 100, 2) if total_marks else 0
        grade       = ExamResult.compute_grade(percentage)

        ExamResult.objects.create(
            attempt        = attempt,
            total_marks    = total_marks,
            obtained_marks = total_score,
            percentage     = percentage,
            grade          = grade,
            is_passed      = percentage >= attempt.exam.pass_marks,
            mcq_score      = mcq_score,
            fib_score      = fib_score,
            tf_score       = tf_score,
            time_taken_mins = attempt.duration_taken,
        )

    return JsonResponse({'success': True, 'attempt_id': attempt_id})


@login_required
def view_result(request, attempt_id):
    attempt = get_object_or_404(ExamAttempt, id=attempt_id, student=request.user)
    answers = attempt.answers.select_related(
        'question', 'selected_option', 'question__fib_answer'
    ).prefetch_related('question__options').all()

    return render(request, 'student/result.html', {
        'attempt': attempt,
        'result':  getattr(attempt, 'result', None),
        'answers': answers,
    })


# ── Helpers ───────────────────────────────────────────────────────────────────

def _count_students_for_faculty(faculty):
    from apps.courses.models import StudentBatch
    batch_ids = FacultySubjectAllocation.objects.filter(
        faculty=faculty
    ).values_list('batch_subject__semester__batch_id', flat=True)
    return StudentBatch.objects.filter(batch_id__in=batch_ids).values('student').distinct().count()
