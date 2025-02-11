

from django.db import IntegrityError
from django.shortcuts import render, redirect
from .models import Course, Student, signindetails, Subject, Test, Question, TestResult
from django.contrib import messages
'''
def login_view(request):
    if request.method == "POST":
        # Retrieve form data
        roll_no = request.POST.get('roll_no')
        password = request.POST.get('password')

        # Log input for debugging
        print(f"Roll No: '{roll_no}', Password: '{password}'")  # Debug output

        # Check if roll_no and password are provided
        if not all([roll_no, password]):
            messages.error(request, 'Form data is incomplete. Please fill all fields.')
            return render(request, 'score/newpage.html')

        # Attempt to retrieve sign-in details
        sign_in_details = signindetails.objects.filter(roll_no=roll_no).first()

        if sign_in_details:
            # If sign-in details exist, check if the password matches
            if sign_in_details.password == password:  # Check password
                # Store roll_no in the session for future use
                request.session['student_roll_no'] = roll_no
                return redirect('score:select_subject')  # Successful login
                # return render(request, 'score/sub.html')
            else:
                messages.error(request, 'Invalid password. Please try again.')
        else:
            messages.error(request, 'Invalid roll number. Please try again.')

    return render(request, 'score/newpage.html')


'''
def index(request):
    if request.method == "POST":
        name = request.POST.get('name')
        gender = request.POST.get('gender')
        email = request.POST.get('email')
        course_name = request.POST.get('course')
        roll_no = request.POST.get('roll_no')
        password=request.POST.get('password')

        if not all([name, gender, email, course_name, roll_no]):
            return render(request, 'score/index.html', {'error': 'Form data is incomplete. Please fill all fields.'})

        course_mapping = {
            'SS': '23PW',
            'TCS': '23PT',
            'CS': '23PC',
            'DS': '23PD',
        }

        course_code = course_mapping.get(course_name)

        if course_code:
            try:
                course = Course.objects.get(course_code=course_code)
                student = Student(
                    name=name,
                    gender=gender,
                    email=email,
                    course=course,
                    roll_no=roll_no
                )
                student.save()
            
                details= signindetails(
                    roll_no=student,
                    password=password
                )
                # details.full_clear()
                details.save()
                

                request.session['course_code'] = course_code
                request.session['student_roll_no'] = student.roll_no
                
                return redirect('score:select_subject')

            except Course.DoesNotExist:
                return render(request, 'score/index.html', {'error': 'Invalid course selected.'})

        else:
            return render(request, 'score/index.html', {'error': 'Invalid course name selected.'})

    return render(request, 'score/index.html')


def select_subject(request):
    course_code = request.session.get('course_code')

    if not course_code:
        return redirect('score:index') 
    
    subjects = Subject.objects.filter(course_code__course_code=course_code)

    if request.method == "POST":
        selected_subject = request.POST.get('subject')
        return redirect('score:question_view', sub_id=selected_subject)

    return render(request, 'score/sub.html', {'subjects': subjects, 'success_message': "Sign up successful!"})

def take_test(request, test_code):
    try:
        test = Test.objects.get(test_code=test_code)
        questions = Question.objects.filter(test_code=test)
        sub_id = test.sub_id.sub_id
        request.session['sub_id'] = sub_id  # Store sub_id in session
    except Test.DoesNotExist:
        return redirect('score:select_subject')

    student_roll_no = request.session.get('student_roll_no')
    if not student_roll_no:
        return redirect('score:index')

    student = Student.objects.get(roll_no=student_roll_no)

    existing_test_result = TestResult.objects.filter(roll_no=student, test_code=test).first()
    if existing_test_result:
        return render(request, 'score/result.html', {
            'score': existing_test_result.score,
            'total_questions': len(questions),
            'sub_id': sub_id,
            'message': 'You have already completed this test. Here is your result.'
        })
    
    if request.method == "POST":
        score = 0
        for question in questions:
            user_answer = request.POST.get(f'question_{question.ques_id}')
            if user_answer == question.crt_ans:
                score += 1

        # Create a new TestResult instance
        TestResult.objects.create(roll_no=student, test_code=test, score=score)

        # Increment the number of tests taken
        student.no_of_tests_taken += 1
        student.save()  # Save the updated student instance

        return render(request, 'score/result.html', {
            'score': score,
            'total_questions': len(questions),
            'sub_id': sub_id
        })

    return render(request, 'score/ques.html', {
        'test': test,
        'questions': questions,
        'sub_id': sub_id
    })




 
def question_view(request, sub_id):
    tests = Test.objects.filter(sub_id=sub_id)

    if request.method == "POST":
        selected_test = request.POST.get('test_code')
        if selected_test:
            return redirect('score:take_test', test_code=selected_test)

    return render(request, 'score/question_selection.html', {'tests': tests})

