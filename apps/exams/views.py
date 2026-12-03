"""
Examify - Faculty & Student Views
Refactored to delegate business logic to apps.exams.services and apps.exams.forms.
"""
import functools
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction

from apps.exams.models import (
    Exam, Question, QuestionOption, FIBAnswer, ExamAttempt
)
from apps.exams.forms import ExamForm, PublishExamForm
from apps.exams.services.ai import AnswerValidator
from apps.exams.services.grading import evaluate_attempt
from apps.exams.services.exam_service import (
    get_faculty_allocated_subjects,
    can_faculty_manage_subject,
    get_student_enrolled_batches,
    can_student_take_exam,
    get_shuffled_questions_with_options,
    count_live_exams,
)
from apps.courses.models import BatchSubject, FacultySubjectAllocation, StudentBatch


# ── Decorators ────────────────────────────────────────────────────────────────

def faculty_required(view_func):
    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if request.user.role not in ('faculty', 'admin') and not request.user.is_superuser:
            messages.error(request, 'Faculty access required.')
            return redirect('student:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


def student_required(view_func):
    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if request.user.role != 'student':
            return redirect('faculty:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


# ── Faculty Views ─────────────────────────────────────────────────────────────

@login_required
@faculty_required
def faculty_dashboard(request):
    allocations = FacultySubjectAllocation.objects.filter(
        faculty=request.user,
        is_active=True,
    ).select_related('batch_subject__semester__batch__course', 'batch_subject__subject_template')

    all_exams = Exam.objects.filter(
        created_by=request.user
    ).select_related('batch_subject__subject_template').order_by('-created_at')

    hour = timezone.localtime(timezone.now()).hour
    greeting = 'morning' if hour < 12 else ('afternoon' if hour < 17 else 'evening')

    context = {
        'allocations':    allocations,
        'recent_exams':   all_exams[:10],
        'total_exams':    all_exams.count(),
        'active_exams':   count_live_exams(all_exams),
        'total_students': _count_students_for_faculty(request.user),
        'greeting':       greeting,
    }
    return render(request, 'faculty/dashboard.html', context)


@login_required
@faculty_required
def create_exam(request):
    allocated_subjects = get_faculty_allocated_subjects(request.user)

    if request.method == 'POST':
        form = ExamForm(request.POST, allocated_subjects=allocated_subjects)
        if form.is_valid():
            subject = form.cleaned_data['batch_subject']
            if not can_faculty_manage_subject(request.user, subject):
                messages.error(request, 'You are not allocated to teach this subject.')
                return render(request, 'faculty/create_exam.html', {'subjects': allocated_subjects, 'form': form})

            exam = form.save(commit=False)
            exam.created_by = request.user
            exam.total_marks = 0
            exam.save()
            messages.success(request, f'Exam "{exam.title}" created! Now add questions.')
            return redirect('faculty:add_question', exam_id=exam.id)

        for field, errs in form.errors.items():
            for err in errs:
                messages.error(request, f'{field}: {err}' if field != '__all__' else err)
        return render(request, 'faculty/create_exam.html', {'subjects': allocated_subjects, 'form': form})

    return render(request, 'faculty/create_exam.html', {'subjects': allocated_subjects})


@login_required
@faculty_required
def add_question(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    questions = exam.questions.prefetch_related('options').select_related('fib_answer').all()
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

    q_type        = request.POST.get('question_type', 'mcq')
    question_text = request.POST.get('question_text', '').strip()
    ai_override   = request.POST.get('ai_override') == 'true'
    ai_warn_shown = request.POST.get('ai_warning_shown') == 'true' or ai_override
    ai_warn_msg   = request.POST.get('ai_warning_message', '').strip()

    if not question_text:
        return JsonResponse({'success': False, 'error': 'Question text is required.'}, status=400)

    try:
        marks = max(1, int(request.POST.get('marks', 2)))
    except (ValueError, TypeError):
        marks = 2

    if q_type in ('mcq', 'tf'):
        try:
            options_data = json.loads(request.POST.get('options_json', '[]'))
        except (json.JSONDecodeError, TypeError):
            options_data = []
        valid_opts = [o for o in options_data if (o.get('text') or '').strip()]
        if len(valid_opts) < 2:
            return JsonResponse({'success': False, 'error': 'At least 2 options are required.'}, status=400)
        if not any(bool(o.get('is_correct')) for o in valid_opts):
            return JsonResponse({'success': False, 'error': 'Please mark one option as correct.'}, status=400)
    elif q_type == 'fib':
        correct_ans = request.POST.get('correct_answer', '').strip()
        if not correct_ans:
            return JsonResponse({'success': False, 'error': 'Correct answer is required for FIB questions.'}, status=400)
    else:
        return JsonResponse({'success': False, 'error': 'Invalid question type.'}, status=400)

    with transaction.atomic():
        question = Question.objects.create(
            exam                = exam,
            question_text       = question_text,
            question_type       = q_type,
            marks               = marks,
            difficulty          = request.POST.get('difficulty', 'medium'),
            explanation         = request.POST.get('explanation', '').strip(),
            ai_warning_shown    = ai_warn_shown,
            ai_warning_message  = ai_warn_msg,
            faculty_overrode_ai = ai_override,
            order               = exam.questions.count() + 1,
        )

        if q_type in ('mcq', 'tf'):
            for i, opt in enumerate(valid_opts):
                QuestionOption.objects.create(
                    question    = question,
                    option_text = opt['text'].strip(),
                    is_correct  = bool(opt.get('is_correct', False)),
                    order       = i,
                )
        elif q_type == 'fib':
            FIBAnswer.objects.create(
                question         = question,
                correct_answer   = correct_ans,
                accepted_answers = request.POST.get('accepted_answers', '').strip(),
                evaluation_mode  = request.POST.get('eval_mode', 'semantic'),
                partial_credit   = request.POST.get('partial_credit') != 'false',
            )

        exam.recalculate_total_marks(save=True)

    return JsonResponse({
        'success': True,
        'question_id': question.id,
        'total': exam.question_count,
        'total_marks': exam.total_marks,
    })


@require_POST
@login_required
@faculty_required
def validate_answer_api(request):
    if not request.user.ai_validation_enabled:
        return JsonResponse({'is_suspicious': False, 'message': '', 'suggestions': [], 'tier': 'disabled'})
    try:
        data = json.loads(request.body)
        result = AnswerValidator.validate(
            question_text = data.get('question_text', ''),
            answer_text   = data.get('answer_text', ''),
            question_type = data.get('question_type', 'mcq'),
            options       = data.get('options'),
        )
        return JsonResponse(result)
    except Exception:
        return JsonResponse({'is_suspicious': False, 'message': '', 'suggestions': [], 'tier': 'local'})


@require_POST
@login_required
@faculty_required
def publish_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    if exam.question_count == 0:
        messages.error(request, 'Cannot publish an exam with no questions.')
        return redirect('faculty:add_question', exam_id=exam_id)

    form = PublishExamForm(request.POST)
    if form.is_valid():
        exam.start_time = form.cleaned_data['start_time']
        exam.end_time   = form.cleaned_data['end_time']
        exam.status     = 'published'
        exam.recalculate_total_marks(save=False)
        if exam.pass_marks > exam.total_marks:
            exam.pass_marks = max(1, int(exam.total_marks * 0.4))
        exam.save()
        messages.success(request, f'"{exam.title}" published successfully!')
        return redirect('faculty:dashboard')

    for err in form.non_field_errors():
        messages.error(request, err)
    for field, errs in form.errors.items():
        if field != '__all__':
            for err in errs:
                messages.error(request, f'{field}: {err}')
    return redirect('faculty:add_question', exam_id=exam_id)


@login_required
@faculty_required
def exam_results_view(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    attempts = exam.attempts.filter(
        status__in=['submitted', 'auto_submitted', 'flagged']
    ).select_related('student').prefetch_related('result', 'proctoring_events')
    return render(request, 'faculty/exam_results.html', {'exam': exam, 'attempts': attempts})


@require_POST
@login_required
@faculty_required
def toggle_ai_validation(request):
    user = request.user
    user.ai_validation_enabled = not user.ai_validation_enabled
    user.save(update_fields=['ai_validation_enabled'])
    return JsonResponse({'enabled': user.ai_validation_enabled})


@require_POST
@login_required
@faculty_required
def delete_question(request, question_id):
    q = get_object_or_404(Question, id=question_id, exam__created_by=request.user)
    exam = q.exam
    q.delete()
    exam.recalculate_total_marks(save=True)
    return JsonResponse({'success': True, 'total_marks': exam.total_marks})


# ── Student Views ─────────────────────────────────────────────────────────────

@login_required
@student_required
def student_dashboard(request):
    enrollments = list(get_student_enrolled_batches(request.user))
    enrollment = enrollments[0] if enrollments else None
    batch_ids = [e.batch_id for e in enrollments]

    available_exams = []
    past_attempts = list(
        request.user.attempts.select_related(
            'exam', 'exam__batch_subject__subject_template'
        ).prefetch_related('result').order_by('-start_time')[:10]
    )

    if batch_ids:
        batch_subjects = BatchSubject.objects.filter(semester__batch_id__in=batch_ids)
        submitted_exam_ids = ExamAttempt.objects.filter(
            student=request.user
        ).exclude(status='in_progress').values_list('exam_id', flat=True)

        available_exams = Exam.objects.filter(
            batch_subject__in=batch_subjects,
            status__in=['published', 'active'],
        ).exclude(
            id__in=submitted_exam_ids
        ).select_related('batch_subject__subject_template')

    scored_pcts = [
        a.result.percentage for a in past_attempts
        if hasattr(a, 'result') and a.result is not None
    ]
    best_score = round(max(scored_pcts), 1) if scored_pcts else None
    avg_score  = round(sum(scored_pcts) / len(scored_pcts), 1) if scored_pcts else None

    return render(request, 'student/dashboard.html', {
        'enrollment':      enrollment,
        'enrollments':     enrollments,
        'available_exams': available_exams,
        'past_attempts':   past_attempts,
        'best_score':      best_score,
        'avg_score':       avg_score,
    })


@login_required
@student_required
def start_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)
    allowed, reason = can_student_take_exam(request.user, exam)
    if not allowed:
        messages.warning(request, reason)
        return redirect('student:dashboard')

    existing = ExamAttempt.objects.filter(student=request.user, exam=exam, status='in_progress').first()
    if existing:
        if existing.remaining_seconds <= 0:
            evaluate_attempt(existing, {}, auto_submit=True)
            messages.info(request, 'Your previous exam session expired and was auto-submitted.')
            return redirect('student:view_result', attempt_id=existing.id)
        return redirect('student:take_exam', attempt_id=existing.id)

    attempt = ExamAttempt.objects.create(
        student    = request.user,
        exam       = exam,
        ip_address = request.META.get('REMOTE_ADDR'),
    )
    return redirect('student:take_exam', attempt_id=attempt.id)


@login_required
@student_required
def take_exam(request, attempt_id):
    attempt = get_object_or_404(ExamAttempt, id=attempt_id, student=request.user)
    if attempt.status != 'in_progress':
        return redirect('student:view_result', attempt_id=attempt_id)

    remaining = attempt.remaining_seconds
    if remaining <= 0:
        evaluate_attempt(attempt, {}, auto_submit=True)
        messages.info(request, 'Exam time expired — your attempt was auto-submitted.')
        return redirect('student:view_result', attempt_id=attempt_id)

    question_items = get_shuffled_questions_with_options(attempt.exam)

    return render(request, 'student/take_exam.html', {
        'attempt':          attempt,
        'questions':        [item['question'] for item in question_items],
        'question_items':   question_items,
        'exam':             attempt.exam,
        'duration_seconds': remaining,
    })


@require_POST
@login_required
@student_required
def submit_exam(request, attempt_id):
    attempt = get_object_or_404(ExamAttempt, id=attempt_id, student=request.user, status='in_progress')

    try:
        data = json.loads(request.body)
        answers = data.get('answers', {}) or {}
        tab_switches = int(data.get('tab_switch_count', 0))
        auto_submit = bool(data.get('auto_submit', False))
    except (json.JSONDecodeError, ValueError, TypeError):
        answers = {}
        tab_switches = 0
        auto_submit = False

    evaluate_attempt(attempt, answers, auto_submit=auto_submit, tab_switches=tab_switches)
    return JsonResponse({'success': True, 'attempt_id': attempt_id})


@login_required
def view_result(request, attempt_id):
    if request.user.role in ('faculty', 'admin') or request.user.is_superuser:
        attempt = get_object_or_404(ExamAttempt, id=attempt_id)
    else:
        attempt = get_object_or_404(ExamAttempt, id=attempt_id, student=request.user)
        if not attempt.exam.show_result_immediately and attempt.exam.effective_status != 'closed':
            messages.info(request, 'Results for this exam will be visible once the exam closes.')
            return redirect('student:dashboard')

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
    batch_ids = FacultySubjectAllocation.objects.filter(
        faculty=faculty,
        is_active=True,
    ).values_list('batch_subject__semester__batch_id', flat=True)
    return StudentBatch.objects.filter(batch_id__in=batch_ids).values('student').distinct().count()
