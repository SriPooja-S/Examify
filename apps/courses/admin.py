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
    fields = ('semester_number', 'academic_year', 'start_date', 'end_date')

@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display  = ('__str__', 'course', 'batch_year', 'is_active', 'student_count')
    list_filter   = ('course', 'is_active')
    inlines       = [SemesterInline]
    def student_count(self, obj):
        return obj.students.count()
    student_count.short_description = 'Students'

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
    fields = ('faculty', 'role', 'academic_year')

@admin.register(BatchSubject)
class BatchSubjectAdmin(admin.ModelAdmin):
    list_display  = ('subject_code_display', 'name', 'semester', 'credits', 'is_elective')
    list_filter   = ('semester__batch__course', 'is_elective')
    search_fields = ('subject_template__name',)
    inlines       = [FacultyAllocationInline]
    def subject_code_display(self, obj):
        return format_html('<code style="background:#eef0f8;padding:2px 8px;border-radius:4px;">{}</code>', obj.subject_code)
    subject_code_display.short_description = 'Code'

@admin.register(StudentBatch)
class StudentBatchAdmin(admin.ModelAdmin):
    list_display  = ('roll_number', 'student', 'batch', 'enrolled_on')
    list_filter   = ('batch__course',)
    search_fields = ('roll_number', 'student__username', 'student__first_name')
