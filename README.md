#  Examify — Online Examination Platform

<div align="center">


**A production-grade, AI-powered digital examination system for academic institutions.**
Built with Django · MySQL · Bootstrap · Vanilla JS

[Features](#-features) · [Architecture](#-system-architecture) · [Database Schema](#-database-schema--er-diagram) · [Setup](#-setup-instructions) · [AI Features](#-ai-powered-features)

</div>

---

##  Project Overview

**Examify** is a full-featured online examination platform designed for academic institutions running multi-course, multi-batch programmes. It models real academic structures, adds AI-powered answer validation for faculty, smart semantic evaluation for students' subjective answers, built-in proctoring, and a modern professional UI.

### Key Upgrades from Original
| Feature | Original | Upgraded |
|---|---|---|
| Question Types | MCQ only | MCQ + True/False + Fill-in-the-Blank |
| Answer Evaluation | Exact match | Semantic AI, fuzzy, partial credit |
| Faculty Interface | Django Admin only | Dedicated faculty dashboard |
| AI Features | None | Answer validation + Smart FIB evaluator |
| Database Design | Flat/unnormalized | 3NF/BCNF normalized schema |
| Academic Structure | Subject-only | Course → Batch → Semester → Subject |
| Proctoring | None | Tab-switch detection + flag system |
| UI | Basic Bootstrap | Modern design system, dark mode |

---

##  Refined Problem Statement

Traditional online examination tools suffer from three core problems:

1. **Rigid question types** — only MCQ supported, leaving subjective knowledge untested  
2. **Brittle evaluation** — string-exact matching marks "machine learning" wrong when answer is "ML"  
3. **No academic structure** — cannot model the reality of batches, semester-wise subjects, and faculty rotations

Examify solves all three: faculty create richly-typed exams with AI validation; students are evaluated semantically; the data model mirrors real university academic structures down to the batch-year subject code (`23XD11`).

---

##  Features

### For Faculty
-  Secure login with dedicated faculty dashboard
-  Create exams with **MCQ**, **True/False**, and **Fill-in-the-Blank** questions
-  **Real-time AI answer validation** — flags suspicious/incorrect answers as you type
-  Toggle AI validation on/off from settings
-  View all student results per exam with score breakdowns
-  Publish exams with scheduled start/end times
-  Shuffle questions and options for academic integrity

### For Students
-  Clean exam-taking interface with countdown timer
-  Question navigator panel with answered/unanswered tracking
-  **Smart FIB evaluation** — handles spelling mistakes, synonyms, case insensitivity, partial credit
-  Instant results with grade, per-question breakdown, and AI feedback on FIB answers
-  Result history with progress tracking

### For Administrators
- Full Django admin panel for managing courses, batches, faculty allocations
- Subject code auto-generation (`{year}{course_code}{sem}{index}`)
- Proctoring flag review system

---

##  System Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                         EXAMIFY SYSTEM                               │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────────┐  │
│  │   FACULTY   │    │   STUDENT   │    │     ADMIN               │  │
│  │  Dashboard  │    │  Dashboard  │    │  (Django Admin Panel)   │  │
│  └──────┬──────┘    └──────┬──────┘    └──────────┬──────────────┘  │
│         │                 │                       │                  │
│  ┌──────▼─────────────────▼───────────────────────▼──────────────┐  │
│  │                   Django Views Layer                           │  │
│  │     faculty/views.py  │  student/views.py  │  admin.py         │  │
│  └──────────────────────┬────────────────────────────────────────┘  │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────────────────┐  │
│  │                   Business Logic / Services                    │  │
│  │  ┌─────────────────────┐    ┌──────────────────────────────┐  │  │
│  │  │   AnswerValidator   │    │       FIBEvaluator           │  │  │
│  │  │  (Faculty AI Alerts)│    │  (Student Smart Grading)     │  │  │
│  │  │                     │    │                              │  │  │
│  │  │  • T/F negation check│    │  • Exact match              │  │  │
│  │  │  • MCQ semantic check│    │  • Fuzzy / Levenshtein      │  │  │
│  │  │  • FIB blank check   │    │  • Synonym detection        │  │  │
│  │  │  • Confidence score  │    │  • Semantic word overlap    │  │  │
│  │  └─────────────────────┘    │  • Partial credit scoring   │  │  │
│  │                             └──────────────────────────────┘  │  │
│  └──────────────────────┬────────────────────────────────────────┘  │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────────────────┐  │
│  │                      Django ORM / Models                       │  │
│  │  courses/   │   exams/   │   results/   │   accounts/          │  │
│  └──────────────────────┬────────────────────────────────────────┘  │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────────────────┐  │
│  │                    MySQL 8.0 Database                          │  │
│  │  (utf8mb4 charset, STRICT_TRANS_TABLES mode)                   │  │
│  └────────────────────────────────────────────────────────────────┘  │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

---

##  Database Schema & ER Diagram

### Tables Overview

```
user_profiles          ← Extended Django AbstractUser (faculty + students)
courses                ← Degree programmes (XW, XD, XT, XC)
batches                ← Year cohort of a course (e.g., 2023 batch of DS)
student_batch          ← M-M: Students ↔ Batches (with roll number)
semesters              ← Semester 1–10 per batch
subject_templates      ← Reusable subject definitions
batch_subjects         ← Subject as it appears in a specific semester/batch
faculty_subject_allocs ← M-M with role: Faculty ↔ BatchSubjects
exams                  ← An exam for a BatchSubject
questions              ← Questions within an exam (MCQ/TF/FIB)
question_options       ← Answer choices for MCQ/TF
fib_answers            ← Correct answer config for FIB questions
exam_attempts          ← One attempt record per student per exam
student_answers        ← Each question's response in an attempt
exam_results           ← Aggregated score record after submission
```

### Normalized ER Diagram (text representation)

```
COURSE ──< BATCH ──< SEMESTER ──< BATCH_SUBJECT
                                       │
                    SUBJECT_TEMPLATE >─┘
                                       │
                    FACULTY ──────────>┘ (via FACULTY_SUBJECT_ALLOC, role: primary/assistant)

STUDENT >──── STUDENT_BATCH ────< BATCH

BATCH_SUBJECT ──< EXAM ──< QUESTION ──< QUESTION_OPTION
                                  └──── FIB_ANSWER

EXAM ──< EXAM_ATTEMPT ──< STUDENT_ANSWER
              └────────── EXAM_RESULT
```

### Key Design Decisions (Normalization)

| Decision | Rationale |
|---|---|
| `SubjectTemplate` + `BatchSubject` separated | Syllabus evolves per batch — storing syllabus in `BatchSubject` prevents update anomalies (3NF) |
| `FacultySubjectAllocation` with `role` | Multiple faculty per subject (primary + assistant) modeled correctly as M-M with attribute |
| `FIBAnswer` as separate table | One-to-one with `Question` — avoids NULLs in the main questions table (BCNF) |
| `ExamResult` separate from `ExamAttempt` | Aggregated result is a derived entity — keeping it separate allows re-computation |
| `StudentAnswer.score_awarded` as Float | AI partial credit for FIB returns 0.0–1.0 × marks |

### Subject Code Logic
```
Subject Code = {batch_year:02d}{course_code}{semester_number}{subject_index}

Example: 23XD11
  23  → Batch year 2023
  XD  → Data Science (course code)
  1   → Semester 1
  1   → Subject index 1 (out of 5 per semester)

Course Codes:
  XW = Software Systems
  XD = Data Science
  XT = Theoretical Computer Science (TCS)
  XC = Cyber Security
```

---

##  Class Diagram

```
UserProfile (AbstractUser)
  + role: str          [faculty|student|admin]
  + ai_validation_enabled: bool
  + is_faculty: @property
  + is_student: @property

Course
  + name, code (XW/XD/XT/XC), duration_years

Batch → Course (M-1)
  + batch_year, is_active
  ○ batches: Semester[]

Semester → Batch (M-1)
  + semester_number (1..10), academic_year
  ○ subjects: BatchSubject[]

BatchSubject → Semester, SubjectTemplate (M-1 each)
  + subject_index, syllabus, credits
  + subject_code(): @property  ← auto-generates code

FacultySubjectAllocation → UserProfile, BatchSubject (M-M with attr)
  + role: [primary|assistant], academic_year

Exam → BatchSubject, UserProfile (M-1 each)
  + status: [draft|published|active|closed]
  + is_live: @property

Question → Exam (M-1)
  + question_type: [mcq|tf|fib]
  + ai_warning_shown, faculty_overrode_ai

QuestionOption → Question (M-1)   ← for MCQ & TF
FIBAnswer → Question (1-1)        ← for FIB only
  + evaluation_mode: [exact|fuzzy|semantic]
  + accepted_answers: pipe-separated variants

ExamAttempt → UserProfile, Exam (M-1 each; unique together)
  + status, tab_switch_count, is_proctoring_flagged

StudentAnswer → ExamAttempt, Question (M-1 each)
  + selected_option, text_answer
  + score_awarded, ai_similarity_score, ai_feedback

ExamResult → ExamAttempt (1-1)
  + obtained_marks, percentage, grade, is_passed
  + mcq_score, fib_score, tf_score
  + compute_grade(percentage): @staticmethod

─── AI Services ──────────────────────────────────
AnswerValidator
  + validate(question, answer, type) → {is_suspicious, confidence, message}
  - _validate_true_false()
  - _validate_mcq()
  - _validate_fib()

FIBEvaluator
  + evaluate(student_answer, fib_answer_obj) → (score_ratio, feedback)
  - _normalize(text)
  - _fuzzy_score(a, b)
  - _semantic_score(student, correct)
  - _check_synonym(student, correct)
```

---

##  AI-Powered Features

### 1. Faculty Answer Validation (Real-Time)

When a faculty member types a question and marks an answer, the system sends an async request to `/faculty/validate-answer/` after a 900ms debounce. The `AnswerValidator` class analyzes:

- **True/False**: Detects negation words in question; warns if "True" is selected for a negated question
- **MCQ**: Flags if answer text too closely mirrors the question (likely a distractor), or if definition-type questions have very short answers
- **FIB**: Checks for blank placeholder (`___`) in question, warns if answer is suspiciously long

If suspicious, a warning box slides in:
```
 AI Validation Alert
"The question contains negation words. Please verify that 'True' is the intended correct answer."
[Proceed Anyway]  [Review Answer]
```

Faculty can **proceed** (overrides and saves `faculty_overrode_ai=True`) or **review**. They can disable the system entirely from settings.

### 2. Student FIB Smart Evaluation

The `FIBEvaluator` uses a multi-level strategy:

```
Level 1: Exact match (after normalization)         → 1.00
Level 2: Known synonym match (built-in map)        → 0.95
Level 3: All key words present                     → 0.90
Level 4: 75%+ key word overlap                     → 0.75
Level 5: Fuzzy sequence ratio ≥ 0.85               → ~0.80
Level 6: Partial word overlap (50-75%)             → 0.50-0.70
Level 7: Fuzzy fallback                            → scaled
```

**Example:**
- Correct answer: `"Machine Learning"`
- Student types: `"machine learing"` → fuzzy score ~0.94 → **~0.85 score ratio** → partial credit awarded
- Student types: `"ML"` → synonym match → **0.95 score ratio**
- Student types: `"Deep Neural Networks"` → low overlap → **0.0**

---

##  AI Proctoring

The exam-taking page includes lightweight client-side proctoring:

| Feature | Implementation |
|---|---|
| **Tab switch detection** | `document.addEventListener('visibilitychange')` — counts switches, shows warning toast |
| **Right-click disabled** | `contextmenu` event prevented |
| **Copy/paste disabled** | `Ctrl+C/V/X/A` intercepted during exam |
| **Tab switch count tracked** | Sent with submission to `ExamAttempt.tab_switch_count` |
| **Auto-submit on timeout** | Timer hits 0 → auto-submits via same endpoint |
| **Visual indicator** | Colored top bar: green (ok) → orange (warning) → red (flagged) |

> **For full face detection proctoring** (future enhancement), integrate a JS library such as [face-api.js](https://github.com/justadudewhohacks/face-api.js) into the `take_exam.html` template — the backend `ExamAttempt.face_away_count` field is already present.

---

##  Setup Instructions

### Prerequisites
- Python 3.10+
- MySQL 8.0+
- pip

### 1. Clone & Navigate
```bash
git clone https://github.com/SriPooja-S/Examify.git
cd Examify
```

### 2. Create Virtual Environment
```bash
python -m venv env
# Windows:
env\Scripts\activate
# macOS/Linux:
source env/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure MySQL Database
```sql
-- Run in MySQL shell:
CREATE DATABASE examify_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'examify_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON examify_db.* TO 'examify_user'@'localhost';
FLUSH PRIVILEGES;
```

### 5. Configure Environment Variables
Create a `.env` file in the project root:
```env
DJANGO_SECRET_KEY=your-very-long-random-secret-key-here
DEBUG=True
DB_NAME=examify_db
DB_USER=examify_user
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=3306
ALLOWED_HOSTS=localhost,127.0.0.1
```

### 6. Run Migrations
```bash
python manage.py makemigrations accounts courses exams results proctoring
python manage.py migrate
```

### 7. Create Superuser (Admin)
```bash
python manage.py createsuperuser
```

### 8. Load Sample Data (Optional)
```bash
python manage.py loaddata fixtures/sample_data.json
```

### 9. Collect Static Files
```bash
python manage.py collectstatic
```

### 10. Run the Development Server
```bash
python manage.py runserver
```

Visit: **http://127.0.0.1:8000**

---

## ▶ How to Run the Project

### Quick Start Flow

#### Admin Setup
1. Log into `/admin/` with superuser credentials
2. Create a **Course** (e.g., "Data Science", code: `XD`)
3. Create a **Batch** (e.g., batch_year: `23`, course: Data Science)
4. Add **Semesters** (1–10) to the batch
5. Create **SubjectTemplates** (e.g., "Data Structures")
6. Create **BatchSubjects** linking templates to semesters
7. Create **UserProfiles** for faculty (role: faculty) and students (role: student)
8. Create **FacultySubjectAllocations** assigning faculty to subjects
9. Enroll students via **StudentBatch** records

#### Faculty Flow
1. Log in → **Faculty Dashboard**
2. Click **Create Exam** → select your subject, set title/duration/marks
3. On the **Question Builder** page:
   - Switch between MCQ / True/False / Fill-in-the-Blank tabs
   - Enter questions and answers — AI validation activates automatically
   - If a warning appears, review or override and proceed
4. Click **Publish Exam** → set start and end time
5. Students can now take the exam

#### Student Flow
1. Log in → **Student Dashboard**
2. See available exams for your enrolled batch
3. Click **Start Exam** → attempt all questions within the timer
4. Submit → view instant results with AI feedback on FIB answers

---

##  Project Structure

```
examify/
├── examify/                    ← Django project config
│   ├── settings.py             ← All settings (env-driven)
│   ├── urls.py                 ← Root URL routing
│   └── admin.py                ← Admin site configuration
│
├── apps/
│   ├── accounts/               ← Custom UserProfile model & auth views
│   ├── courses/                ← Course, Batch, Semester, BatchSubject models
│   ├── exams/                  ← Exam, Question, Attempt models + AI services
│   │   ├── models.py
│   │   ├── views.py            ← Faculty + Student views
│   │   ├── ai_services.py      ← AnswerValidator + FIBEvaluator
│   │   ├── faculty_urls.py
│   │   └── student_urls.py
│   ├── results/                ← ExamResult model
│   └── proctoring/             ← Proctoring event logging (future)
│
├── templates/
│   ├── shared/base.html        ← Layout with sidebar, topbar, theme
│   ├── accounts/login.html     ← Split-panel login page
│   ├── faculty/
│   │   ├── dashboard.html
│   │   ├── create_exam.html
│   │   ├── add_question.html   ← Full question builder with AI alert UI
│   │   └── exam_results.html
│   └── student/
│       ├── dashboard.html
│       ├── take_exam.html      ← Timer, navigator, proctoring
│       └── result.html         ← Animated score ring + answer review
│
├── static/
│   ├── css/examify.css         ← Full design system (1000+ lines)
│   └── js/examify.js           ← Theme, sidebar, CSRF, toast utilities
│
├── requirements.txt
├── manage.py
└── README.md
```

---

##  Future Enhancements

| Enhancement | Description |
|---|---|
| **Face Detection Proctoring** | Integrate `face-api.js` for real-time face tracking; store alerts in `face_away_count` |
| **Deep Semantic Evaluation** | Plug in `sentence-transformers` for cosine-similarity-based FIB evaluation |
| **Question Bank** | Global bank of questions faculty can import into exams |
| **Bulk Question Import** | CSV/Excel upload for creating questions in batch |
| **Performance Analytics** | Per-subject, per-batch trend charts using Chart.js |
| **Email Notifications** | Notify students when exams are published; faculty when all students complete |
| **Mobile App** | Django REST Framework + React Native / Flutter frontend |
| **Anti-Cheat ML** | Train a model on tab-switch patterns to flag anomalous behavior |
| **Exam Templates** | Faculty save reusable exam templates across batches |
| **Grading Curves** | Admin can apply Bell curve / normalization post-exam |

