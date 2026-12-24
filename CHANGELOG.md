# Changelog

## 0.1.0 — Phase 1 du noyau desktop

- Ajout du package `gayb` autonome de l’application SmartSchool existante.
- Ajout du routeur de modèles avec identification des rôles conversation, raisonnement, vision, transcription et embeddings.
- Ajout du client Ollama avec liste des modèles, chat en flux et arrêt coopératif.
- Ajout du stockage SQLite des conversations, des actions et d’une mémoire clé/valeur protégée contre les secrets.
- Ajout de l’interface PySide6 avec conversation texte, choix de la tâche, bouton STOP et journal des actions.
- Ajout de la configuration JSON, du lanceur Windows et de 25 tests unitaires.
- Les fonctions wake word, avatar 3D, STT/TTS local, contrôle Windows et modules créatifs ne sont pas encore implémentés.

## Audit et corrections

- Correction des migrations Django, du champ `Conversation.role` et de la création des professeurs sous Django 5.
- Correction des soldes financiers, des moyennes, de l'injection de mémoire et de la vérification rétrocompatible des professeurs.
- Ollama devient le fournisseur IA par défaut ; Mistral reste facultatif et nécessite une clé explicite.
- Ajout de `AUDIT.md` avec la matrice des 35 modules et les limites des tests matériels.
- Validation locale de la passe d’audit : 87 tests Django/SmartSchool et 25 tests desktop réussis.

## Gestion graphique des modèles

- Ajout de l’onglet `Modèles IA` avec détection Ollama/GGUF, tailles, états, RAM/GPU et préférences persistantes.
- Ajout du chargement, de l’arrêt et du test direct des modèles Ollama, avec refus de surcharge et de modèles incompatibles.
- Ajout du scan GGUF en lecture seule et de la configuration `gguf_directories`.
- Validation locale : 87 tests Django/SmartSchool et 38 tests desktop réussis (125 au total avec `manage.py test`) ; aucun modèle réel ni interface Qt n’a été validé dans le sandbox.

## Desktop phase 2 — modules interactifs

- Ajout du bus d’événements, du gestionnaire de tâches coopératives et du gestionnaire de permissions avec confirmation.
- Ajout du STT Whisper local, du mot de réveil optionnel et du TTS Piper avec repli Qt.
- Ajout de l’avatar Qt animé, des panneaux Tâches, Sécurité, Appareils, Navigateur, Création et Voix.
- Ajout de Playwright, Blender headless, AUTOMATIC1111 et de l’ouverture d’applications Windows sur allowlist.
- Ajout du serveur/client appareils authentifié, strictement loopback, avec confirmation pour les actions distantes.
- Ajout de `main.py`, `lancer-gayb.bat` et `setup_models.py` ; l’installateur Windows installe aussi Chromium.
- Validation locale : 66 tests desktop et 153 tests au total avec `manage.py test` réussis.
- Les validations avec micro, haut-parleurs, Windows, Ollama réel, Chromium, Blender et A1111 restent à faire sur le PC cible.

## Desktop phase 3 — outils, LIVE et installation graphique

- Ajout de `FileManager`, `DocumentManager` (TXT/MD/CSV/DOCX/XLSX/PDF), `VisionAnalyzer` et `WebSearch`.
- Ajout des panneaux Tableau de bord, LIVE CONTROL, Historique, Paramètres et Outils.
- Ajout de `FloatingAvatar`, de gestures/approximation de synchro labiale et de `WindowsAutostart`.
- Ajout de `installer_gui.py`, de `uninstaller.bat` et du lancement graphique par `installer.bat`.
- Extension d’Ollama `chat` avec images base64 pour l’analyse vision.
- Validation locale : 77 tests desktop et 164 tests au total réussis.
- Les validations Windows/matériel, le smoke test Qt et l’installateur graphique restent à faire sur le PC cible.

## Desktop phase 4 — installation automatique Ollama

- Ajout d’Ollama `pull_model` avec streaming NDJSON, progression et annulation coopérative.
- Ajout de `ModelManager.install_model` et `auto_install`, avec vérification après téléchargement.
- Ajout de la confirmation au démarrage et du bouton **Modèles IA > Installer le modèle**.
- Ajout des clés `auto_install_enabled` et `auto_models` dans la configuration.
- Validation locale : 77 tests desktop et 164 tests au total réussis ; téléchargement réel non testé sans Ollama.
