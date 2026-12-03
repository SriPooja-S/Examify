"""
Examify - Course & Academic Structure Models
Normalized to 3NF/BCNF with full academic domain modeling:
  - 4 Courses (XW, XD, XT, XC)
  - Multi-batch structure (year-wise)
  - 10 Semesters per batch (Semesters 7 & 10 are internship-only; Sem 1-6, 8-9 hold up to 5 subjects)
  - Dynamic syllabus & curriculum evolution per batch via SubjectTemplate + BatchSubject
  - Strict 6-character subject code: {batch_year:02d}{course_code}{semester_number}{subject_index} (e.g., 23XW11)
  - Per-semester faculty allocation with 1 active primary instructor + multiple assistant instructors
"""
from django.db import models
from django.db.models import Q
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator


COURSE_CODE_CHOICES = [
    ('XW', 'Software Systems'),
    ('XD', 'Data Science'),
    ('XT', 'Theoretical Computer Science'),
    ('XC', 'Cyber Security'),
]

INTERNSHIP_SEMESTERS = (7, 10)


class Course(models.Model):
    name           = models.CharField(max_length=100)
    code           = models.CharField(max_length=4, choices=COURSE_CODE_CHOICES, unique=True)
    description    = models.TextField(blank=True)
    duration_years = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(10)])
    created_at     = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'courses'
        ordering = ['code']

    def __str__(self):
        return f"{self.name} ({self.code})"


class Batch(models.Model):
    course     = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='batches')
    batch_year = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(99)],
        help_text="Two-digit intake year, e.g. 23 for 2023 intake"
    )
    start_date = models.DateField()
    end_date   = models.DateField(null=True, blank=True)
    is_active  = models.BooleanField(default=True)

    class Meta:
        db_table = 'batches'
        ordering = ['-batch_year', 'course__code']
        constraints = [
            models.UniqueConstraint(fields=['course', 'batch_year'], name='unique_course_batch_year'),
        ]

    def __str__(self):
        return f"{self.course.code}-{self.batch_year:02d}"

    def create_default_semesters(self):
        """Scaffold Semesters 1..10 for this batch (Semesters 7 & 10 marked as internship)."""
        start_yr = 2000 + self.batch_year
        created = []
        for sem_num in range(1, 11):
            yr_offset = (sem_num - 1) // 2
            acad_year = f"{start_yr + yr_offset}-{start_yr + yr_offset + 1}"
            sem, was_created = Semester.objects.get_or_create(
                batch=self,
                semester_number=sem_num,
                defaults={
                    'academic_year': acad_year,
                    'is_internship': sem_num in INTERNSHIP_SEMESTERS,
                }
            )
            if was_created:
                created.append(sem)
        return created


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
        constraints = [
            models.UniqueConstraint(fields=['student', 'batch'], name='unique_student_batch'),
        ]

    def clean(self):
        if self.student_id and self.student.role != 'student':
            raise ValidationError({'student': 'Only users with the Student role can be enrolled in a batch.'})

    def __str__(self):
        return f"{self.roll_number} - {self.batch}"


class Semester(models.Model):
    batch           = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='semesters')
    semester_number = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    academic_year   = models.CharField(max_length=9, help_text="e.g. 2023-2024")
    is_internship   = models.BooleanField(
        default=False,
        help_text="Internship semesters (7 and 10) have no classes or exams"
    )
    start_date      = models.DateField(null=True, blank=True)
    end_date        = models.DateField(null=True, blank=True)

    class Meta:
        db_table = 'semesters'
        ordering = ['batch', 'semester_number']
        constraints = [
            models.UniqueConstraint(fields=['batch', 'semester_number'], name='unique_batch_semester'),
            models.CheckConstraint(
                check=Q(semester_number__gte=1) & Q(semester_number__lte=10),
                name='semester_number_between_1_and_10',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.semester_number in INTERNSHIP_SEMESTERS:
            self.is_internship = True
        super().save(*args, **kwargs)

    def __str__(self):
        suffix = ' (Internship)' if self.is_internship else ''
        return f"{self.batch} - Sem {self.semester_number}{suffix}"


class SubjectTemplate(models.Model):
    """Reusable subject catalog independent of batch, semester, or syllabus."""
    name        = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'subject_templates'
        ordering = ['name']

    def __str__(self):
        return self.name


class BatchSubject(models.Model):
    """
    Concrete subject offering for a specific (semester, subject_index) in a batch.
    Supports dynamic curriculum & syllabus evolution across batches:
    22XW11 and 23XW11 can map to completely different SubjectTemplates or updated syllabi.
    Subject code is strictly 6 chars for academic semesters (1-6, 8-9): e.g. 23XW11.
    """
    semester         = models.ForeignKey(Semester, on_delete=models.CASCADE, related_name='subjects')
    subject_template = models.ForeignKey(SubjectTemplate, on_delete=models.PROTECT, related_name='batch_instances')
    subject_index    = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="1..5 within the semester"
    )
    subject_code     = models.CharField(max_length=10, unique=True, db_index=True, editable=False, blank=True)
    syllabus         = models.TextField(blank=True)
    credits          = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(10)])
    is_elective      = models.BooleanField(default=False)

    class Meta:
        db_table = 'batch_subjects'
        ordering = ['subject_code']
        constraints = [
            models.UniqueConstraint(fields=['semester', 'subject_index'], name='unique_semester_subject_index'),
            models.UniqueConstraint(fields=['semester', 'subject_template'], name='unique_semester_subject_template'),
            models.CheckConstraint(
                check=Q(subject_index__gte=1) & Q(subject_index__lte=5),
                name='subject_index_between_1_and_5',
            ),
        ]

    def compute_subject_code(self):
        batch = self.semester.batch
        sem_num = self.semester.semester_number
        return f"{batch.batch_year:02d}{batch.course.code}{sem_num}{self.subject_index}"

    def clean(self):
        if self.semester_id:
            if self.semester.is_internship or self.semester.semester_number in INTERNSHIP_SEMESTERS:
                raise ValidationError({
                    'semester': f"Semester {self.semester.semester_number} is an internship semester and cannot have subjects or exams."
                })

    def save(self, *args, **kwargs):
        self.full_clean()
        self.subject_code = self.compute_subject_code()
        super().save(*args, **kwargs)

    @property
    def name(self):
        return self.subject_template.name

    @property
    def academic_year(self):
        return self.semester.academic_year

    def __str__(self):
        return f"{self.subject_code} - {self.name}"


class FacultySubjectAllocation(models.Model):
    """
    M-M with role: Faculty allocated to a specific BatchSubject (scoped to its batch & semester).
    Enforces at most one active primary instructor per BatchSubject while allowing multiple assistants.
    Academic year is derived from batch_subject.semester.academic_year (3NF).
    """
    ROLE_CHOICES = [
        ('primary', 'Primary Instructor'),
        ('assistant', 'Assistant Instructor'),
    ]

    faculty       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='allocations'
    )
    batch_subject = models.ForeignKey(BatchSubject, on_delete=models.CASCADE, related_name='faculty_allocations')
    role          = models.CharField(max_length=12, choices=ROLE_CHOICES, default='primary')
    is_active     = models.BooleanField(default=True)
    allocated_on  = models.DateField(auto_now_add=True)

    class Meta:
        db_table = 'faculty_subject_allocations'
        constraints = [
            models.UniqueConstraint(fields=['faculty', 'batch_subject'], name='unique_faculty_per_batch_subject'),
        ]

    @property
    def academic_year(self):
        return self.batch_subject.semester.academic_year

    def clean(self):
        if self.faculty_id and self.faculty.role not in ('faculty', 'admin'):
            raise ValidationError({'faculty': 'Only users with Faculty or Admin role can be allocated to a subject.'})
        if self.batch_subject_id and self.role == 'primary' and self.is_active:
            existing = FacultySubjectAllocation.objects.filter(
                batch_subject=self.batch_subject,
                role='primary',
                is_active=True,
            ).exclude(pk=self.pk)
            if existing.exists():
                raise ValidationError({
                    'role': f"An active primary instructor is already assigned to {self.batch_subject.subject_code}."
                })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        status = '' if self.is_active else ' [Inactive]'
        return f"{self.faculty} → {self.batch_subject.subject_code} ({self.role}){status}"
