from django.db import models
from django.contrib.auth.models import AbstractUser


class UserProfile(AbstractUser):
    """
    Custom user model for both Faculty and Students.
    Must be set as AUTH_USER_MODEL in settings.py.
    """
    ROLE_CHOICES = [
        ('faculty', 'Faculty'),
        ('student', 'Student'),
        ('admin', 'Admin'),
    ]

    role                  = models.CharField(max_length=10, choices=ROLE_CHOICES, default='student')
    phone                 = models.CharField(max_length=15, blank=True)
    profile_pic           = models.ImageField(upload_to='profiles/', null=True, blank=True)
    created_at            = models.DateTimeField(auto_now_add=True)
    ai_validation_enabled = models.BooleanField(
        default=True,
        help_text="Toggle AI answer validation alerts during exam creation"
    )

    class Meta:
        db_table = 'user_profiles'

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"

    @property
    def is_faculty(self):
        return self.role == 'faculty'

    @property
    def is_student(self):
        return self.role == 'student'
