"""Ajan GAYB AI: sèvo, planifikasyon, tool calling ak konfimasyon iman.

Sik la:
1. Si itilizatè a gen yon aksyon ki tann konfimasyon (PendingAction) epi
   li reponn "wi / konfime / ok", n egzekite aksyon an kounye a.
   Chak itilizatè gen SÈLMAN yon aksyon ki tann nan yon moman done:
   lè nouvo aksyon mande konfimasyon, ansyen an anile otomatikman.
2. Sinon n voye demann an bay modèl IA a ak lis zouti yo + memwa ki gen rapò.
3. Si modèl la mande yon zouti ki chanje done, tools.execute_tool pa
   egzekite l jiskaske gen konfimasyon; n anrejistre yon PendingAction
   epi GAYB AI mande itilizatè a konfime.
4. Apre egzekisyon yon aksyon ki konfime, GAYB VERIFYE rezilta a nan
   bazdone a (verifikasyon reyèl, pa asipsyon) anvan li di "siksè".
5. Tout bagay anrejistre nan Conversation + AuditLog + GaybMemory.

Validasyon JSON: yon repons modèl ki gen JSON valab men ki pa gen bon
estrikti pa fè sistèm nan tonbe. N voye yon mesaj erè estriktire bay
modèl la pou li reeseye (maksimum 5 etap).

Si modèl IA pa disponib, GAYB AI mòd lokal reponn ak rechèch dirèk nan
bazdone a pou kesyon senp yo.
"""

import json

from school.models import Attendance, Classroom, Grade, SchoolFee, Student, Subject, Teacher, User

from . import audit, llm, memory, tools
from .models import AuditLog, Conversation, GaybMemory, PendingAction

SYSTEM_PROMPT = """Ou se GAYB AI, asistan entèlijant aplikasyon SmartSchool
(École Sainte-Marie, Ayiti). Ou pale kreyòl ayisyen ak franse, ou konprann anglè.

Règ ou:
- Ou sèlman itilize zouti (tools) ki bay la pou aksè done. Pa janm envante chif.
- Pou aksyon ki chanje done (kreye, modifye), anons sa w pral fè. Sistèm nan
  ap mande itilizatè a konfime anvan egzekisyon. Pa eseye kontounen sa.
- Si yon zouti refize aksyon la pou rezon pèmisyon, di itilizatè a vrè,
  e pa eseye kontounen règ la.
- Si demann lan pa klè (ex: ou pa konnen non elèv la oswa klas la), POSE YON
  KESYON pou jwenn enfòmasyon ki manke, pa sipoze vale.
- Si ou pa gen zouti pou yon demann, di l sanserèman.
- Repons ou dwe kout, klè, ak chif ki soti nan rezilta zouti yo.
"""

CONFIRM_WORDS = ("wi", "oui", "yes", "ok", "konfime", "confirmé", "confirme", "confirmer",
                 "aprouve", "approuve", "fè l", "fe l", "go")

# Tip JSON ki akseptab pou chak tip paramèt schema
_TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool}


def _history(user, limit=20):
    msgs = Conversation.objects.filter(user=user).order_by("-id")[:limit]
    return [{"role": m.role, "content": m.content} for m in reversed(msgs)]


def _save(user, role, content):
    Conversation.objects.create(user=user, role=role, content=content)


def _local_fallback(question):
    """Mòd lokal: reponn kesyon estatistik san modèl IA distan."""
    stats = tools.TOOLS[0]["run"](None, {})
    q = question.lower()
    if any(w in q for w in ("konbyen", "elèv", "eleve", "élève", "students")):
        return (f"Mòd lokal (pa gen koneksyon modèl IA). Statistik lekòl la: "
                f"{stats['students']} elèv enskri ({stats['girls']} fi, {stats['boys']} gason), "
                f"{stats['teachers']} pwofesè, {stats['classes']} klas. "
                "Pou konvèsasyon konplè, konekte entènèt oswa demare Ollama.")
    return ("Mòd lokal: mwen pa ka trete demann konplèks sa a san modèl IA "
            "(verifye kle Mistral nan .env oswa si Ollama ap kouri). "
            "Men statistik lekòl la: " + json.dumps(stats))


def _try_confirm_pending(user, message):
    """Si itilizatè a konfime yon aksyon ki tann, egzekite l. Retounen dict oswa None.

    Chak itilizatè gen yon sèl aksyon ki tann: nou pran dènye a (pi resan an).
    """
    pending = PendingAction.objects.filter(user=user).order_by("-id").first()
    if not pending:
        return None
    if message.strip().lower() in CONFIRM_WORDS:
        PendingAction.objects.filter(id=pending.id).delete()
        try:
            args = json.loads(pending.arguments)
            if not isinstance(args, dict):
                raise ValueError("agiman yo pa yon objè")
        except (ValueError, TypeError):
            audit.log(user, f"confirm_{pending.tool}", pending.arguments[:500],
                      status="failed", detail="Agiman ki tann yo pa JSON valide.")
            return {"reply": "⚠ Aksyon ki tann lan pa gen agiman valide. Anile l epi "
                             "fè demann lan ankò.",
                    "tool_results": [], "mode": "invalid_pending"}
        result = tools.execute_tool(user, pending.tool, args, confirmed=True)
        audit.log(user, f"confirm_{pending.tool}", pending.arguments[:500],
                  status="confirmed" if result.get("ok") else "failed",
                  detail=str(result)[:300])
        if result.get("ok"):
            verification = _verify_action(user, pending.tool, args, result)
            verified = not _verification_failed(verification)
            status = "SUCCESS" if verified else "UNVERIFIED"
            # Règ V8: memwa a anrejistre aksyon an SÈLMAN lè verifikasyon an reyèl.
            if verified:
                _learn_action(user, pending.tool, args, verification)
            head = ("✅ Konfime. Mwen egzekite: " + pending.tool + ". " if verified
                    else "⚠ Aksyon lan kouri men mwen PA KA VERIFYE l nan bazdone a ("
                         + pending.tool + "). Mwen pa ka di se yon siksè konfime. ")
            reply = ("[" + status + "] " + head + verification + " Rezilta: "
                     + json.dumps(result.get("result"), default=str, ensure_ascii=False))
        else:
            reply = ("❌ Egzekisyon pa siksè pou " + pending.tool + ": "
                     + str(result.get("error")) + " [FAILED]")
        return {"reply": reply, "status": status if result.get("ok") else "FAILED",
                "tool_results": [{"tool": pending.tool, "arguments": args,
                                  "result": result}],
                "mode": "confirmed"}
    # Lòt demann: n anile aksyon ki tann nan pou sekirite.
    PendingAction.objects.filter(id=pending.id).delete()
    return None


_VERIFY_FAIL_MARKERS = ("PA JWENN", "PA KONFIME", "PA VERIFYE", "pa ka fèt",
                         "pa jwenn", "ERE BASE DONE")


def _verification_failed(verification):
    """Vrè si verifikasyon an alèt: GAYB pa dwe deklare siksè lè sa a."""
    return any(m in str(verification) for m in _VERIFY_FAIL_MARKERS)


def _verify_action(user, tool, args, result=None):
    """Verifikasyon REYÈL nan bazdone a apre yon aksyon ki konfime.

    Retounen yon chenn ki di sa ki verifye, oswa yon alèt si nou pa jwenn l.
    GAYB pa janm di "siksè" san sa a lè zouti a chanje done.
    """
    args = args or {}
    r = (result or {}).get("result") or {}
    try:
        if tool == "create_student":
            exists = Student.objects.filter(matricule=r.get("matricule", "")).exists()
            return "✔ Verifye nan bazdone a: elèv " + str(r.get("matricule")) + (" egziste." if exists else " PA JWENN!")
        if tool == "create_classroom":
            exists = Classroom.objects.filter(name=str(r.get("classe", ""))).exists()
            return "✔ Verifye nan bazdone a: klas " + str(r.get("classe")) + (" egziste." if exists else " PA JWENN!")
        if tool == "create_subject":
            exists = Subject.objects.filter(name=str(r.get("matiere", ""))).exists()
            return "✔ Verifye nan bazdone a: matyè " + str(r.get("matiere")) + (" egziste." if exists else " PA JWENN!")
        if tool == "create_teacher":
            exists = Teacher.objects.filter(user__username=str(r.get("username", ""))).exists()
            return "✔ Verifye nan bazdone a: kont pwofesè " + str(r.get("username")) + (" egziste." if exists else " PA JWENN!")
        if tool == "assign_teacher_to_class":
            legacy_args = "teacher_id" not in args and "classroom_id" not in args
            if legacy_args:
                t = Teacher.objects.filter(
                    user__username=str(args.get("professeur", ""))
                ).first()
                c = (Classroom.objects.select_related("main_teacher__user")
                     .filter(name=str(args.get("classe", ""))).first())
                if not t:
                    return "⚠ PA JWENN: pwofesè " + str(args.get("professeur")) + " pa egziste!"
                if not c:
                    return "⚠ PA JWENN: klas " + str(args.get("classe")) + " pa egziste!"
            else:
                t = Teacher.objects.filter(id=args.get("teacher_id")).first()
                c = (Classroom.objects.select_related("main_teacher__user")
                     .filter(id=args.get("classroom_id")).first())
                if not t:
                    return ("⚠ PA VERIFYE: pwofesè #" + str(args.get("teacher_id"))
                            + " pa egziste!")
                if not c:
                    return ("⚠ PA VERIFYE: klas #" + str(args.get("classroom_id"))
                            + " pa egziste!")
            if c.main_teacher_id != t.id:
                got = c.main_teacher.user.username if c.main_teacher else "asen"
                return ("⚠ PA VERIFYE: klas " + c.name + " (#" + str(c.id)
                        + ") gen pwofesè '" + got + "', pa pwofesè #"
                        + str(t.id) + " ou te mande a!")
            return ("✔ Verifye nan bazdone a: pwofesè " + t.user.username
                    + " (#" + str(t.id) + ") afekte kòm prensipal nan klas "
                    + c.name + " (#" + str(c.id) + ").")
        if tool == "save_grade":
            exists = Grade.objects.filter(id=r.get("grade_id")).exists()
            return "✔ Verifye nan bazdone a: nòt #" + str(r.get("grade_id")) + (" anrejistre." if exists else " PA JWENN!")
        if tool == "save_attendance":
            exists = Attendance.objects.filter(id=r.get("attendance_id")).exists()
            return "✔ Verifye nan bazdone a: absans #" + str(r.get("attendance_id")) + (" anrejistre." if exists else " PA JWENN!")
        if tool == "create_fee":
            exists = SchoolFee.objects.filter(id=r.get("fee_id")).exists()
            return "✔ Verifye nan bazdone a: frè #" + str(r.get("fee_id")) + (" kreye." if exists else " PA JWENN!")
        if tool == "record_payment":
            f = SchoolFee.objects.filter(id=r.get("fee_id")).first()
            ok = bool(f and r.get("paid") and str(f.amount_paid) == str(r.get("paid")))
            return "✔ Verifye nan bazdone a: peman " + ("anrejistre (balans " + str(f.balance) + " HTG)." if ok else " PA KONFIME!")
        if tool == "update_student":
            s = Student.objects.filter(matricule=r.get("matricule", "")).first()
            return "✔ Verifye nan bazdone a: fich " + str(r.get("matricule")) + (" mete ajou." if s else " PA JWENN!")
        if tool == "remember_fact":
            mem = GaybMemory.objects.filter(user=user, content=str(r.get("content", ""))).exists()
            return "✔ Memwa anrejistre." if mem else "⚠ Memwa pa jwenn."
    except Exception as exc:  # erè bazdone = ECHÈK eksplisit, pa siksè
        return "⚠ ERE BASE DONE pandan verifikasyon: " + str(exc)[:120]
    # Pa gen verifikatè espesifik = aksyon PA VERIFYE (pa janm siksè asipsyon).
    return "⚠ PA VERIFYE: pa gen verifikatè espesifik pou zouti sa a."


# Chanp ki ka genyen done pèsonèl elèv/paran: PA JANM antre nan memwa IA a.
_PERSONAL_KEYS = ("nom", "name", "prenom", "first_name", "last_name", "phone",
                  "telephone", "tel", "address", "adresse", "email", "parent",
                  "birth", "naissance", "matricule", "gender", "sexe",
                  "password", "passwd", "mot_de_passe", "modpas", "token",
                  "api_key", "secret", "key", "credential")


def _sanitize_args_for_memory(args):
    """Retire tout chanp pèsonèl anvan anrejistre yon aksyon nan memwa."""
    safe = {}
    for k, v in (args or {}).items():
        kl = str(k).lower()
        if any(p in kl for p in _PERSONAL_KEYS):
            continue
        # Minimizasyon: menm nan tèks lib, nou maske email/telefòn/matricule/sekrè.
        safe[k] = memory.sanitize(v) if isinstance(v, str) else v
    return safe


def _learn_action(user, tool, args, verification):
    """Memwa: GAYB sonje aksyon konplè yo, SANS done pèsonèl elèv/paran."""
    try:
        summary = "Aksyon " + tool + " egzekite pa " + str(getattr(user, "username", "")) + ": "
        summary += json.dumps(_sanitize_args_for_memory(args), default=str,
                              ensure_ascii=False)[:200]
        memory.learn(user, summary, kind="action")
    except Exception:
        pass


def handle_message(user, message):
    """Pwen antre prensipal. Retounen dict {reply, tool_results, mode}."""
    if not getattr(user, "is_authenticated", False):
        raise PermissionError("Ou dwe konekte pou sèvi ak GAYB AI.")

    _save(user, "user", message)

    confirmed = _try_confirm_pending(user, message)
    if confirmed:
        _save(user, "assistant", confirmed["reply"])
        return confirmed

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + _history(user)

    # GAYB Memory: pote memwa ki gen rapò ak demann lan nan kontèks la.
    mems = memory.recall(user, message, limit=5)
    if mems:
        messages[0]["content"] += "\n\nMEMWA OU SOU ITILIZATÈ SA A:\n" + "\n".join("- " + m for m in mems)

    try:
        reply, tool_results = _run_llm_with_tools(user, messages)
        mode = "online"
    except ConnectionError:
        reply, tool_results = _local_fallback(message), []
        mode = "local"

    _save(user, "assistant", reply)
    return {"reply": reply, "tool_results": tool_results, "mode": mode}


def _validate_tool_call(name, args):
    """Verifye estrikti yon apèl zouti. Retounen mesaj erè, oswa None si li bon."""
    if not isinstance(name, str):
        return 'Champ "tool" dwe yon chaen karaktè (non zouti a).'
    tool = next((t for t in tools.TOOLS if t["name"] == name), None)
    if not tool:
        return f"Zouti '{name}' pa egziste. Chwazi nan lis ZOUTI DISPO yo."
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return 'Champ "arguments" dwe yon objè JSON (ex: {"term": "Jean"}).'
    props = tool["parameters"].get("properties", {})
    for req in tool["parameters"].get("required", []):
        if req not in args or args[req] in (None, ""):
            return f"Paramè obligatwa '{req}' ki manke pou zouti '{name}'."
    for key, value in args.items():
        if key not in props:
            return f"Paramè '{key}' pa nan schema zouti '{name}'. Paramè ki genyen: {list(props)}."
        expected = props[key].get("type")
        enum = props[key].get("enum")
        if enum is not None and value not in enum:
            return f"Paramè '{key}' dwe youn nan: {enum}. Ou voye: {value!r}."
        if expected in _TYPES and value is not None:
            if isinstance(value, bool) and expected != "boolean":
                return f"Paramè '{key}' dwe tip {expected}, pa booléen."
            if not isinstance(value, _TYPES[expected]):
                return f"Paramè '{key}' dwe tip {expected}. Ou voye {type(value).__name__}."
    return None


def _retry_message(raw, error):
    """Konstwi mesaj koreksyon pou modèl la lè JSON li pa gen bon estrikti."""
    return [
        {"role": "assistant", "content": raw},
        {"role": "user", "content":
            "Repons ou pa valide: " + error + "\n"
            'Reponn ankò SÈLMAN ak JSON: {"reply": "..."} oswa '
            '{"tool": "<non zouti>", "arguments": {...}}.'},
    ]


def _run_llm_with_tools(user, messages):
    tool_results = []
    tool_menu = "\n".join(f"- {t['name']}: {t['description']} (params: {json.dumps(t['parameters'])})"
                          for t in tools.TOOLS)
    for _ in range(5):
        system_content = next(
            (message["content"] for message in messages if message.get("role") == "system"),
            SYSTEM_PROMPT,
        )
        prompt = (
            system_content
            + "\nZOUTI DISPO:\n" + tool_menu
            + "\nSi ou bezwen done oswa fè yon aksyon, reponn SÈLMAN ak JSON:\n"
              '{"tool": "<non zouti>", "arguments": {...}}\n'
              "Si ou gen tout enfòmasyon pou reponn itilizatè a, reponn SÈLMAN ak JSON:\n"
              '{"reply": "<tèks repons ou>"}\n'
        )
        history = [message for message in messages if message.get("role") != "system"]
        raw = llm.chat([{"role": "system", "content": prompt}] + history)
        payload = _extract_json(raw)
        if payload is None:
            return raw, tool_results
        # Validasyon estrikti: JSON valab men ki pa bon fòm pa dwe fè sistèm nan tonbe.
        if not isinstance(payload, dict):
            messages = messages + _retry_message(raw, "Repons lan pa yon objè JSON.")
            continue
        if "reply" in payload:
            return payload["reply"], tool_results
        name, args = payload.get("tool"), payload.get("arguments", {})
        error = _validate_tool_call(name, args)
        if error:
            messages = messages + _retry_message(raw, error)
            continue
        result = tools.execute_tool(user, name, args)
        tool_results.append({"tool": name, "arguments": args, "result": result})
        if result.get("needs_confirmation"):
            # Yon sèl aksyon ki tann pa itilizatè: anile ansyen an pou evite
            # konfizyon lè itilizatè a reponn "wi".
            PendingAction.objects.filter(user=user).delete()
            PendingAction.objects.create(user=user, tool=name, arguments=json.dumps(args))
            return ("⚠ Sa pral chanje done nan sistèm nan. Konfime ou vle m fè sa? "
                    "(Reponn 'wi' pou konfime, oswa ekri lòt bagay pou anile.)"), tool_results
        messages = messages + [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": f"Rezilta zouti {name}: {json.dumps(result, default=str)}. "
                                        "Kontinye (reponn ou rele yon lòt zouti)."},
        ]
    return ("Mwen sispann apre 5 etap pou evite bouk. Men rezilta yo: "
            + json.dumps(tool_results, default=str)), tool_results


def _extract_json(text):
    """Ekstrè premye objè JSON ki nan repons modèl la."""
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None


def user_audit_trail(user):
    """Dènye aksyon GAYB AI pou dashboard Admin an."""
    return AuditLog.objects.filter(user=user)[:30]
