# Gestion des étudiants (Flask)

## Lancer en local
```bash
python -m venv venv
source venv/bin/activate        # Windows : venv\Scripts\activate
pip install -r requirements.txt
flask --app app seed            # (optionnel) données FICTIVES
flask --app app run --debug
```
Ouvrir http://127.0.0.1:5000 — connexion admin par défaut : `admin` / `admin123`
(modifiables via variables d'environnement `ADMIN_USER`, `ADMIN_PASSWORD`, `SECRET_KEY`).

## Examiner / administrer la base de données
- **Dans l'application** : menu « Base de données » (/db-admin/) → table `etudiants`
  (recherche, filtres, création, modification, suppression, export).
- **Hors application (SQLite)** : ouvrir `instance/etudiants.db` avec *DB Browser for SQLite*
  ou `sqlite3 instance/etudiants.db "SELECT * FROM etudiants;"`.
- **PostgreSQL** (plus tard) : définir `DATABASE_URL`, puis utiliser pgAdmin / DBeaver / `psql`.

## Fonctionnalités
Obligatoires : ajouter, lister, modifier, supprimer ; statistiques (total, par filière, par niveau, graphiques).
Facultatives : recherche + filtres, authentification admin, export CSV, interface responsive, admin de la base.

## Structure
```
app.py            application + modèle + routes
templates/        pages HTML (Jinja2)
static/style.css  styles
requirements.txt  dépendances
```
