# Audit technique GAYB AI

## Conclusion

GAYB AI n'est pas déclaré « 100 % opérationnel ». La phase 2 ajoute les modules voix, avatar, tâches, permissions, navigateur, création, automatisation Windows et appareils loopback, mais les critères qui exigent Windows, Ollama avec des GGUF, des microphones, Blender, FFmpeg, Chromium ou des téléphones physiques ne sont pas validés dans le sandbox Linux.

## Environnement et preuves

- Sandbox : Debian 13, Python 3.12.14, 5 CPU logique, environ 5,9 Gio de RAM.
- Présents : Django 5.1.15, DRF 3.17.2, requests 2.34.2, PySide6 6.12.1 et psutil 7.2.2 dans un environnement virtuel temporaire.
- Absents : Ollama, fichiers GGUF, Windows, Blender, FFmpeg, micro, téléphones et émulateurs.
- `manage.py test gaybai school` : **87 tests Django/SmartSchool réussis** ; `manage.py test` : **164 tests au total**, tests desktop inclus.
- `manage.py check` : aucune erreur.
- `makemigrations --check --dry-run` : aucune modification restante.
- Tests desktop : **77 tests réussis**.
- `pip check` : aucune dépendance cassée.
- Intégration HTTP en loopback avec un serveur Ollama simulé + noyau + SQLite : réussie.
- Cycle du gestionnaire en loopback — détecter, charger, tester et arrêter — : réussie avec Ollama simulé.
- Smoke test PySide6 : bloqué par les bibliothèques système Qt absentes du sandbox (notamment `libGL.so.1`, `libEGL.so.1` et `libX11.so.6`).
- Phase 2 : `faster-whisper`, `piper-tts` et `playwright` s'installent ; `sounddevice` reste bloqué par l'absence de PortAudio dans le sandbox. Les tests voix utilisent donc un flux audio et un modèle simulés.
- Conversation avec un vrai modèle GGUF et coupure physique d'Internet : non exécutées, donc non validées.

## Corrections appliquées

- Correction de la migration initiale `school` : MRO `Model`/`AbstractUser`, création de `Classroom.main_teacher` avec `AddField` après `Teacher`.
- Ajout de la migration générée `school/0002_alter_user_managers_alter_attendance_kind_and_more.py` pour aligner les modèles et les migrations.
- Correction de `Conversation.role` : 9 caractères pour contenir `assistant`.
- Remplacement de `User.objects.make_random_password()`, absent de Django 5, par `secrets.token_urlsafe(32)`.
- Remplacement des filtres ORM impossibles sur la propriété Python `SchoolFee.balance` par une annotation `F(amount_due) - F(amount_paid)`.
- Uniformisation des montants et moyennes à deux décimales.
- Correction de l'injection de la mémoire dans le premier message système du prompt.
- Conservation d'une vérification rétrocompatible pour les anciennes actions `assign_teacher_to_class`.
- Passage d'Ollama en fournisseur par défaut ; Mistral n'est contacté que si `MISTRAL_API_KEY` est configuré.
- Correction de deux tests obsolètes : structure imbriquée du résultat d'un outil et unicité `(student, subject, period)` des notes.

## Gestion graphique des modèles

- Onglet PySide6 `Modèles IA` dans la fenêtre GAYB, sans terminal.
- Détection Ollama via `/api/tags` et `/api/ps`, avec nom, taille et état chargé/installé.
- Scan récursif en lecture seule des dossiers GGUF configurés, notamment `%USERPROFILE%/Downloads/model yo`.
- Préférences du modèle principal et des spécialités persistées dans SQLite et reconnectées au routeur du noyau.
- Chargement, arrêt et test direct via Ollama ; aucune opération `pull`, `delete`, suppression ou déplacement de fichier.
- Un modèle chargé à la fois par défaut ; refus si un autre modèle est actif, si la taille est inconnue ou si la RAM est insuffisante.
- RAM via `psutil` et GPU via `nvidia-smi` lorsqu’il est disponible.
- Les GGUF non enregistrés dans Ollama restent en lecture seule : leur exécution directe exige llama.cpp, qui n’est pas implémenté.
- Les choix graphiques ne sont pas validés sur le PC utilisateur tant qu’Ollama et les fichiers réels ne sont pas disponibles ; le smoke test Qt reste bloqué par les bibliothèques système Qt manquantes dans le sandbox.

## Matrice des 35 modules

Les statuts `VALIDÉ` sont limités au comportement explicitement testé ; ils ne signifient pas que tout le module est complet.

| Fonctionnalité | Code présent | Test exécuté | Offline | Résultat |
|---|---|---|---|---|
| 1. Noyau IA | Oui : `gaybai/agent.py`, `gayb/core.py` | 87 tests Django/SmartSchool + 38 desktop | Conditionnel : Ollama local requis | PARTIEL |
| 2. Model Router | Oui : `gayb/model_router.py` | `tests/test_model_router.py` | Oui | VALIDÉ pour la logique de routage |
| 3. Ollama | Oui : `gayb/ollama.py`, `gaybai/llm.py`, installation `/api/pull` automatique | Tests unitaires, progression et installation simulées | Oui, serveur Ollama + Internet requis | PARTIEL : aucun serveur Ollama réel dans le sandbox |
| 4. Modèles GGUF | Scan lecture seule + routeur | `test_gguf_scan_is_read_only` sur fixture | Non vérifiable sur les fichiers utilisateur | PARTIEL : détection testée, aucun GGUF réel disponible |
| 5. Mémoire locale | Oui : SQLite et `gaybai/memory.py` | Tests SQLite et mémoire Django | Oui | PARTIEL : pas de mémoire sémantique Nomic |
| 6. Conversation | Oui | Tests avec LLM simulé + loopback simulé | Conditionnel | PARTIEL : aucun modèle réel testé |
| 7. Whisper | Oui : `gayb/stt.py` | `test_listen_once_with_fake_audio_and_model` | Conditionnel : PortAudio/micro requis | PARTIEL : logique testée, micro non validé |
| 8. Piper TTS | Oui : `gayb/tts.py`, repli Qt | Tests URL et speaker injecté | Conditionnel : modèle Piper/audio requis | PARTIEL : synthèse matériel non validée |
| 9. Wake Word | Oui : logique dans `gayb/stt.py` | `test_wake_word_gates_commands` | Conditionnel : micro requis | PARTIEL : logique testée |
| 10. Démarrage automatique Windows | Oui : `WindowsAutostart` (clé Run HKCU) | Test avec registre simulé | Conditionnel : Windows requis | PARTIEL : implémenté, non validé sur Windows réel |
| 11. Avatar 3D | Oui : widget Qt peint + `FloatingAvatar` toujours au premier plan | Compilation seulement | Non | PARTIEL : aucun rendu OpenGL/matériel validé |
| 12. Synchronisation labiale | Animation de bouche pilotée par le texte et la parole | Compilation seulement | Non | PARTIEL : approximation, pas de synchronisation phonème exacte |
| 13. Contrôle Windows | Oui : allowlist d'applications dans `gayb/automation.py` | Tests avec `popen` simulé | Conditionnel : Windows requis | PARTIEL : pas d'exécution arbitraire |
| 14. Navigateur / automatisation web | Oui : `gayb/browser.py` + `gayb/search.py` | Tests URL et parser HTML simulé | Conditionnel : Chromium/Internet requis | PARTIEL : navigation et recherche réelles non validées |
| 15. Gestion des fichiers | Oui : `FileManager` avec racine autorisée | Tests lecture/écriture/suppression/traversal | Oui | VALIDÉ pour le périmètre testé |
| 16. Vision | Oui : `VisionAnalyzer` + images Ollama + documents | Tests avec client simulé et PNG réel | Conditionnel : modèle vision Ollama requis | PARTIEL : analyse réelle non validée |
| 17. Blender | Oui : `BlenderController` headless | Test avec runner simulé | Conditionnel : binaire Blender requis | PARTIEL : exécution réelle non validée |
| 18. Animation 2D | Non | Non | Non | NON IMPLÉMENTÉ |
| 19. Création 3D | Script Blender headless + génération A1111 | Tests avec doublures | Conditionnel : Blender/A1111 requis | PARTIEL : pas d'éditeur de scène intégré |
| 20. Production vidéo | Non | Non | Non | NON IMPLÉMENTÉ |
| 21. FFmpeg | Non | Non : binaire absent | Non | NON IMPLÉMENTÉ |
| 22. Documents Word/PDF | Oui : `DocumentManager` DOCX/PDF/TXT/MD/CSV | Tests de round-trip | Oui | VALIDÉ pour les formats testés |
| 23. Excel | Oui : `DocumentManager` XLSX | Tests de round-trip | Oui | VALIDÉ pour le périmètre testé |
| 24. PowerPoint | Non | Non | Non | NON IMPLÉMENTÉ |
| 25. Email | Non | Non | Non | NON IMPLÉMENTÉ |
| 26. WhatsApp | Non | Non | Non | NON IMPLÉMENTÉ |
| 27. SMS | Non | Non | Non | NON IMPLÉMENTÉ |
| 28. Facebook | Non | Non | Non | NON IMPLÉMENTÉ |
| 29. Instagram | Non | Non | Non | NON IMPLÉMENTÉ |
| 30. TikTok | Non | Non | Non | NON IMPLÉMENTÉ |
| 31. Agents spécialisés | Agent unique et outils Django | Tests des outils et permissions | Oui | PARTIEL : pas de multi-agents |
| 32. Multi-appareils | Serveur/client HTTP authentifié, loopback uniquement | Tests loopback dans `test_devices.py` | Oui en loopback | PARTIEL : aucun bind LAN/Internet, aucun appareil physique |
| 33. Sécurité Django | Oui : rôles, CSRF, audit, masquage | 87 tests Django/SmartSchool | Oui | VALIDÉ pour le périmètre testé |
| 34. Sauvegardes automatiques | Non ; procedure manuelle documentée | Non | Oui | NON IMPLÉMENTÉ |
| 35. Mode hors ligne | Fallback local et client Ollama | Fallback simulé + loopback simulé | Partiel | PARTIEL : coupure physique non testée |

## Tests finaux demandés

| Test | Résultat réel |
|---|---|
| Démarrer GAYB | PARTIEL : contrôles Django réussis ; interface graphique non lancée à cause des bibliothèques Qt système manquantes. |
| Conversation vocale hors ligne | NON IMPLÉMENTÉ : STT/TTS local absent. |
| Mot de réveil | NON IMPLÉMENTÉ. |
| Poser une question | PARTIEL : tests avec modèle simulé seulement. |
| Rechercher un document local | NON IMPLÉMENTÉ. |
| Créer un fichier Word | NON IMPLÉMENTÉ. |
| Créer un tableau Excel | NON IMPLÉMENTÉ. |
| Ouvrir le navigateur localement | NON IMPLÉMENTÉ pour l'automatisation demandée. |
| Ouvrir Blender | NON IMPLÉMENTÉ : Blender absent. |
| Exécuter un script Blender | NON IMPLÉMENTÉ. |
| Créer une scène 3D | NON IMPLÉMENTÉ. |
| Lire un document | NON IMPLÉMENTÉ pour les formats demandés. |
| Retrouver une ancienne conversation | PARTIEL : historique SQLite testé ; récupération Django testée indirectement. |
| Utiliser la mémoire | PARTIEL : mémoire locale testée, Nomic absent. |
| Afficher les tâches du tableau de bord | PARTIEL : tableau SmartSchool testé, centre LIVE ACTIVITY absent. |
| Tester STOP | PARTIEL : arrêt coopératif testé dans le noyau, pas dans l'interface graphique. |

## Multi-appareils

Aucune association de téléphone, aucun test d'émulateur et aucune exécution distante n'ont été réalisés. Les applications Android/iOS, le serveur LAN authentifié, la synchronisation et les notifications ne sont pas livrés dans cette passe. Aucune exposition du sandbox sur le réseau ou Internet n'a été effectuée.

## Dépendances

- Python : `requirements.txt` pour Django/DRF/requests/dotenv ; `requirements-desktop.txt` pour PySide6/requests/psutil.
- Systèmes à installer sur le PC cible : Python 3.11+, Ollama et les modèles GGUF choisis, puis Blender/FFmpeg/Whisper/Piper selon les modules futurs.
- Aucun modèle n'est téléchargé automatiquement par le code.

## Sauvegarde et restauration

Arrêter le serveur avant de copier une base SQLite. Les sauvegardes contiennent des données personnelles et des hashes de mots de passe : les stocker chiffrées hors du dépôt Git.

```bat
python manage.py dumpdata --natural-foreign --natural-primary --output backup.json
copy db.sqlite3 backup.sqlite3
copy %USERPROFILE%\.gayb\gayb.sqlite3 backup-desktop.sqlite3
```

Restauration après avoir recréé le schéma :

```bat
python manage.py migrate
python manage.py loaddata backup.json
```

La restauration desktop consiste à fermer GAYB puis à remplacer la copie de sa base SQLite par la sauvegarde correspondante.

## Phase 3 — outils, LIVE et installation

- `FileManager`, `DocumentManager`, `VisionAnalyzer` et `WebSearch` sont implémentés avec tests unitaires ; la vision et la recherche réelles dépendent d’Ollama/Internet.
- `LivePanel`, `DashboardPanel`, `HistoryPanel` et `SettingsPanel` affichent de vraies données du store, du bus d’événements, des tâches et du serveur appareils.
- `FloatingAvatar` est une fenêtre Qt toujours au premier plan, déplaçable ; la synchro labiale reste une approximation textuelle, pas un alignement phonémique certifié.
- `WindowsAutostart` utilise la clé Run HKCU avec tests de registre simulé ; l’autostart réel reste à valider sous Windows.
- `installer_gui.py` et `uninstaller.bat` fournissent l’installation graphique, le raccourci et la désinstallation ; ils ne sont pas testés sur Windows dans ce sandbox.
- Le smoke test Qt reste bloqué par les bibliothèques système absentes et l’impossibilité d’installer des paquets apt sans droits root.

## Phase 4 — modèles Ollama automatiques

- `OllamaClient.pull_model` utilise `/api/pull` avec streaming, progression et annulation.
- `ModelManager.install_model` vérifie la présence du modèle après téléchargement ; `auto_install` ignore les modèles existants et respecte les refus.
- L’installation automatique au démarrage demande une confirmation unique ; le bouton Modèles IA permet aussi une installation à la demande.
- Tests : 77 desktop et 164 au total réussis. Le téléchargement réel reste bloqué par l’absence d’Ollama dans le sandbox.

## Livrables encore manquants

La synchronisation phonème exacte, la production vidéo/FFmpeg, les messages/réseaux sociaux, les clients mobiles, l'exposition LAN des appareils et les tests sur matériel physique ne sont pas finalisés. Les modules phase 2/3 sont implémentés avec tests pour la logique, mais Windows, le micro, les haut-parleurs, Ollama réel, Chromium, Blender, A1111 et l’installateur graphique doivent encore être validés sur le PC cible.
