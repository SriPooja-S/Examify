"""
Examify - Course & Academic Structure Models
Normalized to 3NF/BCNF with full academic domain modeling.
"""
from django.db import models
from django.conf import settings


COURSE_CODE_CHOICES = [
    ('XW', 'Software Systems'),
    ('XD', 'Data Science'),
    ('XT', 'Theoretical Computer Science'),
    ('XC', 'Cyber Security'),
]


class Course(models.Model):
    name           = models.CharField(max_length=100)
    code           = models.CharField(max_length=4, choices=COURSE_CODE_CHOICES, unique=True)
    description    = models.TextField(blank=True)
    duration_years = models.PositiveSmallIntegerField(default=5)
    created_at     = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'courses'

    def __str__(self):
        return f"{self.name} ({self.code})"


class Batch(models.Model):
    course     = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='batches')
    batch_year = models.PositiveSmallIntegerField(help_text="e.g. 23 for 2023 intake")
    start_date = models.DateField()
    end_date   = models.DateField(null=True, blank=True)
    is_active  = models.BooleanField(default=True)

    class Meta:
        db_table = 'batches'
        unique_together = ('course', 'batch_year')

    def __str__(self):
        return f"{self.course.code}-{self.batch_year}"


class StudentBatch(models.Model):
    """M-M: Students enrolled in a Batch (junction table)."""
    student     = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='enrollments'
    )
    batch       = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='students')
    roll_number = models.CharField(max_length=20, unique=True)
    enrolled_on = models.DateField(auto_now_add=True)

    class Meta:
        db_table = 'student_batch'
        unique_together = ('student', 'batch')

    def __str__(self):
        return f"{self.roll_number} - {self.batch}"


class Semester(models.Model):
    batch           = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='semesters')
    semester_number = models.PositiveSmallIntegerField()
    academic_year   = models.CharField(max_length=9, help_text="e.g. 2023-2024")
    start_date      = models.DateField(null=True, blank=True)
    end_date        = models.DateField(null=True, blank=True)

    class Meta:
        db_table = 'semesters'
        unique_together = ('batch', 'semester_number')
        ordering = ['semester_number']

    def __str__(self):
        return f"{self.batch} - Sem {self.semester_number}"


class SubjectTemplate(models.Model):
    name        = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'subject_templates'

    def __str__(self):
        return self.name


class BatchSubject(models.Model):
    """
    Subject as it appears in a specific semester/batch.
    Subject code auto-generated: {batch_year}{course_code}{semester_number}{subject_index}
    e.g. 23XD11
    """
    semester         = models.ForeignKey(Semester, on_delete=models.CASCADE, related_name='subjects')
    subject_template = models.ForeignKey(SubjectTemplate, on_delete=models.PROTECT, related_name='batch_instances')
    subject_index    = models.PositiveSmallIntegerField(help_text="1..5 within the semester")
    syllabus         = models.TextField(blank=True)
    credits          = models.PositiveSmallIntegerField(default=3)
    is_elective      = models.BooleanField(default=False)

    class Meta:
        db_table = 'batch_subjects'
        unique_together = ('semester', 'subject_index')

    @property
    def subject_code(self):
        batch = self.semester.batch
        sem_num = self.semester.semester_number
        return f"{batch.batch_year:02d}{batch.course.code}{sem_num}{self.subject_index}"

    @property
    def name(self):
        return self.subject_template.name

    def __str__(self):
        return f"{self.subject_code} - {self.name}"


class FacultySubjectAllocation(models.Model):
    """M-M with role: faculty allocated to a batch subject."""
    ROLE_CHOICES = [('primary', 'Primary Instructor'), ('assistant', 'Assistant Instructor')]

    faculty       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='allocations'
    )
    batch_subject = models.ForeignKey(BatchSubject, on_delete=models.CASCADE, related_name='faculty_allocations')
    role          = models.CharField(max_length=12, choices=ROLE_CHOICES, default='primary')
    allocated_on  = models.DateField(auto_now_add=True)
    academic_year = models.CharField(max_length=9, blank=True)

    class Meta:
        db_table = 'faculty_subject_allocations'
        unique_together = ('faculty', 'batch_subject', 'role')

    def __str__(self):
        return f"{self.faculty} → {self.batch_subject.subject_code} ({self.role})"
