
from django.contrib import admin
from .models import Course, Student,Subject,Test,TestResult,Question,signindetails

@admin.register(signindetails)
class signindetailsAdmin(admin.ModelAdmin):
    list_display = ('roll_no', 'password')
    search_fields = ('roll_no', 'password')

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('course_code', 'course_name')
    search_fields = ('course_code', 'course_name')

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('name', 'roll_no', 'course', 'email', 'gender')
    search_fields = ('name', 'roll_no', 'email')

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display=('sub_name','sub_id','course_code')
    search_fields=('sub_name','sub_id','course_code')

@admin.register(Test)
class TestAdmin(admin.ModelAdmin):
    list_display = ('test_name', 'test_code','sub_id')
    search_fields = ('test_name', 'test_code')

@admin.register(TestResult)
class TestResultAdmin(admin.ModelAdmin):
    list_display = ('id','roll_no', 'test_code', 'score')
    search_fields=('id','test_code__test_name','score','roll_no')

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('ques_id','test_code', 'ques_text', 'crt_ans', 'option1', 'option2', 'option3')
    search_fields = ('test_code__test_name', 'ques_text','ques_id')