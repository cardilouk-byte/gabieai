from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Itilizatè ak wòl: superadmin, admin, directeur, secretaire, professeur, eleve, parent."""

    ROLES = [
        ("superadmin", "Super Administrateur"),
        ("admin", "Administrateur"),
        ("directeur", "Directeur"),
        ("secretaire", "Secrétaire"),
        ("professeur", "Professeur"),
        ("eleve", "Élève"),
        ("parent", "Parent"),
    ]
    role = models.CharField(max_length=20, choices=ROLES, default="eleve")
    phone = models.CharField("Téléphone", max_length=20, blank=True)

    def can_manage_school(self):
        return self.role in ("superadmin", "admin", "directeur", "secretaire")

    def can_manage_users(self):
        return self.role in ("superadmin", "admin")

    def can_manage_finance(self):
        return self.role in ("superadmin", "admin", "directeur")

    def can_configure_site(self):
        return self.role == "superadmin"

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"


class AcademicYear(models.Model):
    name = models.CharField("Année scolaire", max_length=20, unique=True)  # ex: 2026-2027
    is_current = models.BooleanField(default=False)
    is_closed = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Classroom(models.Model):
    name = models.CharField("Classe", max_length=50)  # ex: 6e A
    level = models.CharField("Niveau", max_length=50)  # ex: Fondamental 6
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name="classes")
    main_teacher = models.ForeignKey(
        "Teacher", null=True, blank=True, on_delete=models.SET_NULL, related_name="classes"
    )

    class Meta:
        verbose_name = "Classe"
        unique_together = ("name", "academic_year")

    def __str__(self):
        return f"{self.name} ({self.academic_year})"


class Subject(models.Model):
    name = models.CharField("Matière", max_length=80)
    code = models.CharField("Code", max_length=10, unique=True)
    coefficient = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.name} ({self.code})"


class Teacher(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="teacher_profile")
    specialty = models.CharField("Spécialité", max_length=80, blank=True)

    def __str__(self):
        return f"Prof. {self.user}"


class Student(models.Model):
    """Élève enskri nan lekòl la. Matricule a jenere otomatikman."""

    user = models.OneToOneField(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="student_profile"
    )
    matricule = models.CharField(max_length=12, unique=True, blank=True)
    first_name = models.CharField("Prénom", max_length=60)
    last_name = models.CharField("Nom", max_length=60)
    birth_date = models.DateField("Date de naissance", null=True, blank=True)
    gender = models.CharField(max_length=1, choices=[("F", "Fille"), ("M", "Garçon")])
    parent_name = models.CharField("Nom du parent", max_length=120, blank=True)
    parent_phone = models.CharField("Téléphone du parent", max_length=20, blank=True)
    classroom = models.ForeignKey(
        Classroom, null=True, blank=True, on_delete=models.SET_NULL, related_name="students"
    )
    academic_year = models.ForeignKey(AcademicYear, null=True, on_delete=models.SET_NULL)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Élève"
        ordering = ["last_name", "first_name"]

    def save(self, *args, **kwargs):
        if not self.matricule:
            year = self.academic_year.name.split("-")[0] if self.academic_year else "0000"
            last = Student.objects.order_by("-id").first()
            num = (last.id + 1) if last else 1
            self.matricule = f"SM-{year}-{num:04d}"
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __str__(self):
        return f"{self.matricule} - {self.full_name}"


class Grade(models.Model):
    """Nòt yon elèv nan yon matyè pou yon peryòd."""

    PERIODS = [("T1", "Trimestre 1"), ("T2", "Trimestre 2"), ("T3", "Trimestre 3")]
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="grades")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="grades")
    period = models.CharField(max_length=2, choices=PERIODS)
    score = models.DecimalField("Note /100", max_digits=5, decimal_places=2)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "subject", "period")

    def __str__(self):
        return f"{self.student} - {self.subject.code} {self.period}: {self.score}"


class Attendance(models.Model):
    KINDS = [("absence", "Absence"), ("retard", "Retard")]
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField()
    kind = models.CharField(max_length=10, choices=KINDS)
    justified = models.BooleanField(default=False)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-date"]


class SchoolFee(models.Model):
    """Frè lekòl ak peman elèv yo."""

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="fees")
    label = models.CharField("Libellé", max_length=100)  # ex: Frais scolarité T1
    amount_due = models.DecimalField("Montant dû (HTG)", max_digits=10, decimal_places=2)
    amount_paid = models.DecimalField("Montant payé", max_digits=10, decimal_places=2, default=0)
    due_date = models.DateField(null=True, blank=True)

    @property
    def balance(self):
        return self.amount_due - self.amount_paid

    @property
    def is_paid(self):
        return self.balance <= 0

    def __str__(self):
        return f"{self.student} - {self.label}: {self.balance} HTG restan"
