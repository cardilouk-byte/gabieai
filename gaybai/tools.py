"""Rejis tout ZOUTI GAYB AI ka itilize.

Chak zouti = yon fonksyon reyèl nan school.services.py.
GAYB AI pa gen dwa ekri SQL ni kòd Python lib: li sèlman rele zouti sa yo,
e `execute_tool` verifye pèmisyon itilizatè a anvan chak egzekisyon.

Konfidansyalite: zouti ki ekspoze done timoun yo mande omwen wòl
professeur. Paran ak elèv pa ka chèche done lòt timoun.

Konfimasyon iman: zouti ki chanje done (CONFIRMATION_TOOLS) pa egzekite
jiskaske itilizatè a konfime. Gade agent.py pou sik konfimasyon an.

V5: nouvo zouti jesyon konplè (matyè, nòt, absans, frè, peman, biletèn,
elèv nan difikilte, lis pwofesè/klas/matyè) + zouti memwa.
"""

from school import services as svc
from school.models import Classroom

from . import audit, memory

TOOLS = [
    {
        "name": "get_school_stats",
        "description": "Sa lekòl la genyen kounye a: kantite elèv, fi, gason, pwofesè, klas. Pa gen done pèsonèl.",
        "parameters": {"type": "object", "properties": {}},
        "min_role": "any",
        "run": lambda user, args: svc.school_stats(),
    },
    {
        "name": "search_students",
        "description": "Chèche elèv pa non oswa matricule (done timoun: mande wòl pwofesè+).",
        "parameters": {
            "type": "object",
            "properties": {
                "term": {"type": "string", "description": "Non, prenon oswa matricule"},
                "classroom_id": {"type": "integer", "description": "ID klas (opsyonèl)"},
            },
        },
        "min_role": "professeur",
        "run": lambda user, args: [
            {"id": s.id, "matricule": s.matricule, "nom": s.full_name, "classe": s.classroom.name if s.classroom else None}
            for s in svc.search_students(args.get("term", ""), args.get("classroom_id"))[:20]
        ],
    },
    {
        "name": "create_student",
        "description": "Enskri yon nouvo elèv. Bezwen first_name, last_name, gender (F oswa M). Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "first_name": {"type": "string"},
                "last_name": {"type": "string"},
                "gender": {"type": "string", "enum": ["F", "M"]},
                "birth_date": {"type": "string", "description": "AAAA-MM-JJ, opsyonèl"},
                "parent_name": {"type": "string"},
                "parent_phone": {"type": "string"},
            },
            "required": ["first_name", "last_name", "gender"],
        },
        "min_role": "secretaire",
        "run": lambda user, args: {"created": True, "matricule": svc.create_student(user, args).matricule},
    },
    {
        "name": "update_student",
        "description": "Modifye fich yon elèv ki egziste deja (non, paran, klas...). Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "integer"},
                "updates": {"type": "object", "description": "Champ yo pou chanje"},
            },
            "required": ["student_id", "updates"],
        },
        "min_role": "secretaire",
        "run": lambda user, args: {"updated": True, "matricule": svc.update_student(user, args["student_id"], args["updates"]).matricule},
    },
    {
        "name": "create_teacher",
        "description": "Kreye yon kont pwofesè ak profil. Bezwen username, first_name, last_name. Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "username": {"type": "string"},
                "first_name": {"type": "string"},
                "last_name": {"type": "string"},
                "specialty": {"type": "string"},
            },
            "required": ["username", "first_name", "last_name"],
        },
        "min_role": "admin",
        "run": lambda user, args: svc.create_teacher(user, args["username"], args["first_name"], args["last_name"], args.get("specialty", "")),
    },
    {
        "name": "list_teachers",
        "description": "Lis pwofesè yo ak klas prensipal yo (wòl pwofesè+). Pa chanje anyen.",
        "parameters": {"type": "object", "properties": {}},
        "min_role": "professeur",
        "run": lambda user, args: svc.list_teachers(user),
    },
    {
        "name": "list_classrooms",
        "description": "Lis klas ane aktyèl la ak pwofesè prensipal yo. Pa chanje anyen.",
        "parameters": {"type": "object", "properties": {}},
        "min_role": "any",
        "run": lambda user, args: svc.list_classrooms(user),
    },
    {
        "name": "list_subjects",
        "description": "Lis matyè yo ak koyefisyan yo. Pa chanje anyen.",
        "parameters": {"type": "object", "properties": {}},
        "min_role": "any",
        "run": lambda user, args: svc.list_subjects(user),
    },
    {
        "name": "create_classroom",
        "description": "Kreye yon klas. Bezwen name (ex: '6e A') ak level. Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "level": {"type": "string"},
                "year_name": {"type": "string", "description": "ex: 2027-2028 (opsyonèl)"},
            },
            "required": ["name", "level"],
        },
        "min_role": "admin",
        "run": lambda user, args: {"created": True, "classe": svc.create_classroom(user, args["name"], args["level"], args.get("year_name")).name},
    },
    {
        "name": "create_subject",
        "description": "Kreye yon matyè (name, code inik, koyefisyan 1-10). Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "code": {"type": "string"},
                "coefficient": {"type": "integer", "description": "1-10 (defo 1)"},
            },
            "required": ["name", "code"],
        },
        "min_role": "secretaire",
        "run": lambda user, args: {"created": True, "matiere": svc.create_subject(user, args["name"], args["code"], args.get("coefficient", 1)).name},
    },
    {
        "name": "assign_teacher_to_class",
        "description": "Plase yon pwofesè kòm pwofesè prensipal yon klas. Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {"teacher_id": {"type": "integer"}, "classroom_id": {"type": "integer"}},
            "required": ["teacher_id", "classroom_id"],
        },
        "min_role": "admin",
        "run": lambda user, args: {"assigned": True, "teacher_id": args["teacher_id"],
                                  "classroom_id": args["classroom_id"],
                                  "classe": svc.assign_teacher_to_class(user, args["teacher_id"], args["classroom_id"]).name},
    },
    {
        "name": "student_average",
        "description": "Kalkile mwayèn yon elèv (done timoun: mande wòl pwofesè+).",
        "parameters": {
            "type": "object",
            "properties": {"student_id": {"type": "integer"}, "period": {"type": "string", "enum": ["T1", "T2", "T3"]}},
            "required": ["student_id"],
        },
        "min_role": "professeur",
        "run": lambda user, args: svc.student_average(
            svc.search_students().get(id=args["student_id"]), args.get("period")
        ),
    },
    {
        "name": "save_grade",
        "description": "Antre oswa koriye nòt yon elèv nan yon matyè (0-100). Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "integer"},
                "subject_id": {"type": "integer"},
                "period": {"type": "string", "enum": ["T1", "T2", "T3"]},
                "score": {"type": "number", "description": "Nòt ant 0 ak 100"},
            },
            "required": ["student_id", "subject_id", "period", "score"],
        },
        "min_role": "professeur",
        "run": lambda user, args: svc.save_grade(user, args["student_id"], args["subject_id"], args["period"], args["score"]),
    },
    {
        "name": "save_attendance",
        "description": "Make yon absans oswa yon reta pou yon elèv. Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "integer"},
                "date": {"type": "string", "description": "AAAA-MM-JJ"},
                "kind": {"type": "string", "enum": ["absence", "retard"]},
                "justified": {"type": "boolean"},
                "note": {"type": "string"},
            },
            "required": ["student_id", "date", "kind"],
        },
        "min_role": "professeur",
        "run": lambda user, args: svc.save_attendance(user, args["student_id"], args["date"], args["kind"], args.get("justified", False), args.get("note", "")),
    },
    {
        "name": "student_bulletin",
        "description": "Biletèn yon elèv: nòt pa matyè + mwayèn jeneral (pwofesè+). Pa chanje anyen.",
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "integer"},
                "period": {"type": "string", "enum": ["T1", "T2", "T3"]},
            },
            "required": ["student_id"],
        },
        "min_role": "professeur",
        "run": lambda user, args: svc.student_bulletin(user, args["student_id"], args.get("period")),
    },
    {
        "name": "struggling_students",
        "description": "Elèv ki gen mwayèn jeneral anba yon limit (defo 50/100; pwofesè+). Pa chanje anyen.",
        "parameters": {
            "type": "object",
            "properties": {
                "threshold": {"type": "number", "description": "Limit mwayèn (defo 50)"},
                "period": {"type": "string", "enum": ["T1", "T2", "T3"]},
            },
        },
        "min_role": "professeur",
        "run": lambda user, args: svc.struggling_students(user, args.get("threshold", 50), args.get("period")),
    },
    {
        "name": "class_performance",
        "description": "Analiz pèfòmans yon klas: mwayèn jeneral ak kantite nòt (done timoun: pwofesè+).",
        "parameters": {
            "type": "object",
            "properties": {"classroom_id": {"type": "integer"}, "period": {"type": "string", "enum": ["T1", "T2", "T3"]}},
            "required": ["classroom_id"],
        },
        "min_role": "professeur",
        "run": lambda user, args: svc.class_performance(
            Classroom.objects.get(id=args["classroom_id"]), args.get("period")
        ),
    },
    {
        "name": "repeated_absences",
        "description": "Lis elèv ki gen absans repete (done timoun: pwofesè+).",
        "parameters": {
            "type": "object",
            "properties": {"min_count": {"type": "integer"}},
        },
        "min_role": "professeur",
        "run": lambda user, args: list(svc.repeated_absences(args.get("min_count", 3))),
    },
    {
        "name": "create_fee",
        "description": "Kreye yon frè lekòl pou yon elèv (Admin/Directeur). Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "integer"},
                "label": {"type": "string"},
                "amount_due": {"type": "number", "description": "HTG"},
                "due_date": {"type": "string", "description": "AAAA-MM-JJ (opsyonèl)"},
            },
            "required": ["student_id", "label", "amount_due"],
        },
        "min_role": "directeur",
        "run": lambda user, args: {"created": True, "fee_id": svc.create_fee(user, args["student_id"], args["label"], args["amount_due"], args.get("due_date")).id},
    },
    {
        "name": "record_payment",
        "description": "Anrejistre yon peman sou yon frè lekòl (Admin/Directeur). Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {
                "fee_id": {"type": "integer"},
                "amount": {"type": "number", "description": "HTG, pa depase balans lan"},
            },
            "required": ["fee_id", "amount"],
        },
        "min_role": "directeur",
        "run": lambda user, args: svc.record_payment(user, args["fee_id"], args["amount"]),
    },
    {
        "name": "finance_summary",
        "description": "Bilan finansye: total dwe, total peye, lajan ki rete.",
        "parameters": {"type": "object", "properties": {}},
        "min_role": "directeur",
        "run": lambda user, args: {k: str(v) for k, v in svc.finance_summary().items()},
    },
    {
        "name": "students_with_debt",
        "description": "Lis elèv ki pa peye frè lekòl yo anvan.",
        "parameters": {"type": "object", "properties": {}},
        "min_role": "directeur",
        "run": lambda user, args: [
            {"elèv": f.student.full_name, "dwe": str(f.balance), "libellé": f.label}
            for f in svc.students_with_debt()[:20]
        ],
    },
    {
        "name": "remember_fact",
        "description": "Sonje yon enfòmasyon itilizatè a bay (memwa alontèm). Itilize lè itilizatè a di 'sonje' oswa 'remember'. Mande konfimasyon.",
        "parameters": {
            "type": "object",
            "properties": {"content": {"type": "string", "description": "Fè a pou sonje"}},
            "required": ["content"],
        },
        "min_role": "any",
        "run": lambda user, args: memory.learn(user, args["content"], kind="explicit"),
    },
    {
        "name": "recall_facts",
        "description": "Retwouve memwa GAYB AI ki gen rapò ak yon tèm. Pa chanje anyen.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Tèm pou chèche nan memwa a"}},
        },
        "min_role": "any",
        "run": lambda user, args: {"memories": memory.recall(user, args.get("query", ""), limit=8)},
    },
]

# Ran wòl pou konpare pèmisyon
ROLE_RANK = {"any": 0, "eleve": 0, "parent": 0, "professeur": 1, "secretaire": 2,
             "directeur": 3, "admin": 4, "superadmin": 5}

# Aksyon ki mande konfimasyon iman anvan egzekisyon (règ #3 nan README a)
CONFIRMATION_TOOLS = {"create_student", "update_student", "create_teacher",
                      "create_classroom", "create_subject", "assign_teacher_to_class",
                      "save_grade", "save_attendance", "create_fee", "record_payment",
                      "remember_fact"}


def tools_schema():
    """Schema Mistral API ap itilize pou tool calling."""
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            },
        }
        for t in TOOLS
    ]


def execute_tool(user, name, arguments, confirmed=False):
    """Egzekite yon zouti ak kontwòl pèmisyon + jounal odit.

    - Zouti nan CONFIRMATION_TOOLS pa egzekite san `confirmed=True`;
      nan ka sa a n retounen {needs_confirmation: True} san manyipe done.
    - Retounen dict {ok, result?} oswa {ok: False, error}.
    - Pa janm leve eksepsyon pou modèl la ka wè erè a epi korije l.
    """
    tool = next((t for t in TOOLS if t["name"] == name), None)
    if not tool:
        return {"ok": False, "error": f"Zouti '{name}' pa egziste."}
    user_rank = ROLE_RANK.get(getattr(user, "role", ""), 0)
    required = ROLE_RANK[tool["min_role"]]
    if tool["min_role"] != "any" and user_rank < required:
        audit.log(user, name, str(arguments)[:500], status="refused",
                  detail="Pèmisyon ensifizan")
        return {"ok": False,
                "error": f"Ou ({getattr(user, 'role', '?')}) pa gen otorizasyon pou aksyon '{name}'. "
                         f"Li mande wòl: {tool['min_role']}."}
    # Konfimasyon iman: pa egzekite jiskaske itilizatè a di wi.
    if name in CONFIRMATION_TOOLS and not confirmed:
        return {"ok": True, "needs_confirmation": True, "tool": name, "arguments": arguments}
    try:
        result = tool["run"](user, arguments or {})
    except Exception as exc:
        audit.log(user, name, str(arguments)[:500], status="failed", detail=str(exc)[:300])
        return {"ok": False, "error": str(exc)}
    audit.log(user, name, str(arguments)[:500], status="ok", detail=str(result)[:300])
    return {"ok": True, "result": result}
