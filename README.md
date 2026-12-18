# D-Cdr CBT Portal (Django starter)

A starter online examination portal:
- Coordinator registration/login
- Course and quiz creation
- DOCX question upload and preview
- Public course/quiz browsing
- Student details before an exam (no student login)
- Timed attempts and automatic MCQ marking

## 1. Setup (Windows PowerShell)

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py makemigrations courses examinations attempts
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/

You can also register a coordinator from `/accounts/coordinator/register/`.
For a real deployment, disable public coordinator registration and create coordinator accounts through the admin or an invitation process.

## 2. DOCX question format

Use one question per numbered paragraph, with options and a correct-answer line:

```text
1. What is the SI unit of force?
A. Joule
B. Newton
C. Watt
D. Pascal
Correct Answer: B

2. Which is a scalar quantity?
A. Velocity
B. Force
C. Speed
D. Acceleration
Correct Answer: C
```

Keep each question, option, and answer on its own Word paragraph. The current parser supports MCQs in paragraph text. Tables, embedded images, equations, and complex Word formatting need a more advanced importer.

## 3. Important production work before real examinations

This is an MVP starter, not yet a hardened high-stakes examination platform. Before public deployment:
- Add coordinator ownership checks to quiz/course forms and question editing.
- Add manual question creation/edit/delete and result exports.
- Add attempt limits and duplicate-student checks (for example normalized WhatsApp number + quiz).
- Add server-side deadline enforcement on every save/submit request, not only page load.
- Add question/option shuffling and ensure correct answers are never exposed in HTML.
- Add rate limiting, CSRF/security headers, backups, HTTPS, privacy notice and retention policy.
- Add robust DOCX import validation and transaction-safe import.
- Set `DEBUG=False`, a strong `SECRET_KEY`, correct `ALLOWED_HOSTS`, and PostgreSQL in production.
- The starter uses SQLite locally. Configure PostgreSQL for deployment and use persistent storage for uploaded media.

## 4. Database and time

The project uses `Africa/Lagos` and timezone-aware datetimes. Quiz start/end times are enforced when a student starts. Examination duration is recorded as a server-side deadline.
