from django.db import models
from django.core.validators import MinLengthValidator


class Course(models.Model):
    COURSE = [
        ("SS", "Software Systems"),
        ("TCS", "Theoretical Computer Science"),
        ("CS", "Cyber Security"),
        ("DS", "Data Science"),
    ]
    course_name = models.CharField(max_length=4, choices=COURSE)
    course_code = models.CharField(max_length=10, primary_key=True)

    def __str__(self):
        return f"{self.course_code}: {self.course_name}"



class Student(models.Model):
    name = models.CharField(max_length=40)

    GENDER = [
        ("F", "Female"),
        ("M", "Male"),
        ("O", "Others"),
    ]
    gender = models.CharField(max_length=1, choices=GENDER)

    email = models.EmailField(unique=True)
    
    # Link each student to a single course
    course = models.ForeignKey(Course, on_delete=models.CASCADE)

    roll_no = models.CharField(max_length=7, primary_key=True)

    no_of_tests_taken = models.IntegerField(default=0)
    def __str__(self):
        return f"{self.name} ({self.roll_no})"
        

class signindetails(models.Model):
    roll_no=models.ForeignKey(Student, on_delete=models.CASCADE)
    #roll_no=models.CharField(max_length=50,unique=True,validators=[RegexValidator(regex=r'^\w+$',message="Username must contain only numbers and letters")])
    password=models.CharField(max_length=18,validators=[MinLengthValidator(6,"passowrd must contain atleast 6 charecters")])

    class Meta:
        db_table = 'login_details'  # Rename table to login_details

    def __str__(self):
        return f"SignIn Details for {self.roll_no.roll_no}"

class Subject(models.Model):
    sub_name=models.CharField(max_length=50)
    sub_id=models.CharField(max_length=7,primary_key=True)
    course_code=models.ForeignKey(Course,on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.sub_name} ({self.sub_id})"

class Test(models.Model):
    test_code = models.CharField(max_length=10, primary_key=True)
    test_name = models.CharField(max_length=100)
    sub_id = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='tests')
    def __str__(self):
        return f"{self.test_name} ({self.test_code})"


class TestResult(models.Model):
    roll_no = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='test_results')
    test_code = models.ForeignKey(Test, on_delete=models.CASCADE, related_name='test_results')
    score = models.IntegerField()  # Score achieved in the test

    # Remove the auto-generated id and make roll_no and test_code a composite primary key
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['roll_no', 'test_code'], name='unique_student_test')
        ]

    def __str__(self):
        return f"Test Result for {self.roll_no.roll_no} in {self.test_code.test_name}: {self.score}"


class Question(models.Model):
    ques_id = models.AutoField(primary_key=True)
    ques_text = models.TextField()
    option1 = models.CharField(max_length=100)
    option2 = models.CharField(max_length=100)
    option3 = models.CharField(max_length=100)
    crt_ans = models.CharField(max_length=100)
    test_code = models.ForeignKey(Test, on_delete=models.CASCADE, related_name='questions')

    def __str__(self):
        return self.ques_text