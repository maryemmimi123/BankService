# BankServices

Application web de gestion des services bancaires (simulation, données fictives) — TP Génie Logiciel, paradigmes de programmation.

| Dossier | Contenu |
|---|---|
| `01_documents/` | Rapport (`rapport.md`, `rapport.docx`), diagramme de classes, captures d'écran |
| `02_frontend/`  | Interface HTML / CSS / JavaScript |
| `03_backend/`   | API FastAPI, base SQLite (scripts SQL), tests Pytest |

## Où se trouvent les six paradigmes

| Paradigme | Fichier |
|---|---|
| Impératif | `03_backend/app/partie_a_imperatif.py` |
| Procédural | `03_backend/app/partie_b_procedural.py` |
| Orienté objet | `03_backend/app/models.py` (+ `services.py`) |
| Fonctionnel | `03_backend/app/stats.py` |
| Déclaratif | `02_frontend/index.html`, fonctions `vue…` de `app.js`, requêtes SQL de `03_backend/app/database.py` |
| Événementiel | `02_frontend/js/app.js` (gestionnaires d'événements) |

## Base de données (SQLite)

Rien à installer ni à configurer. Au premier lancement du backend, le fichier `03_backend/bankservices.db` est créé automatiquement :
`sql/01_schema.sql` crée les tables, puis `sql/02_donnees_fictives.sql` ajoute 4 clients, 5 comptes et 10 opérations fictifs.
Pour repartir de zéro : arrêter le backend et supprimer `bankservices.db`.

## Backend (Windows PowerShell)

```powershell
cd 03_backend
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

L'API tourne sur http://127.0.0.1:8000 — documentation interactive et tests sans Postman : http://127.0.0.1:8000/docs

Mode démo sans fichier (données en mémoire, rien n'est enregistré) : avant `uvicorn`, exécuter `$env:BANK_MODE="memoire"`.

Parties A et B (depuis `03_backend`) : `py -3.14 app\partie_a_imperatif.py` et `py -3.14 app\partie_b_procedural.py`.

## Frontend

Ouvrir `02_frontend/index.html` avec l'extension **Live Server** de VS Code (clic droit → *Open with Live Server*). Le backend doit être lancé.

## Tests

```powershell
cd 03_backend
python -m pytest -v
```
