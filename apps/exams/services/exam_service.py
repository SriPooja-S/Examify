"""
Examify - Exam Lifecycle, Authorization & Eligibility Service
"""
import random
from typing import List, Tuple
from apps.courses.models import BatchSubject, FacultySubjectAllocation, StudentBatch
from apps.exams.models import Exam, ExamAttempt


def get_faculty_allocated_subjects(user):
    """Return active BatchSubjects this faculty member can create exams for."""
    qs = BatchSubject.objects.select_related(
        'semester__batch__course', 'subject_template'
    ).filter(semester__is_internship=False)

    if user.role == 'admin' or user.is_superuser:
        return qs
    return qs.filter(
        faculty_allocations__faculty=user,
        faculty_allocations__is_active=True,
    ).distinct()


def can_faculty_manage_subject(user, batch_subject: BatchSubject) -> bool:
    """Verify faculty has an active allocation for batch_subject (prevents IDOR)."""
    if user.role == 'admin' or user.is_superuser:
        return not batch_subject.semester.is_internship
    return FacultySubjectAllocation.objects.filter(
        faculty=user,
        batch_subject=batch_subject,
        is_active=True,
    ).exists()


def get_student_enrolled_batches(user):
    """Return all Batch IDs the student is enrolled in."""
    return StudentBatch.objects.filter(student=user).select_related('batch__course')


def can_student_take_exam(user, exam: Exam) -> Tuple[bool, str]:
    """
    Validate whether a student is eligible to start or resume an exam:
      1. Student is enrolled in the exam's batch
      2. Exam is currently live (published/active and within start_time..end_time)
      3. Student has not already submitted an attempt
    """
    batch_ids = set(StudentBatch.objects.filter(student=user).values_list('batch_id', flat=True))
    exam_batch_id = exam.batch_subject.semester.batch_id
    if exam_batch_id not in batch_ids:
        return False, 'You are not enrolled in the batch for this exam.'

    existing = ExamAttempt.objects.filter(student=user, exam=exam).first()
    if existing and existing.status != 'in_progress':
        return False, 'You have already submitted this exam.'

    if not exam.is_live:
        return False, 'This exam is not currently active.'

    return True, ''


def get_shuffled_questions_with_options(exam: Exam) -> List[dict]:
    """
    Return list of {'question': Question, 'options': [QuestionOption, ...]}
    respecting both exam.shuffle_questions and exam.shuffle_options.
    """
    questions = list(exam.questions.prefetch_related('options').all())
    if exam.shuffle_questions:
        random.shuffle(questions)

    items = []
    for q in questions:
        opts = list(q.options.all())
        if q.question_type == 'mcq' and exam.shuffle_options:
            random.shuffle(opts)
        items.append({'question': q, 'options': opts})
    return items


def count_live_exams(queryset) -> int:
    """Count exams whose effective_status is currently 'active'."""
    return sum(1 for exam in queryset if exam.effective_status == 'active')
