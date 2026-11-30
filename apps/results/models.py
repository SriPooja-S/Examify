from django.db import models
from apps.exams.models import ExamAttempt


class ExamResult(models.Model):
    attempt        = models.OneToOneField(ExamAttempt, on_delete=models.CASCADE, related_name='result')
    total_marks    = models.PositiveIntegerField()
    obtained_marks = models.FloatField()
    percentage     = models.FloatField()
    grade          = models.CharField(max_length=4)
    is_passed      = models.BooleanField()
    mcq_score      = models.FloatField(default=0)
    fib_score      = models.FloatField(default=0)
    tf_score       = models.FloatField(default=0)
    time_taken_mins = models.PositiveIntegerField(null=True, blank=True)
    generated_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'exam_results'

    def __str__(self):
        return f"{self.attempt} → {self.obtained_marks}/{self.total_marks} ({self.grade})"

    @staticmethod
    def compute_grade(percentage):
        if percentage >= 90: return 'O'
        if percentage >= 80: return 'A+'
        if percentage >= 70: return 'A'
        if percentage >= 60: return 'B+'
        if percentage >= 50: return 'B'
        if percentage >= 40: return 'C'
        return 'F'
