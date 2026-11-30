"""
Examify - Exam Engine Models
"""
from django.db import models
from django.conf import settings
from django.utils import timezone
from apps.courses.models import BatchSubject


class Exam(models.Model):
    STATUS_CHOICES = [
        ('draft',     'Draft'),
        ('published', 'Published'),
        ('active',    'Active'),
        ('closed',    'Closed'),
    ]

    title              = models.CharField(max_length=200)
    batch_subject      = models.ForeignKey(BatchSubject, on_delete=models.CASCADE, related_name='exams')
    created_by         = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='created_exams')
    instructions       = models.TextField(blank=True)
    duration_minutes   = models.PositiveIntegerField(default=60)
    total_marks        = models.PositiveIntegerField(default=100)
    pass_marks         = models.PositiveIntegerField(default=40)
    status             = models.CharField(max_length=12, choices=STATUS_CHOICES, default='draft')
    start_time         = models.DateTimeField(null=True, blank=True)
    end_time           = models.DateTimeField(null=True, blank=True)
    shuffle_questions  = models.BooleanField(default=True)
    shuffle_options    = models.BooleanField(default=True)
    show_result_immediately = models.BooleanField(default=True)
    created_at         = models.DateTimeField(auto_now_add=True)
    updated_at         = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'exams'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} [{self.batch_subject.subject_code}]"

    @property
    def is_live(self):
        if not self.start_time or not self.end_time:
            return False
        now = timezone.now()
        return self.status in ('published', 'active') and self.start_time <= now <= self.end_time

    @property
    def question_count(self):
        return self.questions.count()


class Question(models.Model):
    TYPE_CHOICES = [
        ('mcq', 'Multiple Choice'),
        ('tf',  'True / False'),
        ('fib', 'Fill in the Blank'),
    ]
    DIFFICULTY_CHOICES = [('easy', 'Easy'), ('medium', 'Medium'), ('hard', 'Hard')]

    exam              = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='questions')
    question_text     = models.TextField()
    question_type     = models.CharField(max_length=5, choices=TYPE_CHOICES)
    marks             = models.PositiveSmallIntegerField(default=2)
    difficulty        = models.CharField(max_length=8, choices=DIFFICULTY_CHOICES, default='medium')
    order             = models.PositiveSmallIntegerField(default=0)
    explanation       = models.TextField(blank=True)
    ai_warning_shown  = models.BooleanField(default=False)
    ai_warning_message = models.TextField(blank=True)
    faculty_overrode_ai = models.BooleanField(default=False)

    class Meta:
        db_table = 'questions'
        ordering = ['order']

    def __str__(self):
        return f"[{self.get_question_type_display()}] {self.question_text[:60]}"

    @property
    def correct_answer_text(self):
        if self.question_type in ('mcq', 'tf'):
            opt = self.options.filter(is_correct=True).first()
            return opt.option_text if opt else ''
        elif self.question_type == 'fib':
            return self.fib_answer.correct_answer if hasattr(self, 'fib_answer') else ''
        return ''


class QuestionOption(models.Model):
    question    = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='options')
    option_text = models.CharField(max_length=500)
    is_correct  = models.BooleanField(default=False)
    order       = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = 'question_options'
        ordering = ['order']

    def __str__(self):
        return f"{'✓' if self.is_correct else '✗'} {self.option_text[:50]}"


class FIBAnswer(models.Model):
    EVAL_MODE_CHOICES = [
        ('exact',    'Exact Match'),
        ('fuzzy',    'Fuzzy / Spell-tolerant'),
        ('semantic', 'Semantic / AI-based'),
    ]

    question         = models.OneToOneField(Question, on_delete=models.CASCADE, related_name='fib_answer')
    correct_answer   = models.TextField()
    accepted_answers = models.TextField(blank=True, help_text="Pipe-separated alternate answers")
    evaluation_mode  = models.CharField(max_length=10, choices=EVAL_MODE_CHOICES, default='semantic')
    partial_credit   = models.BooleanField(default=True)
    min_score_ratio  = models.FloatField(default=0.5)

    class Meta:
        db_table = 'fib_answers'

    def get_accepted_list(self):
        answers = [self.correct_answer]
        if self.accepted_answers:
            answers.extend([a.strip() for a in self.accepted_answers.split('|') if a.strip()])
        return answers

    def __str__(self):
        return f"FIB: {self.correct_answer[:50]}"


class ExamAttempt(models.Model):
    STATUS_CHOICES = [
        ('in_progress',   'In Progress'),
        ('submitted',     'Submitted'),
        ('auto_submitted','Auto-Submitted'),
        ('flagged',       'Flagged'),
    ]

    student               = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='attempts')
    exam                  = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='attempts')
    start_time            = models.DateTimeField(auto_now_add=True)
    submit_time           = models.DateTimeField(null=True, blank=True)
    status                = models.CharField(max_length=16, choices=STATUS_CHOICES, default='in_progress')
    ip_address            = models.GenericIPAddressField(null=True, blank=True)
    tab_switch_count      = models.PositiveIntegerField(default=0)
    face_away_count       = models.PositiveIntegerField(default=0)
    is_proctoring_flagged = models.BooleanField(default=False)
    proctor_notes         = models.TextField(blank=True)

    class Meta:
        db_table = 'exam_attempts'
        unique_together = ('student', 'exam')

    def __str__(self):
        return f"{self.student.username} - {self.exam.title}"

    @property
    def duration_taken(self):
        if self.submit_time:
            return (self.submit_time - self.start_time).seconds // 60
        return None


class StudentAnswer(models.Model):
    attempt         = models.ForeignKey(ExamAttempt, on_delete=models.CASCADE, related_name='answers')
    question        = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='student_answers')
    selected_option = models.ForeignKey(QuestionOption, on_delete=models.SET_NULL, null=True, blank=True)
    text_answer     = models.TextField(blank=True)
    is_correct      = models.BooleanField(null=True)
    score_awarded   = models.FloatField(default=0)
    ai_similarity_score = models.FloatField(null=True, blank=True)
    ai_feedback     = models.TextField(blank=True)
    is_ai_evaluated = models.BooleanField(default=False)
    answered_at     = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'student_answers'
        unique_together = ('attempt', 'question')

    def __str__(self):
        return f"{self.attempt.student.username} → Q{self.question.id}"
