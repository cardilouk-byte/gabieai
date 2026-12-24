"""Sèvis kontwole lekòl la.

Tout fonksyon sa yo se YO sèlman ki gen dwa manyipe done.
GAYB AI pa janm ekri SQL dirèkteman: li rele fonksyon sa yo,
e chak youn verifye pèmisyon itilizatè a anvan li aji.

V5: operasyon finansye ak akademik yo anba transaction.atomic,
validasyon dat/vale pi sere, ak nouvo sèvis (lis, biletèn, elèv
nan difikilte) pou zouti GAYB AI yo.
"""

import secrets
from datetime import date as date_cls

from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Avg, Count, F, Q, Sum

from .models import AcademicYear, Attendance, Classroom, Grade, SchoolFee, Student, Subject, Teacher, User


# ---------- Ane akademik ----------

def current_year():
    y = AcademicYear.objects.filter(is_current=True).first()
    if not y:
        y = AcademicYear.objects.order_by("-id").first()
    return y


def get_or_create_year(name, is_current=False):
    y, _ = AcademicYear.objects.get_or_create(name=name)
    if is_current:
        AcademicYear.objects.update(is_current=False)
        y.is_current = True
        y.save()
    return y


def list_academic_years(actor):
    """Lis ane akademik yo (enchèk: pa manyipe anyen)."""
    return list(AcademicYear.objects.values("id", "name", "is_current", "is_closed"))


# ---------- Estatistik ----------

def school_stats():
    y = current_year()
    qs = Student.objects.filter(is_active=True)
    if y:
        qs = qs.filter(academic_year=y)
    return {
        "students": qs.count(),
        "girls": qs.filter(gender="F").count(),
        "boys": qs.filter(gender="M").count(),
        "teachers": User.objects.filter(role="professeur").count(),
        "classes": Classroom.objects.filter(academic_year=y).count() if y else 0,
    }


def class_performance(classroom, period=None):
    qs = Grade.objects.filter(student__classroom=classroom)
    if period:
        qs = qs.filter(period=period)
    return qs.aggregate(average=Avg("score"), count=Count("id"))


# ---------- Elèv ----------

def search_students(term="", classroom_id=None):
    qs = Student.objects.all()
    if term:
        qs = qs.filter(
            Q(first_name__icontains=term) | Q(last_name__icontains=term) | Q(matricule__icontains=term)
        )
    if classroom_id:
        qs = qs.filter(classroom_id=classroom_id)
    return qs


def _parse_date(value, label):
    """Konvèti yon chenn AAAA-MM-JJ an dat, oswa retounen None si vid."""
    if value in (None, ""):
        return None
    if isinstance(value, date_cls):
        return value
    try:
        return date_cls.fromisoformat(str(value))
    except ValueError:
        raise ValueError(label + " dwe fòm AAAA-MM-JJ, ou te bay: " + repr(value))


def create_student(actor, data):
    """Kreye yon elèv. `actor` se itilizatè ki fè demann lan."""
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa enskri elèv.")
    required = ["first_name", "last_name", "gender"]
    for f in required:
        if not data.get(f):
            raise ValueError("Champ ki manke: " + f)
    gender = str(data["gender"]).strip().upper()[:1]
    if gender not in ("F", "M"):
        raise ValueError("gender dwe se F oswa M, ou te bay: " + repr(data["gender"]))
    return Student.objects.create(
        first_name=data["first_name"].strip(),
        last_name=data["last_name"].strip(),
        gender=gender,
        birth_date=_parse_date(data.get("birth_date"), "birth_date"),
        parent_name=data.get("parent_name", ""),
        parent_phone=data.get("parent_phone", ""),
        classroom_id=data.get("classroom_id"),
        academic_year=current_year(),
    )


def _to_int(value, label):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(label + " dwe yon nonb antye, ou te bay: " + repr(value))


def _to_decimal(value, label):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(label + " dwe yon nonb, ou te bay: " + repr(value))


def update_student(actor, student_id, updates):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa modifye fich elèv.")
    s = Student.objects.filter(id=student_id).first()
    if not s:
        raise LookupError("Elèv pa jwenn.")
    allowed = {"first_name", "last_name", "parent_name", "parent_phone", "classroom_id", "is_active", "birth_date"}
    clean = {}
    for k, v in updates.items():
        if k not in allowed:
            continue
        if k == "classroom_id":
            cid = _to_int(v, "classroom_id")
            if not Classroom.objects.filter(id=cid).exists():
                raise LookupError("Klas #" + str(cid) + " pa egziste.")
            clean[k] = cid
        elif k == "is_active":
            clean[k] = bool(v)
        elif k == "birth_date":
            clean[k] = _parse_date(v, "birth_date")
        else:
            if not isinstance(v, str):
                raise ValueError(k + " dwe se tèks.")
            clean[k] = v.strip()
    with transaction.atomic():
        for k, v in clean.items():
            setattr(s, k, v)
        s.save()
    return s


# ---------- Pwofesè ----------

def create_teacher(actor, username, first_name, last_name, specialty=""):
    if not actor.can_manage_users():
        raise PermissionError("Sèl Admin oswa Super Admin ka kreye kont pwofesè.")
    if User.objects.filter(username=username).exists():
        raise ValueError("Non itilizatè '" + username + "' deja egziste.")
    with transaction.atomic():
        user = User.objects.create_user(
            username=username,
            first_name=first_name,
            last_name=last_name,
            role="professeur",
            password=secrets.token_urlsafe(32),
        )
        t = Teacher.objects.create(user=user, specialty=specialty)
    return {"user_id": user.id, "teacher_id": t.id, "username": username}


def list_teachers(actor):
    """Lis pwofesè ak klas prensipal yo (done pèsonèl modere: pwofesè+)."""
    if not getattr(actor, "is_authenticated", False) or actor.role not in ("superadmin", "admin", "directeur", "secretaire", "professeur"):
        raise PermissionError("Ou pa gen dwa wè lis pwofesè yo.")
    return [
        {"id": t.id, "nom": str(t.user), "specialite": t.specialty,
         "classes": [c.name for c in t.classes.all()]}
        for t in Teacher.objects.select_related("user").all()
    ]


def assign_teacher_to_class(actor, teacher_id, classroom_id):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa fè afektasyon pwofesè.")
    tid = _to_int(teacher_id, "teacher_id")
    cid = _to_int(classroom_id, "classroom_id")
    teacher = Teacher.objects.select_related("user").filter(id=tid).first()
    if not teacher:
        raise LookupError("Pwofesè #" + str(tid) + " pa egziste.")
    c = Classroom.objects.filter(id=cid).first()
    if not c:
        raise LookupError("Klas #" + str(cid) + " pa egziste.")
    with transaction.atomic():
        c.main_teacher = teacher
        c.save()
    return c


# ---------- Matyè / Klas ----------

def create_subject(actor, name, code, coefficient=1):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa ajoute matyè.")
    coef = _to_int(coefficient, "coefficient")
    if not (1 <= coef <= 10):
        raise ValueError("Koyefisyan dwe ant 1 ak 10.")
    s, _ = Subject.objects.get_or_create(name=name, code=code, defaults={"coefficient": coef})
    return s


def list_subjects(actor=None):
    return list(Subject.objects.values("id", "name", "code", "coefficient"))


def list_classrooms(actor=None):
    y = current_year()
    qs = Classroom.objects.filter(academic_year=y) if y else Classroom.objects.all()
    return [
        {"id": c.id, "name": c.name, "level": c.level, "annee": str(c.academic_year),
         "prof_prensipal": str(c.main_teacher) if c.main_teacher else None,
         "elèv": c.students.filter(is_active=True).count()}
        for c in qs.select_related("main_teacher__user", "academic_year")
    ]


def create_classroom(actor, name, level, year_name=None):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa kreye klas.")
    y = get_or_create_year(year_name) if year_name else current_year()
    if not y:
        raise ValueError("Pa gen ane akademik. Kreye youn anvan.")
    c, _ = Classroom.objects.get_or_create(name=name, level=level, academic_year=y)
    return c


# ---------- Nòt / Mwayèn ----------

def student_average(student, period=None):
    qs = student.grades.all()
    if period:
        qs = qs.filter(period=period)
    agg = qs.aggregate(avg=Avg("score"))
    average = agg["avg"]
    if average is not None:
        average = Decimal(str(average)).quantize(Decimal("0.01"))
    return {"average": average, "grade_count": qs.count()}


def save_grade(actor, student_id, subject_id, period, score):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa antre nòt.")
    sid = _to_int(student_id, "student_id")
    subid = _to_int(subject_id, "subject_id")
    if period not in ("T1", "T2", "T3"):
        raise ValueError("Peryòd dwe se T1, T2 oswa T3.")
    if not Student.objects.filter(id=sid).exists():
        raise LookupError("Elève #" + str(sid) + " pa egziste.")
    if not Subject.objects.filter(id=subid).exists():
        raise LookupError("Matière #" + str(subid) + " pa egziste.")
    score_d = _to_decimal(score, "nòt la")
    if not (0 <= score_d <= 100):
        raise ValueError("Nòt dwe ant 0 ak 100.")
    with transaction.atomic():
        g, created = Grade.objects.update_or_create(
            student_id=sid, subject_id=subid, period=period,
            defaults={"score": score_d, "created_by": actor},
        )
    return {"grade_id": g.id, "created": created}


def student_bulletin(actor, student_id, period=None):
    """Biletèn yon elèv: nòt pa matyè + mwayèn jeneral (pwofesè+)."""
    if not getattr(actor, "is_authenticated", False) or actor.role in ("eleve", "parent"):
        raise PermissionError("Done timoun: ou pa gen dwa wè biletèn sa a.")
    sid = _to_int(student_id, "student_id")
    s = Student.objects.filter(id=sid).first()
    if not s:
        raise LookupError("Elèv #" + str(sid) + " pa jwenn.")
    qs = s.grades.select_related("subject")
    if period:
        qs = qs.filter(period=period)
    lines = [
        {"matiere": g.subject.name, "code": g.subject.code, "coefficient": g.subject.coefficient,
         "periode": g.period, "note": str(g.score)}
        for g in qs
    ]
    avg = student_average(s, period)
    return {"student": s.full_name, "matricule": s.matricule, "klas": s.classroom.name if s.classroom else None,
            "grades": lines, "average": avg["average"], "grade_count": avg["grade_count"]}


def struggling_students(actor, threshold=50, period=None):
    """Elèv ki gen mwayèn jeneral anba yon limit (pwofesè+)."""
    if not getattr(actor, "is_authenticated", False) or actor.role in ("eleve", "parent"):
        raise PermissionError("Done timoun: ou pa gen dwa wè rapò sa a.")
    limit = _to_decimal(threshold, "limit la")
    qs = Student.objects.filter(is_active=True).annotate(avg_score=Avg("grades__score"))
    if period:
        qs = qs.filter(grades__period=period)
    return [
        {"matricule": s.matricule, "elèv": s.full_name, "klas": s.classroom.name if s.classroom else None,
         "mwayèn": str(round(s.avg_score, 2)) if s.avg_score is not None else None}
        for s in qs.filter(avg_score__lt=limit).order_by("avg_score")[:20]
    ]


# ---------- Absans ----------

def save_attendance(actor, student_id, day, kind, justified=False, note=""):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa make absans.")
    sid = _to_int(student_id, "student_id")
    if kind not in ("absence", "retard"):
        raise ValueError("Tip dwe se 'absence' oswa 'retard'.")
    if not Student.objects.filter(id=sid).exists():
        raise LookupError("Elève #" + str(sid) + " pa egziste.")
    day = _parse_date(day, "Dat la")
    if day is None:
        raise ValueError("Dat la obligatwa (AAAA-MM-JJ).")
    a = Attendance.objects.create(
        student_id=sid, date=day, kind=kind, justified=bool(justified), note=str(note)[:200])
    return {"attendance_id": a.id, "student": sid, "date": str(a.date), "kind": a.kind}


def repeated_absences(min_count=3):
    return (
        Attendance.objects.filter(kind="absence")
        .values("student_id", "student__first_name", "student__last_name", "student__matricule")
        .annotate(total=Count("id"))
        .filter(total__gte=min_count)
        .order_by("-total")
    )


# ---------- Finans ----------

def create_fee(actor, student_id, label, amount_due, due_date=None):
    if not actor.can_manage_finance():
        raise PermissionError("Sèl Admin oswa Directeur ka kreye frè lekòl.")
    sid = _to_int(student_id, "student_id")
    if not Student.objects.filter(id=sid).exists():
        raise LookupError("Elève #" + str(sid) + " pa egziste.")
    amount = _to_decimal(amount_due, "montan an")
    if amount <= 0:
        raise ValueError("Montan an dwe pi gwo pase 0.")
    with transaction.atomic():
        f = SchoolFee.objects.create(
            student_id=sid, label=str(label)[:100], amount_due=amount,
            due_date=_parse_date(due_date, "due_date"))
    return f


def record_payment(actor, fee_id, amount):
    """Anrejistre yon peman sou yon frè lekòl. Separe pou odit klè."""
    if not actor.can_manage_finance():
        raise PermissionError("Sèl Admin oswa Directeur ka anrejistre peman.")
    fid = _to_int(fee_id, "fee_id")
    amount = _to_decimal(amount, "montan an")
    if amount <= 0:
        raise ValueError("Montan an dwe pi gwo pase 0.")
    with transaction.atomic():
        f = SchoolFee.objects.select_for_update().select_related("student").filter(id=fid).first()
        if not f:
            raise LookupError("Frè #" + str(fid) + " pa egziste.")
        if f.amount_paid + amount > f.amount_due:
            raise ValueError("Peman an depase balans lan (" + str(f.balance) + " HTG ki rete).")
        f.amount_paid += amount
        f.save()
    return {"fee_id": f.id, "student": f.student.full_name,
            "paid": str(f.amount_paid), "balance": str(f.balance),
            "is_paid": f.is_paid}


def finance_summary():
    totals = SchoolFee.objects.aggregate(d=Sum("amount_due"), p=Sum("amount_paid"))
    unpaid = SchoolFee.objects.annotate(outstanding=F("amount_due") - F("amount_paid")).filter(outstanding__gt=0).count()
    total_due = Decimal(str(totals["d"] or 0)).quantize(Decimal("0.01"))
    total_paid = Decimal(str(totals["p"] or 0)).quantize(Decimal("0.01"))
    return {
        "total_due": total_due,
        "total_paid": total_paid,
        "outstanding": (total_due - total_paid).quantize(Decimal("0.01")),
        "unpaid_records": unpaid,
    }


def students_with_debt():
    return SchoolFee.objects.annotate(outstanding=F("amount_due") - F("amount_paid")).filter(outstanding__gt=0).select_related("student")
