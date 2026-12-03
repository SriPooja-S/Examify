"""
Examify - Django Forms for Exam Creation & Publishing
"""
from datetime import datetime
from django import forms
from django.utils import timezone
from apps.exams.models import Exam


class ExamForm(forms.ModelForm):
    duration = forms.IntegerField(min_value=5, max_value=300, initial=60, required=False)

    class Meta:
        model = Exam
        fields = [
            'title', 'batch_subject', 'instructions',
            'duration_minutes', 'pass_marks',
            'shuffle_questions', 'shuffle_options', 'show_result_immediately',
        ]

    def __init__(self, *args, allocated_subjects=None, **kwargs):
        super().__init__(*args, **kwargs)
        if allocated_subjects is not None:
            self.fields['batch_subject'].queryset = allocated_subjects
        # Support existing template field name 'duration' alongside 'duration_minutes'
        self.fields['duration_minutes'].required = False

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('duration_minutes'):
            cleaned['duration_minutes'] = cleaned.get('duration') or 60
        if cleaned['duration_minutes'] < 5 or cleaned['duration_minutes'] > 300:
            self.add_error('duration_minutes', 'Duration must be between 5 and 300 minutes.')
        return cleaned


class PublishExamForm(forms.Form):
    start_time = forms.CharField(required=True)
    end_time   = forms.CharField(required=True)

    def _parse_dt(self, raw: str):
        dt = datetime.fromisoformat(raw.strip())
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt

    def clean_start_time(self):
        try:
            return self._parse_dt(self.cleaned_data['start_time'])
        except (ValueError, TypeError):
            raise forms.ValidationError('Invalid start date/time format.')

    def clean_end_time(self):
        try:
            return self._parse_dt(self.cleaned_data['end_time'])
        except (ValueError, TypeError):
            raise forms.ValidationError('Invalid end date/time format.')

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_time')
        end = cleaned.get('end_time')
        if start and end and end <= start:
            raise forms.ValidationError('End time must be after start time.')
        return cleaned
