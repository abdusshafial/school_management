# School Desk

Single-school management system with React, Tailwind CSS, Django REST Framework, SimpleJWT and PostgreSQL.

## লোকাল সেটআপ

Docker Compose ইনস্টল থাকলে repository root থেকে চালান।

~~~powershell
docker compose up --build -d
docker compose exec backend python manage.py createsuperuser
~~~

React portal খুলুন [localhost:5173](http://localhost:5173)। আলাদা staff, teacher, accountant, guardian ও student account তৈরি করতে [Django admin](http://localhost:8000/admin/) ব্যবহার করুন। Superuser স্কুলের administrator access পায়।

Docker ছাড়া Python 3.12+, Node 22.12+ ও PostgreSQL চালু রাখুন। PostgreSQL-এ একটি database ও তার owner account তৈরি করুন।

~~~powershell
cd backend
Copy-Item .env.example .env
# Set the PostgreSQL connection fields in .env.
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py createsuperuser
.\.venv\Scripts\python manage.py runserver
~~~

অন্য terminal থেকে repository root-এ চালান।

~~~powershell
cd frontend
npm ci
npm run dev
~~~

## প্রথমবার ডেটা যোগ করা

1. Academics-এ school year ও class তৈরি করে section ও subject যোগ করুন। Section-এ teacher account assign করুন।
2. Students-এ profile তৈরি করুন। প্রয়োজন হলে student ও guardian account link করুন। Enrollments-এ শিক্ষার্থীকে section-এ যুক্ত করুন।
3. Attendance-এ section ও তারিখ বেছে হাজিরা জমা দিন। Exams-এ schedule ও marks যোগ করে schedule থেকে ফল publish করুন।
4. Fees-এ enrollment-এর জন্য invoice তৈরি করে প্রাপ্ত payment রেকর্ড করুন। Payments থেকে receipt দেখা ও print করা যায়।
5. Notices-এ audience নির্বাচন করে notice publish করুন।

Payments ম্যানুয়ালি রেকর্ড হয়। Notices নির্বাচিত ব্যবহারকারীদের portal-এ দেখা যায়।

## API ও session

- Vite development proxy একই browser origin থেকে /api/v1/-এর request Django-তে পাঠায়।
- Login, refresh ও logout-এর আগে React /api/v1/auth/csrf/ থেকে masked CSRF token নিয়ে X-CSRFToken header পাঠায়।
- Access token React memory-তে থাকে। API request-এ Authorization: Bearer header যায়। Refresh token auth path-এ সীমিত HttpOnly cookie-তে থাকে।
- Protected request 401 পেলে client একটিমাত্র refresh চালায়, নতুন token পাওয়ার পর request একবার retry করে। Browser page reload-এ একই refresh endpoint দিয়ে session ফেরত আনে। Refresh হলে পুরোনো refresh token blacklist হয়। Logout বর্তমান refresh token বাতিল করে cookie সরায়।
- DRF প্রতিটি request-এ role ও record access যাচাই করে। শিক্ষক assigned section-এর record, অভিভাবক linked শিক্ষার্থীর record এবং শিক্ষার্থী নিজের record দেখতে পারে।

## যাচাই

~~~powershell
docker compose exec backend python manage.py check
docker compose exec backend python manage.py test
cd frontend
npm test
npm run build
~~~

The [Verify workflow](.github/workflows/verify.yml) runs Django tests against PostgreSQL 17, checks for migration drift, runs the frontend tests and builds the portal. It also runs the backup smoke test. To run that smoke test locally, use `bash deploy/test_backup.sh` from the repository root. It uses temporary files and stub programs for the dump and encryption steps.

Production-এ চালানোর জন্য [deployment runbook](deploy/README.md)-এ Django, Gunicorn, Nginx, backup ও staging load test-এর ধাপ আছে।

## Module guides

- [Academic Setup and Student Information System](backend/SIS.md)
- [Database schema and workflow APIs](backend/SCHEMA.md)
- [Attendance and Exam/Result](backend/ATTENDANCE_EXAMS.md)
