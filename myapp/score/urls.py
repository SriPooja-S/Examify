from django.urls import path
from .import views

app_name = 'score'

urlpatterns = [
    # path("", views.login_view, name="login_view"),
    path("", views.index, name="index"),
    path('select_subject/', views.select_subject, name='select_subject'),
    path('questions/<str:sub_id>/', views.question_view, name='question_view'),
    path('take_test/<str:test_code>/', views.take_test, name='take_test'),
    path('ques_select/', views.question_view, name='ques_select'),
    # path('question_selection/', views.question_view, name='question_view'), 
]
