# Academic Setup ও Student Information System

Academic Setup-এ **Academics → Classes, Sections, Subjects** ব্যবহার করুন। Class-এর **Promotion order** দিয়ে শ্রেণির ক্রম ঠিক করুন। একই শিক্ষাবর্ষে একাধিক section তৈরি করা যায়। Subject-এর নাম বা code দিয়ে খুঁজুন।

**Students → Directory**-এ নাম বা student ID দিয়ে খুঁজুন। Class ও Section filter একসঙ্গে প্রয়োগ করা যায়। তালিকার নাম থেকে Student Profile খুললে বর্তমান class, section, roll ও enrollment history দেখা যায়। Add/Edit form-এ নাম ও ID প্রয়োজন, জন্মতারিখ ভবিষ্যতের হতে পারে না এবং duplicate ID-র বার্তা field-এর পাশে দেখানো হয়।

## CRUD ও list API

Base URL `/api/v1/`। List pages-এর default page size 25 এবং maximum 100। `page` ও `page_size` ব্যবহার করুন।

| Resource | List এবং create path | List filters |
| --- | --- | --- |
| Class | `academic/classes/` | `search` |
| Section | `academic/sections/` | `search`, `class_id`, `year_id` |
| Subject | `academic/subjects/` | `search` (নাম বা code), `class_id` |
| Student | `students/` | `search` (নাম বা ID), `class_id`, `section_id`, `year_id`, `active` |

প্রতি resource-এর `/{id}/` detail URL-এ `GET`, `PUT`, `PATCH` ও `DELETE` আছে। Academic setup ও SIS পরিবর্তনে office role লাগে। যুক্ত ভর্তি, হাজিরা বা ফলের মতো dependent record থাকলে delete-এ `409 Conflict` আসে। Student-এর status **Inactive** করে history রেখে directory-তে আলাদা করা যায়।

`GET /api/v1/students/filter-options/` current role অনুযায়ী filter-এর class ও section options দেয়। Student filters সক্রিয় enrollment-এ প্রয়োগ হয়। Teacher, Parent ও Student কেবল নিজেদের অনুমোদিত scope-এর record ও placement দেখেন।

## Bulk promotion

প্রথমে পরের শিক্ষাবর্ষের class ও section তৈরি করুন। একই target section, joining date ও decision-এ সর্বোচ্চ 100টি source enrollment দিন। Class rank অনুযায়ী `promoted` পরের শ্রেণিতে যায় এবং `repeated` একই শ্রেণিতে পরের বছর যোগ করে।

`POST /api/v1/enrollments/bulk-promote/`

~~~json
{
  "enrollment_ids": [101, 102],
  "section": 25,
  "joined_on": "2027-01-01",
  "decision": "promoted",
  "remarks": "Year-end promotion"
}
~~~

সফল হলে `count` এবং প্রতিটি promotion-এর নতুন `enrollment` ফেরত আসে। কোনো row অযোগ্য হলে `400` response-এ source enrollment ID ধরে error আসে এবং পুরো ব্যাচ rollback হয়। একই request আবার পাঠালে আগের promotion ফেরত আসে।

কোডের প্রধান entry point `apps/students/api/views.py`, `apps/students/services.py` এবং `apps/academic/api/views.py`। React-এ `pages/students`, `features/students/components` ও `components/shared/RecordForm.jsx` directory, filters, profile এবং form চালায়।
