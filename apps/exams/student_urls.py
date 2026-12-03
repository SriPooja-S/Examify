from django.urls import path
from . import views

app_name = 'student'

urlpatterns = [
    path('dashboard/',                              views.student_dashboard,       name='dashboard'),
    path('exams/',                                  views.student_available_exams, name='available_exams'),
    path('results/',                                views.student_my_results,      name='my_results'),
    path('progress/',                               views.student_progress,        name='progress'),
    path('exam/<int:exam_id>/start/',               views.start_exam,              name='start_exam'),
    path('attempt/<int:attempt_id>/',               views.take_exam,               name='take_exam'),
    path('attempt/<int:attempt_id>/submit/',        views.submit_exam,             name='submit_exam'),
    path('attempt/<int:attempt_id>/proctor-event/', views.log_proctor_event,       name='log_proctor_event'),
    path('result/<int:attempt_id>/',                views.view_result,             name='view_result'),
]
