from django.contrib import admin
from .models import ExamResult

@admin.register(ExamResult)
class ExamResultAdmin(admin.ModelAdmin):
    list_display  = ('student_name', 'exam_title', 'obtained_marks', 'total_marks', 'percentage', 'grade', 'is_passed')
    list_filter   = ('is_passed', 'grade')
    search_fields = ('attempt__student__username', 'attempt__exam__title')

    def student_name(self, obj):
        return obj.attempt.student.get_full_name()
    student_name.short_description = 'Student'

    def exam_title(self, obj):
        return obj.attempt.exam.title
    exam_title.short_description = 'Exam'