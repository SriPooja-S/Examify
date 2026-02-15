### Examify

**Examify** is a Django-based digital examination and grading system. It provides a seamless interface for students to take objective-based exams while allowing administrators and teachers to manage the question bank and results through a centralized portal.

---

##  Key Features

* **Student Dashboard**: A central hub where students can view available subjects, track their progress, and start new exams.
* **Django Admin Integration**: Teachers and admins manage the entire platform—users, subjects, and questions—directly through the built-in Django administrative interface.
* **Automated Grading**: The system instantly calculates scores upon submission and generates a marksheet for the student.
* **Subject Categories**: Organize questions by subjects (e.g., Python, Java, DBMS) for structured and categorized testing.
* **Clean UI**: A simple, intuitive interface built with **Bootstrap** to ensure a smooth user experience across devices.

---

##  Tech Stack

* **Backend**: Python, Django
* **Frontend**: HTML5, CSS, JavaScript
* **Database**: MySQL

---

##  Usage Guide

### For Teachers & Admins

1. Access the management portal by navigating to the `/admin` route.
2. Log in with a **Superuser** account.
3. Use the interface to add new **Subjects** and **Questions** (including multiple-choice options and correct answers).
4. Monitor student registrations and review final exam results.

### For Students

1. Register or Log in to the main **Examify** portal.
2. Browse the dashboard to select the desired subject.
3. Complete the multiple-choice questions at your own pace.
4. Submit the exam to view your total score and marksheet immediately.

---

##  Setup & Installation

1. **Clone the repository:**
```bash
git clone https://github.com/SriPooja-S/Examify.git
cd Examify

```


2. **Initialize the Database:**
```bash
python manage.py makemigrations
python manage.py migrate

```


3. **Create an Admin (Teacher) Account:**
```bash
python manage.py createsuperuser

```


4. **Run the Server:**
```bash
python manage.py runserver

```



---
