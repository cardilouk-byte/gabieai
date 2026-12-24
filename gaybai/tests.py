"""Tès otomatik GAYB AI + modil lekòl la.

Kouri:  python manage.py test
Tès sa yo sèvi ak bazdone tès (pa janm done reyèl elèv yo).

V5: nouvo tès pou Memory, nouvo zouti (matyè, nòt, absans, frè, peman,
biletèn, elèv difikilte), verifikasyon aksyon konfime, ak kòd HTTP API yo.
"""

import json
import inspect
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from school.models import AcademicYear, Classroom, SchoolFee, Student, Subject, Teacher
from school.services import finance_summary, school_stats, student_average

User = get_user_model()


class BaseTest(TestCase):
    def setUp(self):
        self.year = AcademicYear.objects.create(name="2026-2027", is_current=True)
        self.admin = User.objects.create_user(
            username="admin", password="test1234!", role="admin", is_staff=True)
        self.secretary = User.objects.create_user(
            username="secretaire", password="test1234!", role="secretaire")
        self.parent = User.objects.create_user(
            username="parent", password="test1234!", role="parent")
        self.cls = Classroom.objects.create(name="6e A", level="Fondamental 6", academic_year=self.year)
        self.math = Subject.objects.create(name="Mathématiques", code="MATH", coefficient=2)
        self.student = Student.objects.create(
            first_name="Marie", last_name="Jean", gender="F", classroom=self.cls,
            academic_year=self.year)
        self.client = Client()


class SchoolServicesTest(BaseTest):
    def test_matricule_auto(self):
        self.assertTrue(self.student.matricule.startswith("SM-2026-"))

    def test_stats(self):
        s = school_stats()
        self.assertEqual(s["students"], 1)
        self.assertEqual(s["girls"], 1)
        self.assertEqual(s["boys"], 0)

    def test_average(self):
        other_subject = Subject.objects.create(name="Sciences", code="SCI", coefficient=1)
        self.student.grades.create(subject=self.math, period="T1", score=80)
        self.student.grades.create(subject=other_subject, period="T1", score=90)
        result = student_average(self.student, "T1")
        self.assertEqual(result["average"], 85.0)

    def test_finance(self):
        SchoolFee.objects.create(student=self.student, label="Scolarité T1",
                                 amount_due=5000, amount_paid=2000)
        f = finance_summary()
        self.assertEqual(str(f["outstanding"]), "3000.00")
        self.assertEqual(f["unpaid_records"], 1)

    def test_create_student_bad_gender(self):
        from school.services import create_student
        with self.assertRaises(ValueError):
            create_student(self.admin, {"first_name": "X", "last_name": "Y", "gender": "Z"})

    def test_create_student_bad_birth_date(self):
        from school.services import create_student
        with self.assertRaises(ValueError):
            create_student(self.admin, {"first_name": "X", "last_name": "Y",
                                        "gender": "F", "birth_date": "31-12-2015"})


class LoginTest(BaseTest):
    """Tout wòl ki aktif ka konekte sou pòtay la, san is_staff."""

    def test_secretary_can_login(self):
        self.assertTrue(self.client.login(username="secretaire", password="test1234!"))
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)

    def test_parent_can_login(self):
        self.assertTrue(self.client.login(username="parent", password="test1234!"))
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)

    def test_login_page(self):
        r = self.client.get("/kont/konekte/")
        self.assertEqual(r.status_code, 200)


class PermissionTest(BaseTest):
    def test_parent_cannot_create_student(self):
        from gaybai import tools
        result = tools.execute_tool(self.parent, "create_student",
                                    {"first_name": "X", "last_name": "Y", "gender": "F"})
        self.assertFalse(result["ok"])
        self.assertIn("otorizasyon", result["error"])

    # Konfidansyalite: paran/elèv pa ka chèche done timoun via GAYB AI.
    def test_parent_cannot_search_students(self):
        from gaybai import tools
        result = tools.execute_tool(self.parent, "search_students", {"term": "Jean"})
        self.assertFalse(result["ok"])

    def test_eleve_cannot_get_averages(self):
        from gaybai import tools
        result = tools.execute_tool(self.parent, "student_average",
                                    {"student_id": self.student.id})
        self.assertFalse(result["ok"])

    def test_parent_cannot_see_bulletin(self):
        """V5: biletèn se done timoun — paran pa gen dwa wè l."""
        from gaybai import tools
        result = tools.execute_tool(self.parent, "student_bulletin",
                                    {"student_id": self.student.id})
        self.assertFalse(result["ok"])

    def test_teacher_can_search_students(self):
        from gaybai import tools
        prof = User.objects.create_user(username="prof5", password="test1234!", role="professeur")
        result = tools.execute_tool(prof, "search_students", {"term": "Jean"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"][0]["nom"], "Marie Jean")

    def test_audit_logged_on_refusal(self):
        from gaybai import tools
        from gaybai.models import AuditLog
        tools.execute_tool(self.parent, "create_student", {})
        self.assertTrue(AuditLog.objects.filter(status="refused", action="create_student").exists())

    def test_admin_can_create_teacher(self):
        from gaybai import tools
        result = tools.execute_tool(self.admin, "create_teacher",
                                    {"username": "prof1", "first_name": "Pierre",
                                     "last_name": "Louis"}, confirmed=True)
        self.assertTrue(result["ok"])
        self.assertTrue(User.objects.filter(username="prof1", role="professeur").exists())

    def test_create_teacher_duplicate_username(self):
        from gaybai import tools
        r = tools.execute_tool(self.admin, "create_teacher",
                               {"username": "admin", "first_name": "A", "last_name": "B"},
                               confirmed=True)
        self.assertFalse(r["ok"])

    def test_secretary_cannot_create_teacher(self):
        from gaybai import tools
        result = tools.execute_tool(self.secretary, "create_teacher",
                                    {"username": "prof2", "first_name": "A", "last_name": "B"},
                                    confirmed=True)
        self.assertFalse(result["ok"])

    def test_teacher_cannot_create_fee(self):
        """Frè lekòl: sèl directeur+ (can_manage_finance)."""
        from gaybai import tools
        prof = User.objects.create_user(username="prof7", password="test1234!", role="professeur")
        result = tools.execute_tool(prof, "create_fee",
                                    {"student_id": self.student.id, "label": "T1",
                                     "amount_due": 1000}, confirmed=True)
        self.assertFalse(result["ok"])


class ConfirmationTest(BaseTest):
    """Aksyon ki chanje done mande konfimasyon iman (CONFIRMATION_TOOLS)."""

    def test_tool_waits_for_confirmation(self):
        from gaybai import tools
        result = tools.execute_tool(self.admin, "create_student",
                                    {"first_name": "Ti", "last_name": "Moun", "gender": "F"})
        self.assertTrue(result["needs_confirmation"])
        self.assertFalse(Student.objects.filter(last_name="Moun").exists())

    def test_tool_executes_after_confirmation(self):
        from gaybai import tools
        args = {"first_name": "Ti", "last_name": "Moun", "gender": "F"}
        r1 = tools.execute_tool(self.admin, "create_student", args)
        self.assertTrue(r1["needs_confirmation"])
        r2 = tools.execute_tool(self.admin, "create_student", args, confirmed=True)
        self.assertTrue(r2["ok"])
        self.assertTrue(Student.objects.filter(last_name="Moun").exists())

    def test_new_write_tools_require_confirmation(self):
        """V5: nòt, absans, frè, peman mande konfimasyon tou."""
        from gaybai import tools
        for name, args in (
            ("save_grade", {"student_id": 1, "subject_id": 1, "period": "T1", "score": 80}),
            ("save_attendance", {"student_id": 1, "date": "2026-12-10", "kind": "absence"}),
            ("create_fee", {"student_id": 1, "label": "T1", "amount_due": 1000}),
            ("record_payment", {"fee_id": 1, "amount": 500}),
        ):
            result = tools.execute_tool(self.admin, name, args)
            self.assertTrue(result["needs_confirmation"], name)

    def test_agent_confirmation_flow(self):
        payloads = [
            json.dumps({"tool": "create_student",
                        "arguments": {"first_name": "Ana", "last_name": "Pierre", "gender": "F"}}),
            json.dumps({"reply": "Mwen mande konfimasyon."}),
        ]
        seq = iter(payloads)
        with mock.patch("gaybai.agent.llm.chat", side_effect=lambda m: next(seq)):
            self.client.force_login(self.admin)
            r = self.client.post("/gayb/chat/",
                                 {"message": "Kreye yon elèv: Ana Pierre, fi"},
                                 content_type="application/json")
            data = r.json()
            self.assertIn("Konfime", data["reply"])
            self.assertFalse(Student.objects.filter(last_name="Pierre").exists())
        # Itilizatè a konfime → egzekisyon + verifikasyon nan bazdone a
        r = self.client.post("/gayb/chat/", {"message": "wi"}, content_type="application/json")
        data = r.json()
        self.assertEqual(data["mode"], "confirmed")
        self.assertTrue(Student.objects.filter(last_name="Pierre").exists())
        self.assertIn("Verifye nan bazdone a", data["reply"])

    def test_rejection_cancels_pending(self):
        payloads = [
            json.dumps({"tool": "create_student",
                        "arguments": {"first_name": "Ana", "last_name": "Pierre", "gender": "F"}}),
            json.dumps({"reply": "Mwen mande konfimasyon."}),
            json.dumps({"reply": "Dakò, mwen anile."}),
        ]
        seq = iter(payloads)
        with mock.patch("gaybai.agent.llm.chat", side_effect=lambda m: next(seq)):
            self.client.force_login(self.admin)
            self.client.post("/gayb/chat/", {"message": "Kreye elèv Ana Pierre"},
                             content_type="application/json")
            r = self.client.post("/gayb/chat/", {"message": "non, anile"},
                                 content_type="application/json")
            self.assertEqual(r.json()["mode"], "online")
            self.assertFalse(Student.objects.filter(last_name="Pierre").exists())

    def test_new_pending_replaces_old(self):
        """Yon sèl aksyon ki tann pa itilizatè: nouvo demann anile ansyen an."""
        from gaybai import tools
        from gaybai.models import PendingAction
        tools.execute_tool(self.admin, "create_student",
                           {"first_name": "A", "last_name": "B", "gender": "F"})
        payloads = [
            json.dumps({"tool": "create_subject", "arguments": {"name": "Chimie", "code": "CHM"}}),
            json.dumps({"reply": "Mwen mande konfimasyon."}),
        ]
        seq = iter(payloads)
        with mock.patch("gaybai.agent.llm.chat", side_effect=lambda m: next(seq)):
            self.client.force_login(self.admin)
            self.client.post("/gayb/chat/", {"message": "Kreye matyè Chimie CHM"},
                             content_type="application/json")
        self.assertEqual(PendingAction.objects.filter(user=self.admin).count(), 1)
        self.assertEqual(PendingAction.objects.first().tool, "create_subject")


class AgentTest(BaseTest):
    """Tès ajan GAYB AI ak yon modèl moke (pa gen bezwen kle API pou teste)."""

    def _mock_llm(self, payloads):
        seq = iter(payloads)
        return mock.patch("gaybai.agent.llm.chat", side_effect=lambda m: next(seq))

    def test_stats_question(self):
        payloads = [
            json.dumps({"tool": "get_school_stats", "arguments": {}}),
            json.dumps({"reply": "Lekòl la gen 1 elèv enskri."}),
        ]
        with self._mock_llm(payloads):
            self.client.force_login(self.admin)
            r = self.client.post("/gayb/chat/", {"message": "Konbyen elèv lekòl la genyen?"},
                                 content_type="application/json")
        data = r.json()
        self.assertEqual(data["mode"], "online")
        self.assertIn("1 elèv", data["reply"])
        self.assertEqual(data["tool_results"][0]["result"]["result"]["students"], 1)

    def test_local_fallback_without_llm(self):
        with mock.patch("gaybai.agent.llm.chat", side_effect=ConnectionError("no network")):
            self.client.force_login(self.admin)
            r = self.client.post("/gayb/chat/",
                                 {"message": "Konbyen elèv genyen?"}, content_type="application/json")
        data = r.json()
        self.assertEqual(data["mode"], "local")
        self.assertIn("Mòd lokal", data["reply"])

    def test_chat_requires_login(self):
        r = self.client.post("/gayb/chat/", {"message": "hi"}, content_type="application/json")
        self.assertEqual(r.status_code, 403)

    def test_invalid_tool_payload_retries_then_replies(self):
        """JSON valab men estrikti pa bon: modèl la reeseye, pa gen krash."""
        payloads = [
            json.dumps({"tool": "zouti_pa_egziste", "arguments": {}}),
            json.dumps({"reply": "Mwen pa jwenn zouti sa a."}),
        ]
        with self._mock_llm(payloads):
            self.client.force_login(self.admin)
            r = self.client.post("/gayb/chat/", {"message": "Fè yon bagay"},
                                 content_type="application/json")
        data = r.json()
        self.assertEqual(data["mode"], "online")
        self.assertIn("pa jwenn zouti", data["reply"])

    def test_bad_arguments_type_retried(self):
        payloads = [
            json.dumps({"tool": "search_students", "arguments": {"term": 12345}}),
            json.dumps({"reply": "Mwen bezwen yon tèks."}),
        ]
        with self._mock_llm(payloads):
            self.client.force_login(self.admin)
            r = self.client.post("/gayb/chat/", {"message": "Chèche elèv"},
                                 content_type="application/json")
        data = r.json()
        self.assertEqual(data["mode"], "online")


class ValidationTest(BaseTest):
    """Tès pou koreksyon validasyon (update_student, assign_teacher)."""

    def test_update_student_bad_classroom(self):
        from school.services import update_student
        with self.assertRaises(LookupError):
            update_student(self.admin, self.student.id, {"classroom_id": 9999})

    def test_update_student_bad_type(self):
        from school.services import update_student
        with self.assertRaises(ValueError):
            update_student(self.admin, self.student.id, {"classroom_id": "abc"})

    def test_assign_unknown_teacher(self):
        from school.services import assign_teacher_to_class
        with self.assertRaises(LookupError):
            assign_teacher_to_class(self.admin, 9999, self.cls.id)

    def test_assign_real_teacher(self):
        from school.services import assign_teacher_to_class
        t = Teacher.objects.create(user=User.objects.create_user(
            username="prof9", password="test1234!", role="professeur"))
        c = assign_teacher_to_class(self.admin, t.id, self.cls.id)
        self.assertEqual(c.main_teacher_id, t.id)


class GestionApiTest(BaseTest):
    """Tès ekran jesyon: nòt, absans, peman. Erè sèvis = 400/403/404, PA 500."""

    def test_gestion_page(self):
        self.client.force_login(self.admin)
        r = self.client.get("/jesyon/")
        self.assertEqual(r.status_code, 200)

    def test_grade_screen(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/grades/save/", {
            "student_id": self.student.id, "subject_id": self.math.id,
            "period": "T1", "score": 85}, content_type="application/json")
        self.assertEqual(r.json()["ok"], True)
        self.assertTrue(self.student.grades.filter(score=85).exists())

    def test_grade_invalid_score_is_400(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/grades/save/", {
            "student_id": self.student.id, "subject_id": self.math.id,
            "period": "T1", "score": 150}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_grade_unknown_student_is_404(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/grades/save/", {
            "student_id": 99999, "subject_id": self.math.id,
            "period": "T1", "score": 85}, content_type="application/json")
        self.assertEqual(r.status_code, 404)

    def test_attendance_screen(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/attendance/save/", {
            "student_id": self.student.id, "date": "2026-12-10",
            "kind": "absence", "justified": False}, content_type="application/json")
        self.assertEqual(r.json()["ok"], True)
        self.assertTrue(self.student.attendance.filter(kind="absence").exists())

    def test_attendance_bad_date_is_400(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/attendance/save/", {
            "student_id": self.student.id, "date": "10-12-2026",
            "kind": "absence"}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_fee_and_payment(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/fees/create/", {
            "student_id": self.student.id, "label": "Scolarité T1",
            "amount_due": 5000}, content_type="application/json")
        fee_id = r.json()["result"]["fee_id"]
        r = self.client.post("/api/fees/pay/", {
            "fee_id": fee_id, "amount": 2000}, content_type="application/json")
        data = r.json()
        self.assertEqual(data["ok"], True)
        self.assertEqual(data["result"]["balance"], "3000.00")
        # Peman ki depase balans lan dwe refize ak 400 (donn invalide), pa 500
        r = self.client.post("/api/fees/pay/", {
            "fee_id": fee_id, "amount": 9999}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_parent_blocked_from_gestion_api(self):
        self.client.force_login(self.parent)
        r = self.client.post("/api/grades/save/", {}, content_type="application/json")
        self.assertEqual(r.status_code, 403)


class MemoryTest(BaseTest):
    """V5 - GAYB Memory: sonje, retwouve, bliye."""

    def test_learn_and_recall(self):
        from gaybai import memory
        memory.learn(self.admin, "Pwojè labo a fini nan mas 2027", kind="explicit")
        res = memory.recall(self.admin, "kilè labo a fini?", limit=3)
        self.assertTrue(any("labo" in m for m in res))

    def test_learn_no_duplicate(self):
        from gaybai import memory
        memory.learn(self.admin, "Klas 7e A louvri nan septanm")
        r1 = memory.learn(self.admin, "Klas 7e A louvri nan septanm")
        self.assertFalse(r1["created"])

    def test_recall_isolated_per_user(self):
        from gaybai import memory
        memory.learn(self.admin, "Sekrè admin a")
        self.assertEqual(memory.recall(self.parent, "sekrè", limit=5), [])

    def test_forget_and_clear(self):
        from gaybai import memory
        memory.learn(self.admin, "Reyinyon lendi 8è")
        self.assertEqual(memory.forget(self.admin, "Reyinyon"), 1)
        memory.learn(self.admin, "A")
        memory.learn(self.admin, "B")
        self.assertEqual(memory.clear(self.admin), 2)

    def test_remember_fact_tool(self):
        from gaybai import tools
        from gaybai.models import GaybMemory
        r = tools.execute_tool(self.admin, "remember_fact",
                               {"content": "Direktè a pito rapò chak vandredi"}, confirmed=True)
        self.assertTrue(r["ok"])
        self.assertTrue(GaybMemory.objects.filter(kind="explicit").exists())

    def test_memory_injected_in_conversation(self):
        from gaybai import memory
        memory.learn(self.admin, "Pwojè kanteen lan: budje 50000 HTG", kind="context")
        payloads = [json.dumps({"reply": "Dakò."})]
        captured = {}
        def fake_chat(messages):
            captured["system"] = messages[0]["content"]
            return next(iter(payloads))
        with mock.patch("gaybai.agent.llm.chat", side_effect=fake_chat):
            self.client.force_login(self.admin)
            self.client.post("/gayb/chat/", {"message": "Kite nou pale de kanteen an"},
                             content_type="application/json")
        self.assertIn("MEMWA", captured["system"])
        self.assertIn("kanteen", captured["system"])


class NewToolsTest(BaseTest):
    """V5 - Nouvo zouti jesyon."""

    def test_create_subject(self):
        from gaybai import tools
        r = tools.execute_tool(self.secretary, "create_subject",
                               {"name": "Fisik", "code": "PHY", "coefficient": 2},
                               confirmed=True)
        self.assertTrue(r["ok"])
        self.assertTrue(Subject.objects.filter(code="PHY").exists())

    def test_create_subject_bad_coefficient(self):
        from gaybai import tools
        r = tools.execute_tool(self.secretary, "create_subject",
                               {"name": "X", "code": "X1", "coefficient": 99},
                               confirmed=True)
        self.assertFalse(r["ok"])

    def test_save_grade_and_bulletin(self):
        from gaybai import tools
        r = tools.execute_tool(self.admin, "save_grade",
                               {"student_id": self.student.id, "subject_id": self.math.id,
                                "period": "T1", "score": 85}, confirmed=True)
        self.assertTrue(r["ok"])
        prof = User.objects.create_user(username="profb", password="test1234!", role="professeur")
        b = tools.execute_tool(prof, "student_bulletin",
                               {"student_id": self.student.id, "period": "T1"})
        self.assertTrue(b["ok"])
        self.assertEqual(b["result"]["student"], "Marie Jean")
        self.assertEqual(str(b["result"]["average"]), "85.00")

    def test_save_grade_out_of_range(self):
        from gaybai import tools
        r = tools.execute_tool(self.admin, "save_grade",
                               {"student_id": self.student.id, "subject_id": self.math.id,
                                "period": "T1", "score": 120}, confirmed=True)
        self.assertFalse(r["ok"])

    def test_save_attendance(self):
        from gaybai import tools
        r = tools.execute_tool(self.admin, "save_attendance",
                               {"student_id": self.student.id, "date": "2026-12-10",
                                "kind": "retard"}, confirmed=True)
        self.assertTrue(r["ok"])

    def test_fee_payment_tools(self):
        from gaybai import tools
        r = tools.execute_tool(self.admin, "create_fee",
                               {"student_id": self.student.id, "label": "T1",
                                "amount_due": 3000}, confirmed=True)
        self.assertTrue(r["ok"])
        fee_id = r["result"]["fee_id"]
        p = tools.execute_tool(self.admin, "record_payment",
                               {"fee_id": fee_id, "amount": 3000}, confirmed=True)
        self.assertTrue(p["ok"])
        self.assertEqual(p["result"]["is_paid"], True)

    def test_struggling_students(self):
        from gaybai import tools
        self.student.grades.create(subject=self.math, period="T1", score=30)
        r = tools.execute_tool(self.admin, "struggling_students", {"threshold": 50})
        self.assertTrue(r["ok"])
        self.assertEqual(r["result"][0]["matricule"], self.student.matricule)

    def test_list_tools_read_only(self):
        from gaybai import tools
        r = tools.execute_tool(self.parent, "list_classrooms", {})
        self.assertTrue(r["ok"])  # non imen, pa done timoun
        r2 = tools.execute_tool(self.parent, "list_teachers", {})
        self.assertFalse(r2["ok"])


class SecurityFixTest(BaseTest):
    """Korèksyon sekirite: odit konfimasyon + pwoteksyon API elèv."""

    def test_confirmed_action_writes_audit(self):
        from gaybai import tools
        from gaybai.models import AuditLog
        args = {"first_name": "Ti", "last_name": "Moun", "gender": "F"}
        r1 = tools.execute_tool(self.admin, "create_student", args)
        self.assertTrue(r1["needs_confirmation"])
        r2 = tools.execute_tool(self.admin, "create_student", args, confirmed=True)
        self.assertTrue(r2["ok"])
        self.assertTrue(AuditLog.objects.filter(action="create_student", status="ok").exists())

    def test_parent_blocked_from_students_api(self):
        self.client.force_login(self.parent)
        r = self.client.get("/api/students/")
        self.assertEqual(r.status_code, 403)

    def test_teacher_can_use_students_api(self):
        prof = User.objects.create_user(username="profapi", password="test1234!", role="professeur")
        self.client.force_login(prof)
        r = self.client.get("/api/students/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["students"][0]["matricule"], self.student.matricule)

    def test_csrf_not_exempt(self):
        from gaybai import views as gviews
        from school import views as sviews
        for v in (gviews.chat, sviews.api_save_grade, sviews.api_save_attendance,
                  sviews.api_create_fee, sviews.api_record_payment):
            src = inspect.getsource(v)
            self.assertNotIn("csrf_exempt", src)


class RobustnessTest(BaseTest):
    """Otantifikasyon sou POST API + jesyon JSON pa valab."""

    def test_anonymous_post_grade_not_500(self):
        r = self.client.post("/api/grades/save/", {}, content_type="application/json")
        self.assertIn(r.status_code, (302, 403))  # login redirect oswa 403, PA 500

    def test_anonymous_post_all_apis_not_500(self):
        for u in ("/api/attendance/save/", "/api/fees/create/", "/api/fees/pay/"):
            r = self.client.post(u, {}, content_type="application/json")
            self.assertIn(r.status_code, (302, 403), u)

    def test_invalid_json_grade(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/grades/save/", b"{no es json", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("JSON", r.json()["error"])

    def test_invalid_json_chat(self):
        self.client.force_login(self.admin)
        r = self.client.post("/gayb/chat/", b"{{{", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_json_list_body_rejected(self):
        self.client.force_login(self.admin)
        r = self.client.post("/gayb/chat/", b"[1,2,3]", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_login_required_on_post_apis(self):
        from school import views as sviews
        for v in (sviews.api_save_grade, sviews.api_save_attendance,
                  sviews.api_create_fee, sviews.api_record_payment):
            self.assertIn("login_required", inspect.getsource(v))


class ActionSafetyTest(BaseTest):
    """Pakè 8: pa gen fo siksè, pa gen done pèsonèl nan memwa."""

    def test_memory_never_stores_personal_data(self):
        from gaybai import agent
        from gaybai.models import GaybMemory
        agent._learn_action(
            self.secretary, "create_student",
            {"first_name": "Marie", "last_name": "Jean", "phone": "37123456",
             "parent_name": "Rose", "classe": "6e A"},
            "✔ Verifye nan bazdone a.")
        texts = " ".join(m.content for m in GaybMemory.objects.all())
        self.assertNotIn("Marie", texts)
        self.assertNotIn("Jean", texts)
        self.assertNotIn("37123456", texts)
        self.assertNotIn("Rose", texts)
        self.assertIn("6e A", texts)

    def test_confirmation_never_reports_false_success(self):
        from gaybai import agent
        from gaybai.models import PendingAction
        PendingAction.objects.create(
            user=self.secretary, tool="create_student",
            arguments=json.dumps({"first_name": "X", "last_name": "Y", "gender": "F"}))
        with mock.patch.object(agent.tools, "execute_tool",
                               return_value={"ok": True, "result": {}}):
            out = agent._try_confirm_pending(self.secretary, "wi")
        self.assertIsNotNone(out)
        # Rezilta a di "ok" men verifikasyon bazdone a PA JWENN elèv la:
        # GAYB pa dwe deklare siksè.
        self.assertIn("PA KA VERIFYE", out["reply"])

    def test_assign_teacher_verification_checks_right_teacher(self):
        from gaybai import agent
        self.cls.main_teacher = None
        self.cls.save()
        verif = agent._verify_action(
            self.secretary, "assign_teacher_to_class",
            {"classe": "6e A", "professeur": "pwof.mister"});
        self.assertIn("PA JWENN", verif)


# ==================== V8 PROFESSIONAL ====================

class ActionStatusTest(BaseTest):
    """V8 A: estatuts SUCCESS / FAILED / PENDING / UNVERIFIED."""

    def _pending(self, tool, args):
        from gaybai.models import PendingAction
        return PendingAction.objects.create(
            user=self.secretary, tool=tool, arguments=json.dumps(args))

    def test_success_only_when_db_verification_passes(self):
        from gaybai import agent
        self.student.matricule = "SM-TEST-0001"
        self.student.save()
        self._pending("create_student", {"first_name": "X", "last_name": "Y", "gender": "F"})
        with mock.patch.object(agent.tools, "execute_tool",
                               return_value={"ok": True, "result": {"matricule": "SM-TEST-0001"}}):
            out = agent._try_confirm_pending(self.secretary, "wi")
        self.assertEqual(out["status"], "SUCCESS")
        self.assertIn("[SUCCESS]", out["reply"])

    def test_empty_result_is_unverified_never_success(self):
        from gaybai import agent
        self._pending("list_teachers", {})
        with mock.patch.object(agent.tools, "execute_tool",
                               return_value={"ok": True, "result": {}}):
            out = agent._try_confirm_pending(self.secretary, "wi")
        self.assertEqual(out["status"], "UNVERIFIED")
        self.assertIn("[UNVERIFIED]", out["reply"])

    def test_failed_action_is_never_learned(self):
        from gaybai import agent
        from gaybai.models import GaybMemory
        self._pending("create_student", {"first_name": "X", "last_name": "Y", "gender": "F"})
        with mock.patch.object(agent.tools, "execute_tool",
                               return_value={"ok": False, "error": "pa mache"}):
            out = agent._try_confirm_pending(self.secretary, "wi")
        self.assertEqual(out["status"], "FAILED")
        self.assertEqual(GaybMemory.objects.filter(kind="action").count(), 0)

    def test_unverified_action_is_never_learned(self):
        from gaybai import agent
        from gaybai.models import GaybMemory
        self._pending("list_teachers", {})
        with mock.patch.object(agent.tools, "execute_tool",
                               return_value={"ok": True, "result": {}}):
            agent._try_confirm_pending(self.secretary, "wi")
        self.assertEqual(GaybMemory.objects.filter(kind="action").count(), 0)


class AssignTeacherExactnessTest(BaseTest):
    """V8 B: verifikasyon egzat ak anpil pwofesè ak anpil klas."""

    def _teacher(self, username):
        u = User.objects.create_user(username=username, password="test1234!", role="professeur")
        return Teacher.objects.create(user=u, specialty="Math")

    def test_wrong_teacher_detected(self):
        from gaybai import agent
        from school import services as svc
        t1, t2 = self._teacher("prof1"), self._teacher("prof2")
        c2 = Classroom.objects.create(name="5e B", level="Fondamental 5", academic_year=self.year)
        svc.assign_teacher_to_class(self.admin, t1.id, c2.id)
        v = agent._verify_action(self.admin, "assign_teacher_to_class",
                                 {"teacher_id": t2.id, "classroom_id": c2.id}, {"result": {}})
        self.assertIn("PA VERIFYE", v)

    def test_right_teacher_confirmed(self):
        from gaybai import agent
        from school import services as svc
        t1 = self._teacher("prof1")
        c2 = Classroom.objects.create(name="5e B", level="Fondamental 5", academic_year=self.year)
        svc.assign_teacher_to_class(self.admin, t1.id, c2.id)
        v = agent._verify_action(self.admin, "assign_teacher_to_class",
                                 {"teacher_id": t1.id, "classroom_id": c2.id}, {"result": {}})
        self.assertNotIn("PA VERIFYE", v)
        self.assertIn("prof1", v)

    def test_missing_class_or_teacher_refused(self):
        from gaybai import agent
        v = agent._verify_action(self.admin, "assign_teacher_to_class",
                                 {"teacher_id": 99999, "classroom_id": 99999}, {"result": {}})
        self.assertIn("PA VERIFYE", v)


class DashboardRoleTest(BaseTest):
    """V8 C: pèmisyon dashboard pa wòl."""

    def _dash(self, user):
        self.client.force_login(user)
        r = self.client.get("/gayb/dashboard/")
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_parent_gets_no_tasks(self):
        d = self._dash(self.parent)
        self.assertEqual(d["role"], "parent")
        self.assertEqual(d["tasks"], [])

    def test_directeur_sees_debt_task(self):
        directeur = User.objects.create_user(username="dir1", password="test1234!", role="directeur")
        SchoolFee.objects.create(student=self.student, label="Scolarité T1",
                                 amount_due=5000, amount_paid=0)
        d = self._dash(directeur)
        self.assertTrue(any("frè" in t for t in d["tasks"]))

    def test_professeur_no_finance_task(self):
        prof = User.objects.create_user(username="prof1", password="test1234!", role="professeur")
        SchoolFee.objects.create(student=self.student, label="Scolarité T1",
                                 amount_due=5000, amount_paid=0)
        d = self._dash(prof)
        self.assertFalse(any("frè lekòl ki pa peye" in t for t in d["tasks"]))

    def test_dashboard_requires_login(self):
        self.client.logout()
        r = self.client.get("/gayb/dashboard/")
        self.assertEqual(r.status_code, 403)


class MemoryPrivacyV8Test(BaseTest):
    """V8 D: done pèsonèl kache nan fraz òdinè tou dwe maske."""

    def test_sanitize_masks_personal_data_in_free_text(self):
        from gaybai import memory
        t = memory.sanitize("Rele manman l sou 37123456 oswa mari@exemple.com, "
                            "matricule SM-2026-0001")
        self.assertNotIn("37123456", t)
        self.assertNotIn("mari@exemple.com", t)
        self.assertNotIn("SM-2026-0001", t)
        self.assertIn("[TELEFON EFASE]", t)

    def test_sanitize_never_stores_secrets(self):
        from gaybai import memory
        t = memory.sanitize("modpas: hunter2, api_key: sk_abc123")
        self.assertNotIn("hunter2", t)
        self.assertNotIn("sk_abc123", t)

    def test_learn_action_sanitizes_free_text_values(self):
        from gaybai import agent
        from gaybai.models import GaybMemory
        agent._learn_action(self.secretary, "update_student",
                            {"note_libre": "kontak paran: 37123456"},
                            "ok")
        texts = " ".join(m.content for m in GaybMemory.objects.all())
        self.assertNotIn("37123456", texts)

    def test_secret_keys_never_reach_memory(self):
        from gaybai import agent
        from gaybai.models import GaybMemory
        agent._learn_action(self.secretary, "remember_fact",
                            {"api_key": "sk_topsecret", "content": "kite sa"},
                            "ok")
        texts = " ".join(m.content for m in GaybMemory.objects.all())
        self.assertNotIn("sk_topsecret", texts)


class ProviderTest(BaseTest):
    def test_ollama_is_used_without_cloud_key(self):
        from gaybai import llm
        with self.settings(AI_PROVIDER="ollama", MISTRAL_API_KEY=""):
            with mock.patch.object(llm, "_ollama", return_value="local") as local, mock.patch.object(llm, "_mistral") as cloud:
                self.assertEqual(llm.chat([]), "local")
                local.assert_called_once()
                cloud.assert_not_called()

    def test_mistral_without_key_falls_back_to_ollama(self):
        from gaybai import llm
        with self.settings(AI_PROVIDER="mistral", MISTRAL_API_KEY=""):
            with mock.patch.object(llm, "_ollama", return_value="local") as local, mock.patch.object(llm, "_mistral") as cloud:
                self.assertEqual(llm.chat([]), "local")
                local.assert_called_once()
                cloud.assert_not_called()

    def test_online_check_does_not_call_cloud_without_key(self):
        from gaybai import llm
        with self.settings(MISTRAL_API_KEY=""):
            with mock.patch.object(llm.requests, "get") as get:
                self.assertFalse(llm.is_online())
                get.assert_not_called()
