from django.contrib import admin
from django.utils.html import format_html
from .models import Exam, Question, QuestionOption, FIBAnswer, ExamAttempt, StudentAnswer


class QuestionInline(admin.TabularInline):
    model           = Question
    extra           = 0
    fields          = ('question_text', 'question_type', 'marks', 'difficulty', 'ai_warning_shown', 'faculty_overrode_ai')
    readonly_fields = ('ai_warning_shown', 'faculty_overrode_ai')


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display    = ('title', 'batch_subject_code', 'created_by', 'status', 'effective_status_display', 'total_marks', 'question_count_display', 'start_time', 'end_time')
    list_filter     = ('status', 'batch_subject__semester__batch__course')
    search_fields   = ('title', 'created_by__username', 'batch_subject__subject_code')
    inlines         = [QuestionInline]
    readonly_fields = ('created_at', 'updated_at')
    actions         = ['publish_exams', 'close_exams']

    def batch_subject_code(self, obj):
        return format_html('<code>{}</code>', obj.batch_subject.subject_code)
    batch_subject_code.short_description = 'Subject'

    def question_count_display(self, obj):
        return obj.questions.count()
    question_count_display.short_description = 'Qs'

    def effective_status_display(self, obj):
        return obj.effective_status_display
    effective_status_display.short_description = 'Live Status'

    @admin.action(description='Publish selected draft exams')
    def publish_exams(self, request, queryset):
        updated = queryset.filter(status='draft').update(status='published')
        self.message_user(request, f'{updated} exam(s) published.')

    @admin.action(description='Close selected exams')
    def close_exams(self, request, queryset):
        updated = queryset.exclude(status='closed').update(status='closed')
        self.message_user(request, f'{updated} exam(s) closed.')


class QuestionOptionInline(admin.TabularInline):
    model  = QuestionOption
    extra  = 0
    fields = ('option_text', 'is_correct', 'order')


class FIBAnswerInline(admin.StackedInline):
    model  = FIBAnswer
    extra  = 0
    fields = ('correct_answer', 'accepted_answers', 'evaluation_mode', 'partial_credit', 'min_score_ratio')


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display  = ('truncated_text', 'exam', 'question_type', 'marks', 'difficulty', 'ai_warning_shown')
    list_filter   = ('question_type', 'difficulty', 'ai_warning_shown')
    search_fields = ('question_text', 'exam__title')
    inlines       = [QuestionOptionInline, FIBAnswerInline]

    def truncated_text(self, obj):
        return obj.question_text[:70] + ('…' if len(obj.question_text) > 70 else '')
    truncated_text.short_description = 'Question'


@admin.register(FIBAnswer)
class FIBAnswerAdmin(admin.ModelAdmin):
    list_display  = ('question', 'correct_answer', 'evaluation_mode', 'partial_credit', 'min_score_ratio')
    list_filter   = ('evaluation_mode', 'partial_credit')
    search_fields = ('correct_answer', 'accepted_answers')


@admin.register(ExamAttempt)
class ExamAttemptAdmin(admin.ModelAdmin):
    list_display    = ('student', 'exam', 'status', 'start_time', 'submit_time', 'tab_switch_count', 'is_proctoring_flagged')
    list_filter     = ('status', 'is_proctoring_flagged')
    search_fields   = ('student__username', 'exam__title')
    readonly_fields = ('start_time',)


@admin.register(StudentAnswer)
class StudentAnswerAdmin(admin.ModelAdmin):
    list_display  = ('attempt', 'question', 'is_correct', 'score_awarded', 'ai_similarity_score', 'is_ai_evaluated')
    list_filter   = ('is_correct', 'is_ai_evaluated')
    search_fields = ('attempt__student__username', 'text_answer')
