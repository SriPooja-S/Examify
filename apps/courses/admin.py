from django.contrib import admin
from django.utils.html import format_html
from .models import (
    Course, Batch, Semester, SubjectTemplate,
    BatchSubject, StudentBatch, FacultySubjectAllocation
)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display  = ('name', 'code', 'duration_years', 'batch_count')
    search_fields = ('name', 'code')

    def batch_count(self, obj):
        return obj.batches.count()
    batch_count.short_description = 'Batches'


class SemesterInline(admin.TabularInline):
    model  = Semester
    extra  = 0
    fields = ('semester_number', 'academic_year', 'is_internship', 'start_date', 'end_date')


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'course', 'batch_year', 'is_active', 'student_count')
    list_filter  = ('course', 'is_active')
    inlines      = [SemesterInline]
    actions      = ['scaffold_semesters']

    def student_count(self, obj):
        return obj.students.count()
    student_count.short_description = 'Students'

    @admin.action(description='Create default Semesters 1-10 (Sem 7 & 10 internship)')
    def scaffold_semesters(self, request, queryset):
        total = 0
        for batch in queryset:
            total += len(batch.create_default_semesters())
        self.message_user(request, f'Created {total} semester(s).')


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display  = ('__str__', 'batch', 'semester_number', 'academic_year', 'is_internship')
    list_filter   = ('batch__course', 'is_internship', 'semester_number')
    search_fields = ('batch__course__code', 'academic_year')


@admin.register(SubjectTemplate)
class SubjectTemplateAdmin(admin.ModelAdmin):
    list_display  = ('name', 'instance_count')
    search_fields = ('name',)

    def instance_count(self, obj):
        return obj.batch_instances.count()
    instance_count.short_description = 'Batch Instances'


class FacultyAllocationInline(admin.TabularInline):
    model  = FacultySubjectAllocation
    extra  = 1
    fields = ('faculty', 'role', 'is_active')


@admin.register(BatchSubject)
class BatchSubjectAdmin(admin.ModelAdmin):
    list_display    = ('subject_code_display', 'name', 'semester', 'credits', 'is_elective')
    list_filter     = ('semester__batch__course', 'semester__semester_number', 'is_elective')
    search_fields   = ('subject_code', 'subject_template__name')
    readonly_fields = ('subject_code',)
    inlines         = [FacultyAllocationInline]

    def subject_code_display(self, obj):
        return format_html(
            '<code style="background:#eef0f8;color:#1e1b4b;padding:2px 8px;border-radius:4px;">{}</code>',
            obj.subject_code
        )
    subject_code_display.short_description = 'Code'


@admin.register(FacultySubjectAllocation)
class FacultySubjectAllocationAdmin(admin.ModelAdmin):
    list_display  = ('faculty', 'batch_subject', 'role', 'academic_year_display', 'is_active', 'allocated_on')
    list_filter   = ('role', 'is_active', 'batch_subject__semester__batch__course')
    search_fields = ('faculty__username', 'faculty__first_name', 'batch_subject__subject_code', 'batch_subject__subject_template__name')

    def academic_year_display(self, obj):
        return obj.academic_year
    academic_year_display.short_description = 'Academic Year'


@admin.register(StudentBatch)
class StudentBatchAdmin(admin.ModelAdmin):
    list_display  = ('roll_number', 'student', 'batch', 'enrolled_on')
    list_filter   = ('batch__course',)
    search_fields = ('roll_number', 'student__username', 'student__first_name')
