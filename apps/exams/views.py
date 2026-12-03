"""
Examify - Faculty & Student Views
Refactored to delegate business logic to apps.exams.services and apps.exams.forms.
"""
import functools
import json
from collections import defaultdict
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction
from django.db.models import Q

from apps.exams.models import (
    Exam, Question, QuestionOption, FIBAnswer, ExamAttempt, StudentAnswer
)
from apps.exams.forms import ExamForm, PublishExamForm
from apps.exams.services.ai import AnswerValidator
from apps.exams.services.grading import evaluate_attempt, recompute_exam_result
from apps.exams.services.exam_service import (
    get_faculty_allocated_subjects,
    can_faculty_manage_subject,
    get_student_enrolled_batches,
    can_student_take_exam,
    get_shuffled_questions_with_options,
    count_live_exams,
)
from apps.courses.models import BatchSubject, FacultySubjectAllocation, StudentBatch
from apps.proctoring.models import ProctoringEvent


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
def my_exams_view(request):
    status_filter = request.GET.get('status', 'all')
    search_q = request.GET.get('q', '').strip()

    exams_qs = Exam.objects.filter(
        created_by=request.user
    ).select_related('batch_subject__subject_template', 'batch_subject__semester__batch').order_by('-created_at')

    if search_q:
        exams_qs = exams_qs.filter(
            Q(title__icontains=search_q)
            | Q(batch_subject__subject_code__icontains=search_q)
            | Q(batch_subject__subject_template__name__icontains=search_q)
        )

    exams = list(exams_qs)
    if status_filter != 'all':
        exams = [e for e in exams if e.effective_status == status_filter]

    return render(request, 'faculty/my_exams.html', {
        'exams': exams,
        'status_filter': status_filter,
        'search_q': search_q,
    })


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
def edit_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    allocated_subjects = get_faculty_allocated_subjects(request.user)

    if request.method == 'POST':
        form = ExamForm(request.POST, instance=exam, allocated_subjects=allocated_subjects)
        if form.is_valid():
            subject = form.cleaned_data['batch_subject']
            if not can_faculty_manage_subject(request.user, subject):
                messages.error(request, 'You are not allocated to teach this subject.')
            else:
                form.save()
                messages.success(request, f'Exam "{exam.title}" updated successfully.')
                return redirect('faculty:my_exams')
        else:
            for field, errs in form.errors.items():
                for err in errs:
                    messages.error(request, f'{field}: {err}' if field != '__all__' else err)

    return render(request, 'faculty/edit_exam.html', {
        'exam': exam,
        'subjects': allocated_subjects,
    })


@require_POST
@login_required
@faculty_required
def close_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    exam.status = 'closed'
    exam.save(update_fields=['status', 'updated_at'])
    messages.success(request, f'Exam "{exam.title}" has been closed.')
    return redirect('faculty:my_exams')


@require_POST
@login_required
@faculty_required
def delete_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id, created_by=request.user)
    title = exam.title
    exam.delete()
    messages.success(request, f'Exam "{title}" deleted.')
    return redirect('faculty:my_exams')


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
    attempts = list(
        exam.attempts.filter(
            status__in=['submitted', 'auto_submitted', 'flagged']
        ).select_related('student').prefetch_related('result', 'proctoring_events')
    )
    pcts = [a.result.percentage for a in attempts if hasattr(a, 'result') and a.result is not None]
    passed_count = sum(1 for a in attempts if hasattr(a, 'result') and a.result and a.result.is_passed)
    flagged_count = sum(1 for a in attempts if a.is_proctoring_flagged)
    avg_pct = round(sum(pcts) / len(pcts), 1) if pcts else 0.0

    return render(request, 'faculty/exam_results.html', {
        'exam':          exam,
        'attempts':      attempts,
        'avg_pct':       avg_pct,
        'passed_count':  passed_count,
        'flagged_count': flagged_count,
    })


@login_required
@faculty_required
def results_overview_view(request):
    exams = Exam.objects.filter(
        created_by=request.user
    ).select_related('batch_subject__subject_template').prefetch_related('attempts__result').order_by('-created_at')

    exam_summaries = []
    for exam in exams:
        submitted = [a for a in exam.attempts.all() if a.status in ('submitted', 'auto_submitted', 'flagged')]
        scored = [a.result for a in submitted if hasattr(a, 'result') and a.result is not None]
        avg_pct = round(sum(r.percentage for r in scored) / len(scored), 1) if scored else None
        pass_rate = round((sum(1 for r in scored if r.is_passed) / len(scored)) * 100, 1) if scored else None
        flagged = sum(1 for a in submitted if a.is_proctoring_flagged)
        exam_summaries.append({
            'exam': exam,
            'submissions': len(submitted),
            'avg_pct': avg_pct,
            'pass_rate': pass_rate,
            'flagged': flagged,
        })

    return render(request, 'faculty/results_overview.html', {
        'exam_summaries': exam_summaries,
    })


@login_required
@faculty_required
def faculty_attempt_detail(request, attempt_id):
    attempt = get_object_or_404(
        ExamAttempt.objects.select_related('student', 'exam', 'exam__batch_subject'),
        id=attempt_id,
        exam__created_by=request.user,
    )

    if request.method == 'POST':
        answer_id = request.POST.get('answer_id')
        new_score_raw = request.POST.get('score_awarded')
        proctor_notes = request.POST.get('proctor_notes')

        if answer_id and new_score_raw is not None:
            ans = get_object_or_404(StudentAnswer, id=answer_id, attempt=attempt)
            try:
                new_score = max(0.0, min(float(ans.question.marks), float(new_score_raw)))
                ans.score_awarded = round(new_score, 2)
                ans.is_correct = new_score >= (ans.question.marks * 0.75)
                ans.ai_feedback = (ans.ai_feedback + ' [Manually graded by faculty]').strip()
                ans.save(update_fields=['score_awarded', 'is_correct', 'ai_feedback'])
                recompute_exam_result(attempt)
                messages.success(request, 'Answer score updated and exam result recomputed.')
            except (ValueError, TypeError):
                messages.error(request, 'Invalid score value.')
        elif proctor_notes is not None:
            attempt.proctor_notes = proctor_notes.strip()
            attempt.is_proctoring_flagged = request.POST.get('is_proctoring_flagged') == 'on'
            attempt.save(update_fields=['proctor_notes', 'is_proctoring_flagged'])
            messages.success(request, 'Proctoring review saved.')

        return redirect('faculty:attempt_detail', attempt_id=attempt.id)

    answers = attempt.answers.select_related(
        'question', 'selected_option', 'question__fib_answer'
    ).prefetch_related('question__options').all()
    events = attempt.proctoring_events.all()[:50]

    return render(request, 'faculty/attempt_detail.html', {
        'attempt': attempt,
        'result':  getattr(attempt, 'result', None),
        'answers': answers,
        'events':  events,
    })


@login_required
@faculty_required
def question_bank_view(request):
    q_type = request.GET.get('type', 'all')
    difficulty = request.GET.get('difficulty', 'all')
    search_q = request.GET.get('q', '').strip()

    questions = Question.objects.filter(
        exam__created_by=request.user
    ).select_related('exam', 'exam__batch_subject', 'fib_answer').prefetch_related('options').order_by('-id')

    if q_type in ('mcq', 'tf', 'fib'):
        questions = questions.filter(question_type=q_type)
    if difficulty in ('easy', 'medium', 'hard'):
        questions = questions.filter(difficulty=difficulty)
    if search_q:
        questions = questions.filter(
            Q(question_text__icontains=search_q)
            | Q(exam__title__icontains=search_q)
            | Q(exam__batch_subject__subject_code__icontains=search_q)
        )

    my_exams = Exam.objects.filter(created_by=request.user).select_related('batch_subject').order_by('-created_at')

    return render(request, 'faculty/question_bank.html', {
        'questions':  questions[:100],
        'my_exams':   my_exams,
        'q_type':     q_type,
        'difficulty': difficulty,
        'search_q':   search_q,
    })


@require_POST
@login_required
@faculty_required
def clone_question(request, question_id):
    source_q = get_object_or_404(Question, id=question_id, exam__created_by=request.user)
    target_exam_id = request.POST.get('target_exam_id')
    target_exam = get_object_or_404(Exam, id=target_exam_id, created_by=request.user)

    with transaction.atomic():
        cloned = Question.objects.create(
            exam=target_exam,
            question_text=source_q.question_text,
            question_type=source_q.question_type,
            marks=source_q.marks,
            difficulty=source_q.difficulty,
            explanation=source_q.explanation,
            order=target_exam.questions.count() + 1,
        )
        for opt in source_q.options.all():
            QuestionOption.objects.create(
                question=cloned,
                option_text=opt.option_text,
                is_correct=opt.is_correct,
                order=opt.order,
            )
        if source_q.question_type == 'fib' and hasattr(source_q, 'fib_answer'):
            fib = source_q.fib_answer
            FIBAnswer.objects.create(
                question=cloned,
                correct_answer=fib.correct_answer,
                accepted_answers=fib.accepted_answers,
                evaluation_mode=fib.evaluation_mode,
                partial_credit=fib.partial_credit,
                min_score_ratio=fib.min_score_ratio,
            )
        target_exam.recalculate_total_marks(save=True)

    messages.success(request, f'Question cloned into "{target_exam.title}".')
    return redirect('faculty:question_bank')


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
def student_available_exams(request):
    enrollments = list(get_student_enrolled_batches(request.user))
    batch_ids = [e.batch_id for e in enrollments]

    live_exams = []
    upcoming_exams = []
    in_progress_map = {
        a.exam_id: a.id
        for a in ExamAttempt.objects.filter(student=request.user, status='in_progress')
    }

    if batch_ids:
        batch_subjects = BatchSubject.objects.filter(semester__batch_id__in=batch_ids)
        submitted_exam_ids = ExamAttempt.objects.filter(
            student=request.user
        ).exclude(status='in_progress').values_list('exam_id', flat=True)

        exams = Exam.objects.filter(
            batch_subject__in=batch_subjects,
            status__in=['published', 'active'],
        ).exclude(id__in=submitted_exam_ids).select_related('batch_subject__subject_template')

        for ex in exams:
            if ex.is_live:
                live_exams.append(ex)
            elif ex.effective_status == 'published':
                upcoming_exams.append(ex)

    return render(request, 'student/available_exams.html', {
        'live_exams':      live_exams,
        'upcoming_exams':  upcoming_exams,
        'in_progress_map': in_progress_map,
    })


@login_required
@student_required
def student_my_results(request):
    attempts = list(
        request.user.attempts.exclude(status='in_progress').select_related(
            'exam', 'exam__batch_subject__subject_template'
        ).prefetch_related('result').order_by('-submit_time', '-start_time')
    )
    return render(request, 'student/my_results.html', {'attempts': attempts})


@login_required
@student_required
def student_progress(request):
    attempts = list(
        request.user.attempts.exclude(status='in_progress').select_related(
            'exam', 'exam__batch_subject__subject_template'
        ).prefetch_related('result').order_by('submit_time', 'start_time')
    )

    scored = [a for a in attempts if hasattr(a, 'result') and a.result is not None]
    trend_labels = [a.exam.title[:22] for a in scored]
    trend_scores = [round(a.result.percentage, 1) for a in scored]

    subj_buckets = defaultdict(list)
    for a in scored:
        key = f"{a.exam.batch_subject.subject_code} — {a.exam.batch_subject.name}"
        subj_buckets[key].append(a.result.percentage)

    subject_labels = list(subj_buckets.keys())
    subject_avgs = [round(sum(v) / len(v), 1) for v in subj_buckets.values()]

    passed_count = sum(1 for a in scored if a.result.is_passed)
    avg_score = round(sum(trend_scores) / len(trend_scores), 1) if trend_scores else 0.0
    best_score = round(max(trend_scores), 1) if trend_scores else 0.0

    return render(request, 'student/progress.html', {
        'total_attempts':    len(scored),
        'passed_count':      passed_count,
        'avg_score':         avg_score,
        'best_score':        best_score,
        'trend_labels_json': json.dumps(trend_labels),
        'trend_scores_json': json.dumps(trend_scores),
        'subject_labels_json': json.dumps(subject_labels),
        'subject_avgs_json':   json.dumps(subject_avgs),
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


@require_POST
@login_required
@student_required
def log_proctor_event(request, attempt_id):
    """Real-time proctoring event logger (tab switch, copy/paste, fullscreen exit, face-api.js hooks)."""
    attempt = get_object_or_404(ExamAttempt, id=attempt_id, student=request.user, status='in_progress')

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'success': False, 'error': 'Invalid JSON.'}, status=400)

    valid_types = {choice[0] for choice in ProctoringEvent.EVENT_TYPES}
    event_type = data.get('event_type', 'tab_switch')
    if event_type not in valid_types:
        return JsonResponse({'success': False, 'error': 'Unsupported event_type.'}, status=400)

    severity = data.get('severity', 'medium')
    if severity not in ('low', 'medium', 'high'):
        severity = 'medium'

    details = str(data.get('details', ''))[:500]
    ProctoringEvent.objects.create(
        attempt=attempt,
        event_type=event_type,
        severity=severity,
        details=details,
    )

    update_fields = []
    if event_type == 'tab_switch':
        attempt.tab_switch_count += 1
        update_fields.append('tab_switch_count')
        if attempt.tab_switch_count >= 3 and not attempt.is_proctoring_flagged:
            attempt.is_proctoring_flagged = True
            update_fields.append('is_proctoring_flagged')
    elif event_type in ('face_away', 'multiple_faces'):
        attempt.face_away_count += 1
        update_fields.append('face_away_count')
        if attempt.face_away_count >= 5 and not attempt.is_proctoring_flagged:
            attempt.is_proctoring_flagged = True
            update_fields.append('is_proctoring_flagged')

    if update_fields:
        attempt.save(update_fields=update_fields)

    return JsonResponse({
        'success': True,
        'tab_switch_count': attempt.tab_switch_count,
        'face_away_count': attempt.face_away_count,
        'is_flagged': attempt.is_proctoring_flagged,
    })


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
