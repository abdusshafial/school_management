import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("academic", "0004_classroutine_teacher_classroutine_year_and_more"),
        ("students", "0002_promotion_studentguardian_enrollment_roll_no_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="AdmissionIntake",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("is_open", models.BooleanField(default=False)),
                ("class_level", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="academic.classlevel")),
                ("year", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="academic.schoolyear")),
            ],
            options={
                "ordering": ("-year__starts_on", "class_level__name", "id"),
                "constraints": [
                    models.UniqueConstraint(fields=("year", "class_level"), name="unique_admission_intake"),
                ],
            },
        ),
        migrations.CreateModel(
            name="AdmissionApplication",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("full_name", models.CharField(max_length=150)),
                ("date_of_birth", models.DateField()),
                ("photo", models.BinaryField()),
                ("photo_content_type", models.CharField(max_length=10)),
                ("identity_number", models.CharField(max_length=40)),
                ("guardian_name", models.CharField(max_length=150)),
                ("guardian_phone", models.CharField(max_length=30)),
                ("address", models.TextField(max_length=500)),
                ("previous_school", models.CharField(blank=True, max_length=200)),
                ("status", models.CharField(
                    choices=[("pending", "Pending"), ("verified", "Verified"), ("approved", "Approved"), ("rejected", "Rejected")],
                    default="pending", max_length=8,
                )),
                ("submitted_at", models.DateTimeField(auto_now_add=True)),
                ("intake", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="students.admissionintake")),
            ],
            options={"ordering": ("-submitted_at", "-id")},
        ),
    ]
