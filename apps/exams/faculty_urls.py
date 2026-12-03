from django.urls import path
from . import views

app_name = 'faculty'

urlpatterns = [
    path('dashboard/',                         views.faculty_dashboard,     name='dashboard'),
    path('exam/create/',                       views.create_exam,           name='create_exam'),
    path('exam/<int:exam_id>/edit/',           views.edit_exam,             name='edit_exam'),
    path('exam/<int:exam_id>/close/',          views.close_exam,            name='close_exam'),
    path('exam/<int:exam_id>/delete/',         views.delete_exam,           name='delete_exam'),
    path('exam/<int:exam_id>/questions/',      views.add_question,          name='add_question'),
    path('exam/<int:exam_id>/save-question/',  views.save_question,         name='save_question'),
    path('exam/<int:exam_id>/publish/',        views.publish_exam,          name='publish_exam'),
    path('exam/<int:exam_id>/results/',        views.exam_results_view,     name='exam_results'),
    path('exam/<int:exam_id>/',                views.add_question,          name='exam_detail'),
    path('attempt/<int:attempt_id>/',          views.faculty_attempt_detail, name='attempt_detail'),
    path('exams/',                             views.my_exams_view,         name='my_exams'),
    path('results/',                           views.results_overview_view, name='results_overview'),
    path('question-bank/',                     views.question_bank_view,    name='question_bank'),
    path('question/<int:question_id>/clone/',  views.clone_question,        name='clone_question'),
    path('question/<int:question_id>/delete/', views.delete_question,       name='delete_question'),
    path('validate-answer/',                   views.validate_answer_api,   name='validate_answer'),
    path('toggle-ai/',                         views.toggle_ai_validation,  name='toggle_ai_validation'),
]
