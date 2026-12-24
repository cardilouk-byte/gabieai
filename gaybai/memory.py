"""GAYB Memory: memwa alontèm GAYB AI (V5).

De fonksyon:
- learn(user, content, kind, keywords): anrejistre yon fè ki enpòtan.
  Pa duplike: si menm kontni a egziste deja, n mete l ajou.
- recall(user, query, limit): retwouve memwa ki pi gen rapò ak demann lan
  (korespondans mo kle, pita ki anrejistre pi wo).

GAYB AI pa janm envante memwa: li sèlman li sa ki anrejistre isit la.
"""

import re

from .models import GaybMemory

# --- Sanitizasyon done pèsonèl (V8) ---
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_MATRICULE_RE = re.compile(r"\bSM-\d{4}-\d+\b")
# Telefòn Ayiti: 8 chif kontinye kòmanse 2/3/4, oswa ak prefiks +509.
_PHONE_RE = re.compile(r"(?:\+509\s?)?\b[234]\d{7}\b")
_SECRET_RE = re.compile(r"(?i)\b(password|passwd|mot\s+de\s+passe|modpas|token|"
                        r"api[_-]?key|secret|cle\s+sekre|sk-[A-Za-z0-9]+)\b\s*[:=]?\s*\S*")


def sanitize(text):
    """Maske done pèsonèl ak sekrè nan yon tèks lib anvan anrejistre.

    Politik minimizasyon V8: menm si done pèsonèl kache nan yon fraz
    òdinè, nou pa dwe mete yo nan memwa jeneral IA a.
    """
    t = str(text)
    t = _SECRET_RE.sub("[SEKRE EFASE]", t)
    t = _EMAIL_RE.sub("[EMAIL EFASE]", t)
    t = _MATRICULE_RE.sub("[MATRICULE EFASE]", t)
    t = _PHONE_RE.sub("[TELEFON EFASE]", t)
    return t

STOPWORDS = {"the", "a", "an", "de", "la", "le", "les", "un", "une", "et",
             "nan", "ak", "pou", "se", "ki", "yon", "mwen", "ou", "li",
             "nou", "yo", "est", "que", "qui", "je", "tu", "il", "nous",
             "vous", "ils", "and", "of", "to", "in", "is"}


def _keywords(text, max_words=8):
    """Ekstrè mo kle prensipal yo (san mo vid)."""
    words = [w.strip(".,;:!?()\"'").lower() for w in str(text).split()]
    keep = [w for w in words if len(w) > 2 and w not in STOPWORDS]
    return " ".join(dict.fromkeys(keep))[:300]


def learn(user, content, kind="context", keywords=None):
    """Anrejistre yon fè. Si menm kontni a egziste, n mete l ajou (pa duplike).

    V8: kontni an pase nan sanitize() anvan anrejistre — pa gen email,
    telefòn, matricule oswa sekrè ki antre nan memwa jeneral la.
    """
    content = sanitize(content).strip()
    if not content:
        return None
    kws = keywords or _keywords(content)
    mem, created = GaybMemory.objects.update_or_create(
        user=user, content=content,
        defaults={"kind": kind, "keywords": kws},
    )
    return {"id": mem.id, "created": created, "content": mem.content}


def recall(user, query, limit=5):
    """Retounen memwa ki pi gen rapò ak demann lan (lis de chenn)."""
    kws = [w for w in _keywords(query).split() if w]
    qs = GaybMemory.objects.filter(user=user)
    mems = []
    for m in qs[:100]:  # limite scan pou pèfòmans
        score = 0
        for w in kws:
            if w and (w in m.keywords.split() or w in m.content.lower()):
                score += 1
        if score > 0 or not kws:
            mems.append((score, m.updated_at, m.content))
    mems.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [content for _, _, content in mems[:limit]]


def forget(user, content_part):
    """Efase memwa ki genyen yon tèks. Retounen kantite ki efase."""
    count, _ = GaybMemory.objects.filter(user=user, content__icontains=content_part).delete()
    return count


def clear(user):
    """Efase TOUT memwa itilizatè a (sèlman lè li mande l klèman)."""
    count, _ = GaybMemory.objects.filter(user=user).delete()
    return count
