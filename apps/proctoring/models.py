"""
Examify - Proctoring Models
Logs timestamped client/camera proctoring events for each ExamAttempt.
"""
from django.db import models
from apps.exams.models import ExamAttempt


class ProctoringEvent(models.Model):
    EVENT_TYPES = [
        ('tab_switch',      'Tab Switch'),
        ('window_blur',     'Window Blur'),
        ('copy_attempt',    'Copy Attempt'),
        ('paste_attempt',   'Paste Attempt'),
        ('context_menu',    'Right-Click Attempt'),
        ('fullscreen_exit', 'Fullscreen Exit'),
        ('face_away',       'Face Turned Away'),
        ('multiple_faces',  'Multiple Faces Detected'),
    ]
    SEVERITY_CHOICES = [
        ('low',    'Low'),
        ('medium', 'Medium'),
        ('high',   'High'),
    ]

    attempt    = models.ForeignKey(ExamAttempt, on_delete=models.CASCADE, related_name='proctoring_events')
    event_type = models.CharField(max_length=24, choices=EVENT_TYPES)
    severity   = models.CharField(max_length=10, choices=SEVERITY_CHOICES, default='medium')
    details    = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'proctoring_events'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.attempt.student.username} | {self.get_event_type_display()} ({self.severity})"
