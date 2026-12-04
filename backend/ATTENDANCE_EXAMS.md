# Attendance ও Exam/Result

## Managed grade submission

1. An administrator or registrar opens **Exams → Grade submission**, selects a paper assigned to an exam session, and chooses **Configure grading**.
2. For numeric marks, enter components whose maxima add up to the paper maximum. For observations, enter rating names, grade points within the session scale, and a pass flag for each rating.
3. Teachers assigned to the paper's section enter component marks, choose a rating, or record an absence. **Save as Draft** stores partial work. The sheet shows which criteria remain incomplete.
4. Once every eligible student has a complete row or an absence, **Submit Grade Sheet** locks the draft. An administrator or principal can review and approve it.
5. Use **Request unlock** with a reason to correct a submitted or approved sheet before publication. Approval of the request reopens the sheet. Resubmit and approve the correction before publishing the report card.

Use the sheet's current `revision` on every write. A `409 Conflict` means the sheet changed or the attempted transition is no longer available. Reload the sheet and review the current values before retrying.

| Operation | Endpoint |
| --- | --- |
| Read the roster or configure grading | `GET` or `PUT /api/v1/exams/grade-sheets/{paper}/` |
| Save edited rows | `PUT /api/v1/exams/grade-sheets/{paper}/draft/` |
| Submit, approve or review a change request | `POST /api/v1/exams/grade-sheets/{paper}/transition/` |

## Attendance

**Attendance → Take attendance**-এ class, section ও date নির্বাচন করুন। Present, Absent, Late বা Excused বেছে নিলে summary সঙ্গে সঙ্গে বদলাবে। **Mark unmarked present** আগে চিহ্নিত সারিগুলো রেখে খালি সারিগুলো Present করে। **Save attendance** বদলানো সারিগুলো একবারে পাঠায়।

- `GET /api/v1/attendance/records/register/?section=8&date=2026-11-29` ওই দিনের roster, আগের status এবং summary দেয়।
- `POST /api/v1/attendance/records/bulk/` একই enrollment ও date-এ রেকর্ড তৈরি বা আপডেট করে। শিক্ষক নিজের assigned section-এ হাজিরা নিতে পারেন।
- Promotion-এর পর আগের শিক্ষাবর্ষের অনুমোদিত তারিখ এবং পুরোনো হাজিরা রেকর্ড register-এ পাওয়া যায়।

~~~json
{
  "section": 8,
  "date": "2026-11-29",
  "entries": [
    {"enrollment": 101, "status": "present"},
    {"enrollment": 102, "status": "late"}
  ]
}
~~~

## Exam ও report card

1. **Exams → Grading**-এ একটি grading scale এবং bands তৈরি করুন। যেমন উদাহরণ হিসেবে 80% থেকে A ও 5 point, 0% থেকে F ও 0 point। আপনার স্কুলের grading policy অনুযায়ী thresholds পূরণ করুন।
2. **Exam sessions**-এ class, school year ও scale বেছে exam session তৈরি করুন।
3. **Schedule**-এ session, section ও subject বেছে paper তৈরি করুন। Maximum marks, pass marks ও GPA weight লিখুন।
4. **Marks entry**-তে paper বেছে নম্বর দিন বা **Absent** চিহ্নিত করুন। **Save marks** বদলানো সারিগুলো এক transaction-এ লেখে।
5. **Report cards**-এ session, section ও student বেছে **Calculate draft** অথবা **Publish result** চাপুন। প্রত্যেক paper-এর জন্য নম্বর বা Absent record লাগবে।
6. Report card খুলে **Print / Save PDF** চাপুন। ব্রাউজারের print dialog থেকে printer বা **Save as PDF** বেছে নিন।

| API | কাজ |
| --- | --- |
| `/api/v1/exams/grading-scales/`, `/api/v1/exams/grade-bands/` | Grading scheme এবং thresholds |
| `POST /api/v1/exams/sessions/` | Exam session তৈরি |
| `POST /api/v1/exams/schedule/` | Subject paper তৈরি |
| `GET /api/v1/exams/results/sheet/?paper=12` | Paper-এর marks grid |
| `POST /api/v1/exams/results/sheet/` | `paper` ও `entries` দিয়ে bulk marks save |
| `POST /api/v1/exams/sessions/{id}/result/` | `enrollment` ও `publish` দিয়ে গণনা বা প্রকাশ |
| `GET /api/v1/exams/report-cards/{id}/` | GPA, CGPA ও subject-wise report |

~~~json
{
  "paper": 12,
  "entries": [
    {"enrollment": 101, "status": "scored", "marks": "86.50"},
    {"enrollment": 102, "status": "absent", "marks": null}
  ]
}
~~~

GPA হলো একটি exam-এর `sum(point × weight) / sum(weight)`। কোনো paper ফেল বা absent হলে তার point শূন্য। একই point scale-এর published exam-গুলোর weighted subject points থেকে CGPA হিসাব হয়। হিসাব নির্বাচিত report প্রকাশের সময় পর্যন্ত ধরা হয়, এবং শেষে দুই দশমিক পর্যন্ত round হয়। Draft report-এ CGPA ফাঁকা থাকে।

শিক্ষক নিজের সেকশনের marks grid ব্যবহার করতে পারেন। Office roles exam setup, calculation ও publication চালায়। Student ও Parent অনুমোদিত published report দেখতে পারেন। প্রকাশিত report-এর marks, section-এর paper list ও grading bands lock থাকে।
