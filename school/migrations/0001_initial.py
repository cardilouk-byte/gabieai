from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.CreateModel(
            name="User",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("password", models.CharField(max_length=128, verbose_name="password")),
                ("last_login", models.DateTimeField(blank=True, null=True, verbose_name="last login")),
                ("is_superuser", models.BooleanField(default=False, help_text="Designates that this user has all permissions without explicitly assigning them.", verbose_name="superuser status")),
                ("username", models.CharField(error_messages={"unique": "A user with that username already exists."}, max_length=150, unique=True, verbose_name="username")),
                ("first_name", models.CharField(blank=True, max_length=150, verbose_name="first name")),
                ("last_name", models.CharField(blank=True, max_length=150, verbose_name="last name")),
                ("email", models.EmailField(blank=True, max_length=254, verbose_name="email address")),
                ("is_staff", models.BooleanField(default=False, help_text="Designates whether the user can log into this admin site.", verbose_name="staff status")),
                ("is_active", models.BooleanField(default=True, help_text="Designates whether this user should be treated as active. Unselect this instead of deleting accounts.", verbose_name="active")),
                ("date_joined", models.DateTimeField(default=django.utils.timezone.now, verbose_name="date joined")),
                ("role", models.CharField(choices=[("superadmin", "Super Administrateur"), ("admin", "Administrateur"), ("directeur", "Directeur"), ("secretaire", "Secrétaire"), ("professeur", "Professeur"), ("eleve", "Élève"), ("parent", "Parent")], default="eleve", max_length=20)),
                ("phone", models.CharField(blank=True, max_length=20, verbose_name="Téléphone")),
                ("groups", models.ManyToManyField(blank=True, help_text="The groups this user belongs to. A user will get all permissions granted to each of their groups.", related_name="user_set", related_query_name="user", to="auth.group", verbose_name="groups")),
                ("user_permissions", models.ManyToManyField(blank=True, help_text="Specific permissions for this user.", related_name="user_set", related_query_name="user", to="auth.permission", verbose_name="user permissions")),
            ],
            options={
                "verbose_name": "user",
                "verbose_name_plural": "users",
                "abstract": False,
                "swappable": "AUTH_USER_MODEL",
            },
            bases=(AbstractUser,),
        ),
        migrations.CreateModel(
            name="AcademicYear",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=20, unique=True, verbose_name="Année scolaire")),
                ("is_current", models.BooleanField(default=False)),
                ("is_closed", models.BooleanField(default=False)),
            ],
        ),
        migrations.CreateModel(
            name="Subject",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80, verbose_name="Matière")),
                ("code", models.CharField(max_length=10, unique=True)),
                ("coefficient", models.PositiveIntegerField(default=1)),
            ],
        ),
        migrations.CreateModel(
            name="Classroom",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=50, verbose_name="Classe")),
                ("level", models.CharField(max_length=50, verbose_name="Niveau")),
                ("academic_year", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="classes", to="school.academicyear")),
            ],
            options={
                "verbose_name": "Classe",
                "unique_together": {("name", "academic_year")},
            },
        ),
        migrations.CreateModel(
            name="Student",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("matricule", models.CharField(blank=True, max_length=12, unique=True)),
                ("first_name", models.CharField(max_length=60, verbose_name="Prénom")),
                ("last_name", models.CharField(max_length=60, verbose_name="Nom")),
                ("birth_date", models.DateField(blank=True, null=True, verbose_name="Date de naissance")),
                ("gender", models.CharField(choices=[("F", "Fille"), ("M", "Garçon")], max_length=1)),
                ("parent_name", models.CharField(blank=True, max_length=120, verbose_name="Nom du parent")),
                ("parent_phone", models.CharField(blank=True, max_length=20, verbose_name="Téléphone du parent")),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("academic_year", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to="school.academicyear")),
                ("classroom", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="students", to="school.classroom")),
                ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="student_profile", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Élève",
                "ordering": ["last_name", "first_name"],
            },
        ),
        migrations.CreateModel(
            name="Teacher",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("specialty", models.CharField(blank=True, max_length=80, verbose_name="Spécialité")),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="teacher_profile", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddField(
            model_name="classroom",
            name="main_teacher",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="classes", to="school.teacher"),
        ),
        migrations.CreateModel(
            name="Grade",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("period", models.CharField(choices=[("T1", "Trimestre 1"), ("T2", "Trimestre 2"), ("T3", "Trimestre 3")], max_length=2)),
                ("score", models.DecimalField(decimal_places=2, max_digits=5, verbose_name="Note /100")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("created_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="grades", to="school.student")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="grades", to="school.subject")),
            ],
            options={
                "unique_together": {("student", "subject", "period")},
            },
        ),
        migrations.CreateModel(
            name="Attendance",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("date", models.DateField()),
                ("kind", models.CharField(choices=[("absence", "Absence"), ("retard", "Reta")], max_length=10)),
                ("justified", models.BooleanField(default=False)),
                ("note", models.CharField(blank=True, max_length=200)),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attendance", to="school.student")),
            ],
            options={
                "ordering": ["-date"],
            },
        ),
        migrations.CreateModel(
            name="SchoolFee",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("label", models.CharField(max_length=100, verbose_name="Libellé")),
                ("amount_due", models.DecimalField(decimal_places=2, max_digits=10, verbose_name="Montant dû (HTG)")),
                ("amount_paid", models.DecimalField(decimal_places=2, default=0, max_digits=10, verbose_name="Montant payé")),
                ("due_date", models.DateField(blank=True, null=True)),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="fees", to="school.student")),
            ],
        ),
    ]
