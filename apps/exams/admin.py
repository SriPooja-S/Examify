from django.contrib import admin
from django.utils.html import format_html
from .models import Exam, Question, QuestionOption, ExamAttempt

class QuestionInline(admin.TabularInline):
    model  = Question
    extra  = 0
    fields = ('question_text', 'question_type', 'marks', 'difficulty', 'ai_warning_shown')
    readonly_fields = ('ai_warning_shown',)

@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display  = ('title', 'batch_subject_code', 'created_by', 'status', 'question_count_display', 'start_time', 'end_time')
    list_filter   = ('status', 'batch_subject__semester__batch__course')
    search_fields = ('title', 'created_by__username')
    inlines       = [QuestionInline]
    readonly_fields = ('created_at', 'updated_at')
    actions = ['publish_exams', 'close_exams']

    def batch_subject_code(self, obj):
        return format_html('<code>{}</code>', obj.batch_subject.subject_code)
    batch_subject_code.short_description = 'Subject'

    def question_count_display(self, obj):
        return obj.questions.count()
    question_count_display.short_description = 'Qs'

    @admin.action(description='Publish selected exams')
    def publish_exams(self, request, queryset):
        updated = queryset.filter(status='draft').update(status='published')
        self.message_user(request, f'{updated} exams published.')

class QuestionOptionInline(admin.TabularInline):
    model  = QuestionOption
    extra  = 0
    fields = ('option_text', 'is_correct', 'order')

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display  = ('truncated_text', 'exam', 'question_type', 'marks', 'difficulty')
    list_filter   = ('question_type', 'difficulty')
    inlines       = [QuestionOptionInline]
    def truncated_text(self, obj):
        return obj.question_text[:70] + ('…' if len(obj.question_text) > 70 else '')

@admin.register(ExamAttempt)
class ExamAttemptAdmin(admin.ModelAdmin):
    list_display  = ('student', 'exam', 'status', 'start_time', 'tab_switch_count')
    list_filter   = ('status',)
    readonly_fields = ('start_time',)
