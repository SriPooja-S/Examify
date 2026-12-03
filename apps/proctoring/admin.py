from django.contrib import admin
from .models import ProctoringEvent


@admin.register(ProctoringEvent)
class ProctoringEventAdmin(admin.ModelAdmin):
    list_display    = ('attempt', 'event_type', 'severity', 'created_at')
    list_filter     = ('event_type', 'severity')
    search_fields   = ('attempt__student__username', 'attempt__exam__title', 'details')
    readonly_fields = ('created_at',)
