"""
Management command: python manage.py seed_examify
Idempotently seeds courses, batches, semesters (Sem 7 & 10 internship),
dynamic batch subjects, rotated faculty allocations, demo users, and a live exam.
"""
from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.accounts.models import UserProfile
from apps.courses.models import (
    Course, Batch, Semester, SubjectTemplate,
    BatchSubject, StudentBatch, FacultySubjectAllocation
)
from apps.exams.models import Exam, Question, QuestionOption, FIBAnswer


class Command(BaseCommand):
    help = 'Seed Examify with realistic academic structure, demo users, and a live sample exam.'

    def handle(self, *args, **options):
        # 1. Courses
        courses_spec = [
            ('XW', 'Software Systems', '5-year Integrated M.Sc. Software Systems'),
            ('XD', 'Data Science', '5-year Integrated M.Sc. Data Science'),
            ('XT', 'Theoretical Computer Science', '5-year Integrated M.Sc. Theoretical CS'),
            ('XC', 'Cyber Security', '5-year Integrated M.Sc. Cyber Security'),
        ]
        courses = {}
        for code, name, desc in courses_spec:
            c, _ = Course.objects.get_or_create(
                code=code,
                defaults={'name': name, 'description': desc, 'duration_years': 5}
            )
            courses[code] = c

        # 2. Demo Users
        faculty_1, _ = UserProfile.objects.get_or_create(
            username='faculty_demo',
            defaults={
                'first_name': 'Priya', 'last_name': 'Raman',
                'email': 'priya.raman@examify.edu', 'role': 'faculty',
                'ai_validation_enabled': True,
            }
        )
        faculty_1.set_password('demo1234')
        faculty_1.save()

        faculty_2, _ = UserProfile.objects.get_or_create(
            username='faculty_asst',
            defaults={
                'first_name': 'Karthik', 'last_name': 'Menon',
                'email': 'karthik.menon@examify.edu', 'role': 'faculty',
                'ai_validation_enabled': True,
            }
        )
        faculty_2.set_password('demo1234')
        faculty_2.save()

        student_1, _ = UserProfile.objects.get_or_create(
            username='student_demo',
            defaults={
                'first_name': 'Aarav', 'last_name': 'Nair',
                'email': 'aarav.nair@examify.edu', 'role': 'student',
            }
        )
        student_1.set_password('demo1234')
        student_1.save()

        # 3. Batches (2022 & 2023 Software Systems + 2023 Data Science)
        batch_22xw, _ = Batch.objects.get_or_create(
            course=courses['XW'], batch_year=22,
            defaults={'start_date': date(2022, 8, 1), 'end_date': date(2027, 5, 31), 'is_active': True}
        )
        batch_23xw, _ = Batch.objects.get_or_create(
            course=courses['XW'], batch_year=23,
            defaults={'start_date': date(2023, 8, 1), 'end_date': date(2028, 5, 31), 'is_active': True}
        )
        batch_23xd, _ = Batch.objects.get_or_create(
            course=courses['XD'], batch_year=23,
            defaults={'start_date': date(2023, 8, 1), 'end_date': date(2028, 5, 31), 'is_active': True}
        )

        for b in (batch_22xw, batch_23xw, batch_23xd):
            b.create_default_semesters()

        # 4. Subject Templates
        templates = {}
        for name in [
            'C Programming',
            'Python Programming',
            'Object Oriented Programming',
            'Data Structures & Algorithms',
            'Database Management Systems',
            'Introduction to Machine Learning',
        ]:
            t, _ = SubjectTemplate.objects.get_or_create(name=name)
            templates[name] = t

        # 5. Dynamic BatchSubjects (demonstrating curriculum & syllabus evolution)
        sem_22xw_1 = Semester.objects.get(batch=batch_22xw, semester_number=1)
        sem_22xw_2 = Semester.objects.get(batch=batch_22xw, semester_number=2)
        sem_23xw_1 = Semester.objects.get(batch=batch_23xw, semester_number=1)
        sem_23xw_2 = Semester.objects.get(batch=batch_23xw, semester_number=2)
        sem_23xd_1 = Semester.objects.get(batch=batch_23xd, semester_number=1)

        # 22XW11 = C Programming (2022 curriculum) vs 23XW11 = Python Programming (2023 curriculum)
        bs_22xw11, _ = BatchSubject.objects.get_or_create(
            semester=sem_22xw_1, subject_index=1,
            defaults={'subject_template': templates['C Programming'], 'syllabus': 'Pointers, Structs, Memory Management (2022 Syllabus)', 'credits': 4}
        )
        bs_23xw11, _ = BatchSubject.objects.get_or_create(
            semester=sem_23xw_1, subject_index=1,
            defaults={'subject_template': templates['Python Programming'], 'syllabus': 'Python 3, OOP, Data Processing, Decorators (2023 Revised Syllabus)', 'credits': 4}
        )
        # 22XW21 = OOP (2022) vs 23XW21 = OOP (2023 updated syllabus & rotated faculty)
        bs_22xw21, _ = BatchSubject.objects.get_or_create(
            semester=sem_22xw_2, subject_index=1,
            defaults={'subject_template': templates['Object Oriented Programming'], 'syllabus': 'C++ Classes, Inheritance, Polymorphism (2022 Syllabus)', 'credits': 4}
        )
        bs_23xw21, _ = BatchSubject.objects.get_or_create(
            semester=sem_23xw_2, subject_index=1,
            defaults={'subject_template': templates['Object Oriented Programming'], 'syllabus': 'Java & Design Patterns, SOLID Principles (2023 Syllabus)', 'credits': 4}
        )
        bs_23xw12, _ = BatchSubject.objects.get_or_create(
            semester=sem_23xw_1, subject_index=2,
            defaults={'subject_template': templates['Database Management Systems'], 'syllabus': 'ER Modeling, 3NF/BCNF Normalization, SQL, Transactions', 'credits': 4}
        )
        bs_23xd11, _ = BatchSubject.objects.get_or_create(
            semester=sem_23xd_1, subject_index=1,
            defaults={'subject_template': templates['Introduction to Machine Learning'], 'syllabus': 'Supervised/Unsupervised Learning, Regression, Evaluation', 'credits': 4}
        )

        # 6. Faculty Allocations (showing rotation + primary/assistant roles)
        FacultySubjectAllocation.objects.get_or_create(
            faculty=faculty_1, batch_subject=bs_23xw11, defaults={'role': 'primary', 'is_active': True}
        )
        FacultySubjectAllocation.objects.get_or_create(
            faculty=faculty_2, batch_subject=bs_23xw11, defaults={'role': 'assistant', 'is_active': True}
        )
        FacultySubjectAllocation.objects.get_or_create(
            faculty=faculty_1, batch_subject=bs_23xw12, defaults={'role': 'primary', 'is_active': True}
        )
        FacultySubjectAllocation.objects.get_or_create(
            faculty=faculty_1, batch_subject=bs_22xw21, defaults={'role': 'primary', 'is_active': True}
        )
        FacultySubjectAllocation.objects.get_or_create(
            faculty=faculty_2, batch_subject=bs_23xw21, defaults={'role': 'primary', 'is_active': True}
        )
        FacultySubjectAllocation.objects.get_or_create(
            faculty=faculty_1, batch_subject=bs_23xd11, defaults={'role': 'primary', 'is_active': True}
        )

        # 7. Enroll Student Demo in 23XW
        StudentBatch.objects.get_or_create(
            student=student_1, batch=batch_23xw,
            defaults={'roll_number': '23XW001'}
        )

        # 8. Sample Live Exam for 23XW11
        now = timezone.now()
        exam, created = Exam.objects.get_or_create(
            title='Python & CS Fundamentals Mid-Semester',
            batch_subject=bs_23xw11,
            defaults={
                'created_by': faculty_1,
                'instructions': 'Answer all questions carefully. Fill-in-the-blank answers support smart semantic & typo-tolerant evaluation.',
                'duration_minutes': 30,
                'total_marks': 10,
                'pass_marks': 4,
                'status': 'published',
                'start_time': now - timedelta(hours=1),
                'end_time': now + timedelta(days=30),
                'shuffle_questions': True,
                'shuffle_options': True,
                'show_result_immediately': True,
            }
        )
        if created:
            q1 = Question.objects.create(
                exam=exam, order=1, marks=2, difficulty='easy', question_type='mcq',
                question_text='Which normal form eliminates transitive dependencies?',
                explanation='3NF eliminates transitive dependencies of non-key attributes on candidate keys.'
            )
            for idx, (txt, corr) in enumerate([
                ('First Normal Form (1NF)', False),
                ('Second Normal Form (2NF)', False),
                ('Third Normal Form (3NF)', True),
                ('Unnormalized Form', False),
            ]):
                QuestionOption.objects.create(question=q1, option_text=txt, is_correct=corr, order=idx)

            q2 = Question.objects.create(
                exam=exam, order=2, marks=2, difficulty='easy', question_type='tf',
                question_text='In Python, tuples are immutable sequences.',
                explanation='Tuples cannot be modified in place after creation.'
            )
            QuestionOption.objects.create(question=q2, option_text='True', is_correct=True, order=0)
            QuestionOption.objects.create(question=q2, option_text='False', is_correct=False, order=1)

            q3 = Question.objects.create(
                exam=exam, order=3, marks=2, difficulty='medium', question_type='fib',
                question_text='The subfield of AI that enables systems to learn patterns from data is called ____.',
                explanation='Machine Learning (ML) learns statistical patterns directly from data.'
            )
            FIBAnswer.objects.create(
                question=q3,
                correct_answer='Machine Learning',
                accepted_answers='ML|statistical learning',
                evaluation_mode='semantic',
                partial_credit=True,
                min_score_ratio=0.5,
            )

            q4 = Question.objects.create(
                exam=exam, order=4, marks=4, difficulty='hard', question_type='fib',
                question_text='Explain briefly why database normalization (3NF) is used in relational databases: ____',
                explanation='Normalization reduces data redundancy and prevents insertion, update, and deletion anomalies.'
            )
            FIBAnswer.objects.create(
                question=q4,
                correct_answer='Database normalization reduces data redundancy and prevents insertion, update, and deletion anomalies by organizing tables around functional dependencies.',
                accepted_answers='',
                evaluation_mode='semantic',
                partial_credit=True,
                min_score_ratio=0.45,
            )
            exam.recalculate_total_marks()

        self.stdout.write(self.style.SUCCESS(
            'Seeded Examify successfully! Demo logins: faculty_demo / demo1234, student_demo / demo1234'
        ))

