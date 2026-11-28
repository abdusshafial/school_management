# School Desk database schema

ডাটাবেসে শিক্ষাবর্ষভিত্তিক `Enrollment` ধরে হাজিরা, নম্বর, report card ও ফি সংরক্ষণ হয়। Promotion পুরোনো ও নতুন enrollment-এর মধ্যে একটি history record রাখে।

| App | Models |
| --- | --- |
| Accounts | User, ParentProfile, StaffProfile, TeacherProfile, LeaveRequest |
| Academic | SchoolYear, ClassLevel, Section, Subject, ClassSubject, ClassRoutine |
| Students | Student, StudentGuardian, Admission, Enrollment, Promotion |
| Attendance | Attendance, StaffAttendance |
| Exams | ExamSession, Exam, Result, ExamResult, GradingScheme, GradeBand |
| Fees | FeeStructure, Invoice, Payment |
| Communication | Notice, NoticeAudience |

বিদ্যমান Django model ও table নাম ব্যবহার করা হয়েছে। `AcademicYear`, `StudentProfile`, `StudentAttendance`, `ExamPaper`, `SubjectMarks`, `StudentInvoice`, `PaymentTransaction` ও `Announcement` তাদের corresponding models-এর Python aliases। `ExamSession` পরীক্ষার একাধিক paper একত্র করে এবং `ExamResult` গণনা করা report card ধরে।

## Migration

Repository root থেকে `docker compose exec backend python manage.py migrate` চালান। স্থানীয় Python setup-এ backend directory থেকে `python manage.py migrate` চালান। PostgreSQL-এ routine-এর overlap constraint-এর জন্য migration `btree_gist` extension ব্যবহার করে।

পুরোনো Guardian accounts এখন Parent, administrator accounts Principal এবং Django superusers SuperAdmin। Registrar access সচল আছে। বিদ্যমান API-তে `role` field আগের portal code দেয় এবং `account_role` field database role দেয়। বর্তমান guardian links ও তাদের primary keys রেখে through table-এ relationship ও primary contact যোগ হয়েছে। Enrollment-এর year, বিষয়ের curriculum link এবং পুরোনো notice-এর প্রকাশের সময় backfill হয়। পুরোনো confirmed payments আলাদা transaction key পায়। যেসব admission বা employment date আগে রেকর্ড করা হয়নি, সেগুলো খালি থাকে।

## Django admin

Staff ও teacher profiles, leave requests, routine, admissions, guardian relationships, staff attendance, grading schemes, fee structures এবং notice targeting Django admin থেকে পরিচালনা করা যায়। Principal ও SuperAdmin admin থেকে leave approve বা reject করতে পারেন। Routine-এ Monday হলো 0 এবং সময় মধ্যরাত থেকে মিনিটের half-open range। যেমন 09:00–09:45-এর range 540–585।

## API

| Request | উদ্দেশ্য |
| --- | --- |
| `POST /api/v1/enrollments/{id}/promote/` | `section`, `joined_on`, `decision` ও ঐচ্ছিক `remarks` দিয়ে promotion বা repeat রেকর্ড |
| `POST /api/v1/exams/sessions/` | শিক্ষাবর্ষ, class ও grading scheme দিয়ে পরীক্ষার session তৈরি |
| `POST /api/v1/exams/schedule/` | ঐচ্ছিক `session`, `pass_marks`, `weight` দিয়ে paper schedule |
| `POST /api/v1/exams/results/` | নম্বর লেখা, অথবা `status: absent` ও `marks: null` দিয়ে অনুপস্থিতি লেখা |
| `POST /api/v1/exams/sessions/{id}/result/` | `enrollment` ও ঐচ্ছিক `publish` দিয়ে report card গণনা ও প্রকাশ |
| `GET /api/v1/exams/report-cards/` | ভূমিকা ও enrollment অনুযায়ী report card দেখা |
| `POST /api/v1/fees/structures/` | নির্দিষ্ট class ও year-এর charge তৈরি |
| `POST /api/v1/fees/invoices/issue/` | `fee`, `enrollment` ও `reference` দিয়ে charge থেকে invoice ইস্যু |
| `POST /api/v1/fees/payments/{id}/refund/` | `reference`, `amount`, `received_on` ও ঐচ্ছিক `idempotency_key` দিয়ে refund রেকর্ড |
| `POST /api/v1/communication/notices/` | ঐচ্ছিক `audience_roles`, `sections` ও `expires_at` দিয়ে notice প্রকাশ |

GPA-তে paper weight প্রয়োগ হয় এবং শেষে দুই দশমিক পর্যন্ত round করা হয়। কোনো paper-এ অনুপস্থিতি বা ফেল হলে ওই paper-এর point শূন্য এবং report card-এর pass status false হয়। প্রকাশিত report card-এ grade breakdown সংরক্ষিত হয়।

Invoice balance সফল payment ও refund থেকে গণনা হয়। Payment বা refund retry করলে একই transaction identifier দিন। বর্তমান workflow BDT-তে স্থানীয় ledger রেকর্ড করে।

## Verification

`python manage.py check`, `python manage.py makemigrations --check --dry-run` এবং `python manage.py test` চালান। PostgreSQL test suite-এ routine conflicts, guardian-targeted notices, promotion, GPA publication, refunds এবং পুরোনো ডেটা upgrade পরীক্ষা করা হয়।
