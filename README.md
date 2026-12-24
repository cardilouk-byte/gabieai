# SmartSchool - École Sainte-Marie + GAYB AI

Aplikasyon jesyon lekòl pou Ayiti ak yon asistan IA reyèl (GAYB AI)
ki gen aksè kontwole sou done lekòl la.

>Audit technique, matrice des modules et limites réelles : [AUDIT.md](AUDIT.md).

## Sekirite (pwen ki enpòtan)

- **Koneksyon**: tout wòl (Sekretè, Direktè, Pwofesè, Paran...) konekte sou
  `/kont/konekte/`, pa sou login admin an. `is_staff` sèlman pou `/admin/`.
- **Konfidansyalite done timoun**: zouti `search_students`, `student_average`,
  `class_performance`, `repeated_absences` mande wòl **professeur+**.
  Paran ak elèv pa ka chèche done lòt timoun via GAYB AI.
- **API elèv pwoteje**: `/api/students/` refize paran/elèv (menm règ zouti yo).
- **Otantifikasyon sou tout POST API**: `api_save_grade`, `api_save_attendance`,
  `api_create_fee`, `api_record_payment` gen `@login_required`. Yon demann
  san koneksyon resevwa redireksyon/403, pa janm erè 500.
- **JSON valide**: kò JSON ki pa valab ap bay yon erè 400 kontwole
  ("JSON pa valab"), pa janm eksepsyon 500.
- **Konfimasyon iman**: tout zouti ki chanje done (kreye elèv/pwofesè/klas,
  modifye fich, afekte pwofesè) pa egzekite jiskaske itilizatè a reponn "wi".
  Chak konfimasyon anrejistre nan jounal odit la.
- **CSRF pwoteje**: pa gen `csrf_exempt` nan okenn API. Tout POST (chat,
  nòt, absans, peman) mande token CSRF Django (`X-CSRFToken`).
- **Pwodiksyon**: aplikasyon an refize demare ak `DEBUG=False` san yon
  `SECRET_KEY` vrè nan `.env`.
- Aksyon sensitif (efase, kloti ane, restorè backup) pa ekspoze kòm zouti:
  yo rete manyèl nan /admin/.

## Enstalisyon (Windows)

```bat
cd Gayb-ai
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env    # epi ouvri .env pou mete SECRET_KEY ak MISTRAL_API_KEY
python manage.py migrate
python manage.py createsuperuser
python manage.py test     # 69 tès dwe pase
python manage.py runserver
```

Louvri http://127.0.0.1:8000/kont/konekte/ pou konekte. Apre w ap wè
Dashboard entèlijan + Chat GAYB AI, epi lyen "Jesyon lekòl la"
(nòt, absans, peman).

## Konfigirasyon IA

### Mod lokal (Ollama) - defo, san entènèt

```bat
winget install Ollama.Ollama
ollama serve
ollama list
```

Nan `.env`, chozi `AI_PROVIDER=ollama` epi mete `OLLAMA_MODEL` ak non egzat
d'un modèl ki aparet nan `ollama list`. Pa telechaje okenn modèl otomatikman.

Mistral se opsyonèl: li ne sèvi que si `MISTRAL_API_KEY` est defini nan `.env`.
Si Ollama oswa Mistral pa reponn, GAYB AI pase an **mòd lokal**: statistik,
rechèch elèv ak lòt fonksyon bazdone kontinye mache (san konvèsasyon avanse).

## Ki jan GAYB AI mache (achitekti)

```
Admin ekri/pale  →  index.html (rekonesans vokal + vwa ElevenLabs, fallback Web Speech)
                 →  POST /gayb/chat/
                 →  gaybai/agent.py (sèvo + bouk planifikasyon + konfimasyon)
                 →  gaybai/llm.py   (Ollama local → Mistral opsyonèl → mòd lokal)
                 →  gaybai/tools.py (24 zouti kontwole + pèmisyon)
                 →  school/services.py (validasyon + done reyèl)
                 →  AuditLog (tout aksyon anrejistre)
```

Pwen sekirite:
- Modèl IA pa janm ekri SQL ni kòd lib. Li sèlman chwazi yon zouti
  nan `gaybai/tools.py` ak paramèt JSON valide.
- Chak zouti gen yon `min_role`. `execute_tool` verifye wòl itilizatè a
  anvan egzekisyon; refi yo anrejistre nan jounal odit.
- Zouti `CONFIRMATION_TOOLS` mande konfimasyon iman (PendingAction).

## Zouti GAYB AI genyen kounye a

| Zouti | Wòl minimòm | Sa li fè |
|---|---|---|
| get_school_stats | nenpòt | Kantite elèv/fi/gason/pwofesè/klas (pa gen done pèsonèl) |
| search_students | professeur | Chèche elèv pa non/matricule |
| student_average | professeur | Mwayèn yon elèv |
| class_performance | professeur | Pèfòmans yon klas |
| repeated_absences | professeur | Elèv ki gen absans repete |
| create_student | secretaire | Enskri elèv (matricule otomatik) + konfimasyon |
| update_student | secretaire | Modifye fich elèv + konfimasyon |
| finance_summary | directeur | Bilan finansye |
| students_with_debt | directeur | Elèv ki dwe frè |
| create_teacher | admin | Kreye kont pwofesè + konfimasyon |
| create_classroom | admin | Kreye klas + konfimasyon |
| assign_teacher_to_class | admin | Plase pwofesè nan klas + konfimasyon |
| list_teachers | professeur | Lis pwofesè yo |
| list_classrooms | nenpòt | Lis klas yo |
| list_subjects | nenpòt | Lis matyè yo |
| create_classroom | admin | Kreye klas + konfimasyon |
| create_subject | admin | Kreye matyè + konfimasyon |
| student_bulletin | professeur | Biletèn yon elèv |
| struggling_students | professeur | Elèv ki an difikilte |
| remember_fact | nenpòt | Sonje yon enfòmasyon ou bay l (izole pa itilizatè) |
| recall_facts | nenpòt | Retounen memwa ou |

Total: **24 zouti**. Chak zouti gen yon wòl minimòm + odit + konfimasyon lè li chanje done.

## Tès

```bash
python manage.py test
```

Tès yo kouvri: koneksyon pou tout wòl, konfidansyalite (paran bloke sou
chat AK API), konfimasyon iman (tann + konfime + anile + odit konfimasyon),
matricule otomatik, statistik, mwayèn, finans, pèmisyon, odit, ajan ak
modèl moke, mòd lokal, validasyon, pwoteksyon CSRF, otantifikasyon sou
POST API, jesyon JSON pa valab.

## Pwochain etap (pa implemente ankò - pa manti)

- **Pòtay paran/elèv**: pa gen ekran pou paran/elèv wè nòt pitit yo ankò.
- **PostgreSQL**: bazdone a se SQLite; li pa adapte pou plizyè itilizatè
  an menm tan nan yon lekòl reyèl.
- **Sovgad otomatik**: fèt manyèl ak `dumpdata`/`loaddata` kounye a.
- Emplois du temps (AI Scheduler), analiz fichye (PDF/Word/Excel), vizyon,
  rechèch entènèt, automatisation: pa gen modil ankò.


---

## GAYB AI V5 — Sa ki nouvo

### GAYB Brain (ajan entèlijan)
- Verifikasyon reyèl nan bazdone a apre chak aksyon ki konfime (pa janm di "siksè" san verifye).
- Modèl la ka POZE KESYON lè demann lan pa klè.
- Validasyon estrikti JSON ak reeseye otomatik (5 etap maks).

### GAYB Tools (22 zouti)
- Nouvo: matyè (create_subject, list_subjects), nòt (save_grade), absans (save_attendance),
  biletèn (student_bulletin), elèv nan difikilte (struggling_students), frè (create_fee),
  peman (record_payment), lis pwofesè/klas, memwa (remember_fact, recall_facts).
- Chak zouti: schema paramèt, pèmisyon minim, odit, jesyon erè, tès.

### GAYB Memory (memwa alontèm)
- `remember_fact` / "sonje sa": GAYB sonje enfòmasyon ou bay l.
- Memwa ki gen rapò ak demann lan antre otomatikman nan kontèks konvèsasyon an.
- `forget` / `clear` pou efase. Chak itilizatè gen memwa pa l (izole).

### Sekirite ak kòd HTTP
- Operasyon finansye/akademik anba transaction.atomic (+ select_for_update sou peman).
- Erè API: 400 (done invalide), 403 (pèmisyon), 404 (pa jwenn) — pa gen 500 sou demann move.

### Kòman pote migrasyon V5 sou pye
```
python manage.py migrate    # migrasyon 0002_gaybmemory
python manage.py test       # tout tès yo
```

### Sa ki rete (pa fèt ankò)
- Vwa Kreyòl natif natal (Web Speech API sèlman kounye a).
- Analiz PDF/Word/Excel (GAYB Vision).
- Rechèch entènèt (GAYB Web).
- PostgreSQL (toujou SQLite; DATABASES la pare pou chanje).

---

## GAYB AI V6 — Koreksyon final (Pakè 8)

- **Pa gen fo siksè**: si verifikasyon bazdone a retounen "PA JWENN / PA
  KONFIME", GAYB di "⚠ PA KA VERIFYE" — li pa janm klere "✅" sou yon fo siksè.
- **Verifikasyon pwofesè**: apre assign_teacher_to_class, GAYB verifye se
  vrèman pwofesè ki te mande a ki sou klas la, pa sèlman "gen yon pwofesè".
- **Done pèsonèl pwoteje**: memwa a pa anrejistre non, telefòn, adrès, matricule,
  dat nesans, ni enfòmasyon paran elèv yo otomatikman.
- **Vwa ElevenLabs + fallback vrè**: repons lan li ak ElevenLabs
  (eleven_multilingual_v2); si kle pa genyen oswa API echwe, vwa navigatè a
  (Web Speech API) pran relè otomatikman.
- **Kreyòl ayisyen**: opsyon 🇭🇹 nan seleksyon lang la. Navigatè yo pa gen
  rekonesans vokal Kreyòl gratis, donk rekonesans la sèvi ak fr-FR (pi pre a);
  tèks la, repons lan ak vwa ElevenLabs la rete Kreyòl.
- **24 zouti verifye youn pa youn** ak pèmisyon: statistik/list (nenpòt),
  done elèv ak analiz (professeur+), enskripsyon (secretaire+), finans
  (directeur+), estrikti lekòl la (admin). Memwa chak itilizatè izole.

### Vwa ElevenLabs (konfigirasyon)

```
ELEVENLABS_API_KEY=sk_...      # https://elevenlabs.io/app/settings/api-keys
ELEVENLABS_VOICE_ID=...        # https://elevenlabs.io/app/voices (vwa franse/kreyòl)
ELEVENLABS_MODEL=eleven_multilingual_v2
```

### PostgreSQL (opsyonèl)

Defo a rete SQLite. Nan .env:

```
DB_ENGINE=django.db.backends.postgresql
DB_NAME=gaybai
DB_USER=gaybai
DB_PASSWORD=...
DB_HOST=127.0.0.1
DB_PORT=5432
```

### Sa ki rete (pa manti)

- Rekonesans vokal Kreyòl natif natal: pa gen STT Kreyòl gratis nan navigatè
  kounye a (sèvi ak fr-FR kòm pi pre a).
- Analiz PDF/Word/Excel (GAYB Vision) ak rechèch entènèt (GAYB Web): pa fèt.
- Defo bazdone a: SQLite (PostgreSQL ap aktive sèlman ak DB_ENGINE nan .env).

---

## GAYB AI V8 — PROFESSIONAL EDITION (documentation française)

### Installation sous Windows

1. Installer Python 3.11+ depuis https://www.python.org/downloads/ (cocher « Add Python to PATH »).
2. Télécharger le projet (bouton vert **Code → Download ZIP** ou `git clone`), puis le décompresser.
3. Double-cliquer sur `INSTALLER_WINDOWS.bat` : il crée l'environnement virtuel, installe les dépendances, prépare le fichier `.env`, applique les migrations, crée le compte administrateur et démarre le serveur.
4. Ouvrir http://127.0.0.1:8000/kont/konekte/ et se connecter.

### Sécurité V8 (ce qui a changé)

- **Statuts d'action explicites** : SUCCESS (exécutée et vérifiée en base), FAILED, PENDING, UNVERIFIED. Une action n'est jamais annoncée comme réussie avant une vérification réelle, et la mémoire de l'IA n'enregistre une action que si elle est vérifiée.
- **Affectation des professeurs** : vérification par identifiant exact (teacher_id + classroom_id) et relation réelle en base ; refus explicite si le professeur ou la classe n'existe pas.
- **Tableau de bord par rôle** : les données financières (dettes) ne sont visibles que de superadmin/admin/directeur ; les alertes d'absences que de l'équipe pédagogique ; parents et élèves ne reçoivent aucune donnée sur d'autres personnes.
- **Mémoire protégée** : emails, numéros de téléphone haïtiens, matricules, mots de passe, tokens et clés API sont masqués, même s'ils sont cachés dans une phrase ordinaire. Les clés sensibles sont interdites dans la mémoire.
- **24 outils vérifiés** : paramètres, types, permissions par rôle, confirmations, audit, transactions ; aucune opération simulée.

### Fournisseurs IA

- **Ollama** (local, sans Internet) : fournisseur par défaut avec `AI_PROVIDER=ollama` ; adapter `OLLAMA_MODEL` à un modèle réellement présent.
- **Mistral** : facultatif, utilisé seulement si `MISTRAL_API_KEY` est configuré ; en cas d'échec, le système peut basculer vers Ollama puis vers le mode local de base de données.

### Voix

- **Synthèse vocale (TTS)** : ElevenLabs (eleven_multilingual_v2, voix française/créole configurable), avec repli automatique sur la voix du navigateur (Web Speech API).
- **Reconnaissance vocale (STT)** : Web Speech API du navigateur (Chrome/Edge). Le créole haïtien n'a pas de moteur STT gratuit dans les navigateurs : l'option 🇭🇹 utilise la reconnaissance fr-FR (la plus proche) ; le texte, les réponses et la voix ElevenLabs restent en créole. Aucune reconnaissance créole n'est annoncée comme native.
- TTS et STT sont vérifiés séparément : ElevenLabs configuré ne garantit pas la reconnaissance vocale.

### Tests

```bat
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Les tests vérifient notamment : statuts d'actions (pas de fausse confirmation), affectation exacte des professeurs, permissions du tableau de bord par rôle, confidentialité de la mémoire (données cachées dans des phrases), et les parcours existants (connexions, notes, absences, finances, audit).

---

## GAYB AI Desktop — phase 1 : noyau local

Le package `gayb/` ajoute une application desktop autonome sans modifier les fonctionnalités SmartSchool existantes.

### Implémenté

- Noyau de conversation avec historique SQLite et journal horodaté des actions.
- Client Ollama réel (`/api/tags`, `/api/ps`, `/api/generate` et `/api/chat` en flux), sans téléchargement automatique de modèles.
- Onglet graphique de gestion des modèles : détection Ollama/GGUF, tailles, états, RAM/GPU, chargement, arrêt, tests, modèle principal et spécialités.
- Routeur de modèles : conversation, raisonnement, vision, transcription et embeddings.
- Whisper et Nomic sont exclus des tâches de conversation ; un modèle inconnu n'est pas attribué automatiquement.
- Interface PySide6 sombre avec conversation texte, choix de la tâche, bouton STOP et journal.
- Mémoire clé/valeur locale qui refuse les clés et valeurs ressemblant à des secrets.
- Configuration JSON et installateur/lancement Windows.

### Limites de cette phase

- Le wake word, l'avatar 3D, la reconnaissance vocale locale et la synthèse vocale locale ne sont pas implémentés.
- Le contrôle de Windows, le navigateur, Blender, les messages et les réseaux sociaux ne sont pas implémentés.
- STOP est coopératif : il est vérifié avant l'appel et entre les fragments de la réponse Ollama ; une requête réseau bloquée doit se terminer ou expirer.
- L’exécution directe des GGUF avec llama.cpp et le chargement simultané de plusieurs modèles ne sont pas implémentés. La surveillance RAM/GPU et le déchargement Ollama sont disponibles, mais restent à valider sur le PC cible.
- Une conversation réelle exige Ollama démarré et au moins un modèle conversationnel présent dans `ollama list`.

### Installation sous Windows

```bat
py -m venv .venv-desktop
.venv-desktop\Scripts\activate
python -m pip install -r requirements-desktop.txt
copy config\gayb_desktop.example.json config\gayb_desktop.json
ollama serve
ollama list
python -m gayb --config config\gayb_desktop.json
```

Ou double-cliquer sur `INSTALLER_GAYB_DESKTOP_WINDOWS.bat`.

Adapter `config/gayb_desktop.json` aux noms exacts affichés par `ollama list`. Les rôles automatiques reconnaissent notamment Qwen, GPT-OSS, DeepSeek, Qwen3VL, Whisper et Nomic. Le fichier `ggml-model-q5_k.gguf` doit être identifié avant d'être attribué à un rôle.

Sans fichier de configuration, la base est créée dans `%USERPROFILE%\.gayb\gayb.sqlite3`. Avec le fichier exemple, le chemin `.gayb/gayb.sqlite3` est relatif au dossier de lancement.

### Gestion graphique des modèles

Ouvrir l’onglet **Modèles IA** dans GAYB. Le panneau affiche les modèles Ollama et les fichiers GGUF sans les modifier. Les dossiers à analyser sont configurables avec `gguf_directories` dans `config/gayb_desktop.json` ; la valeur par défaut est `%USERPROFILE%/Downloads/model yo`.

Les boutons Actualiser, Charger, Arrêter, Tester, Affecter la spécialité et Définir comme modèle principal appellent de vraies opérations. Le chargement est refusé si un autre modèle est actif, si la taille est inconnue ou si la RAM est insuffisante. Aucun modèle n’est téléchargé, supprimé ou déplacé. Un GGUF absent d’Ollama reste en lecture seule jusqu’à l’intégration d’un moteur llama.cpp.

### Tests du noyau desktop

```bat
python -m unittest discover -s tests -v
python -m compileall -q gayb tests
```

Les tests utilisent un client Ollama simulé ; ils ne remplacent pas un test avec un modèle réel sur le PC Windows.

Les tests de l'application Django existante restent disponibles avec :

```bat
python -m pip install -r requirements.txt
python manage.py test
```

---

## GAYB AI Desktop — phase 2 : modules interactifs

La phase 2 étend le package `gayb/` sans modifier l’application SmartSchool :

- **Voix locale** : STT Whisper avec `faster-whisper` + `sounddevice`, mot de réveil
  optionnel, TTS Piper français avec repli sur `QTextToSpeech`.
- **Avatar** : widget Qt avec animation de bouche pendant la synthèse vocale.
- **Tâches** : tâches coopératives avec pause, reprise et arrêt.
- **Sécurité** : confirmation des actions sensibles, décisions autorisées/refusées.
- **Navigateur** : Playwright/Chromium pour ouvrir une URL, rechercher et capturer.
- **Création** : scripts Blender headless et génération d’images via AUTOMATIC1111.
- **Automatisation Windows** : ouverture limitée à une liste d’applications autorisées
  (`notepad`, `calc`, `explorer`, `chrome`, `edge`) et URLs HTTP/HTTPS.
- **Appareils** : serveur HTTP authentifié strictement limité au loopback
  (`127.0.0.1` ou `::1`). Les actions distantes sur les tâches exigent une confirmation.
  Aucun bind `0.0.0.0` n’est accepté.

### Installation et préparation

```bat
py -m venv .venv-desktop
.venv-desktop\Scripts\activate
python -m pip install -r requirements-desktop.txt
python -m playwright install chromium
copy config\gayb_desktop.example.json config\gayb_desktop.json
python setup_models.py
```

`setup_models.py` télécharge la voix Piper et le modèle Whisper. Ces téléchargements
sont optionnels : sans eux, le TTS utilise les voix du système et le STT reste
indisponible avec un message explicite.

Les nouvelles clés sont regroupées dans `features` dans `config/gayb_desktop.json`.
Le serveur appareils est désactivé par défaut. Il ne peut pas être exposé sur le LAN
ou Internet par cette version.

### Vérifications

```bat
python -m unittest discover -s tests -v
python -m compileall -q gayb tests
```

Les tests des nouveaux modules utilisent des doublures et un serveur loopback local.
Ils ne remplacent pas les validations sur Windows avec micro, haut-parleurs, Ollama,
Chromium, Blender et AUTOMATIC1111 réellement installés.

---

## GAYB AI Desktop — phase 3 : outils, LIVE et installation graphique

### Nouveaux modules

- **Outils** : gestion de fichiers dans une racine autorisée, création/lecture de
  TXT, MD, CSV, DOCX, XLSX et PDF, analyse d’images avec un modèle Ollama vision,
  analyse de documents et recherche Web facultative via DuckDuckGo.
- **Tableau de bord** : modèle principal, messages, actions, tâches et état des appareils.
- **LIVE CONTROL** : événements et actions réels rafraîchis automatiquement.
- **Historique** : consultation et export JSON.
- **Paramètres** : autostart Windows, avatar flottant, voix, mot de réveil et serveur appareils.
- **Avatar flottant** : fenêtre Qt toujours au premier plan, déplaçable, avec animation
  de bouche et gestes simples. La synchro labiale est approximative, pas phonémique exacte.
- **Autostart Windows** : clé Run HKCU via `WindowsAutostart`, configurable dans Paramètres.

### Installation graphique Windows

Double-cliquer sur `installer.bat` lance `installer_gui.py` :

1. crée `.venv-desktop` ;
2. installe `requirements-desktop.txt` ;
3. installe Chromium pour Playwright ;
4. copie la configuration exemple si absente ;
5. crée le raccourci bureau « GAYB AI ».

L’autostart se règle ensuite dans **GAYB > Paramètres**. `uninstaller.bat` supprime le
raccourci et l’autostart tout en conservant les fichiers et les données.

### Nouveaux tests

```bat
python -m unittest discover -s tests -v
DEBUG=True python manage.py test
```

La phase 3 porte le total local à **77 tests desktop** et **164 tests au total**.

### Installation automatique des modèles Ollama

Dans `config/gayb_desktop.json` :

```json
"features": {
  "auto_install_enabled": true,
  "auto_models": ["qwen3.5:4b", "qwen3vl:2b"]
}
```

Au démarrage, GAYB demande une confirmation unique avant de télécharger les modèles
absents. Le téléchargement utilise le vrai endpoint Ollama `/api/pull`, affiche la
progression et vérifie ensuite que le modèle est bien enregistré. Aucun modèle existant
n’est supprimé ou remplacé. Tu peux aussi utiliser **Modèles IA > Installer le modèle**
avec le nom exact `nom:tag`.

Le téléchargement réel nécessite Ollama démarré et une connexion Internet ; il n’a pas
pu être validé dans le sandbox Linux, où Ollama est absent.
Les tests des documents utilisent de vrais fichiers temporaires ; la vision et la
recherche utilisent des clients simulés. Le smoke test Qt et l’installateur graphique
restent à valider sur Windows avec les bibliothèques système disponibles.
