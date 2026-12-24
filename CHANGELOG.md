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
