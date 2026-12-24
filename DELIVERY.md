# Livraison GAYB AI

Le dépôt `cardilouk-byte/gabieai` contient maintenant le projet GAYB complet sur `main` : application Django SmartSchool, noyau desktop, gestionnaire graphique des modèles Ollama/GGUF, tests, installateurs et documentation.

Cette branche de livraison documente le suivi du projet et la PR associée. Elle ne modifie pas les modèles, les fichiers GGUF ou la configuration Ollama de l’utilisateur.

## Validation du projet copié

- `manage.py test` : 125 tests réussis.
- Tests desktop : 38 tests réussis.
- `manage.py check` et `makemigrations --check --dry-run` : réussis.
- `pip check` et `ruff --select F` : réussis.

## Limites

Les modèles GGUF réels, Ollama, Windows, Blender, FFmpeg et les appareils mobiles ne sont pas disponibles dans le sandbox de développement. Voir `AUDIT.md` pour la matrice complète et les fonctions restant à valider sur le PC cible.
