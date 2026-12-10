"""Gestion des étudiants - mini-projet Cloud (Flask + SQLAlchemy).

Base de données :
  - en local : SQLite (fichier instance/etudiants.db)
  - plus tard (Render) : définir DATABASE_URL (PostgreSQL), rien d'autre à changer.
"""
import csv
import io
import os
import re
import secrets
from functools import wraps

from flask import (Flask, Response, abort, flash, redirect, render_template,
                   request, session, url_for)
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-key-a-changer")

db_url = os.environ.get("DATABASE_URL", "sqlite:///etudiants.db")
db_url = db_url.strip().strip('"').strip("'")  # enlève espaces/guillemets parasites
if db_url.startswith("postgres://"):  # ancien format fourni par certains hébergeurs
    db_url = db_url.replace("postgres://", "postgresql://", 1)app.config["SQLALCHEMY_DATABASE_URI"] = db_url

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

db = SQLAlchemy(app)

FILIERES = ["Informatique", "Gestion", "Électronique", "Mécanique", "Génie civil"]
NIVEAUX = ["L1", "L2", "L3", "M1", "M2"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Etudiant(db.Model):
    __tablename__ = "etudiants"
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(30), unique=True, nullable=False, index=True)
    nom = db.Column(db.String(80), nullable=False)
    prenom = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    filiere = db.Column(db.String(80), nullable=False)
    niveau = db.Column(db.String(10), nullable=False)

    def __repr__(self):
        return f"<Etudiant {self.numero} {self.nom}>"


# ---------- Authentification administrateur ----------
def est_admin():
    return session.get("admin") is True


def admin_requis(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not est_admin():
            flash("Connexion administrateur requise.", "warning")
            return redirect(url_for("login", next=request.path))
        return f(*a, **kw)
    return wrapper


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.before_request
def verifier_csrf():
    if request.method == "POST" and request.endpoint != "admin.index" \
            and not (request.endpoint or "").startswith("admin."):
        if request.form.get("csrf") != session.get("csrf"):
            abort(400, "Jeton CSRF invalide")


@app.context_processor
def inject():
    return dict(csrf_token=csrf_token, est_admin=est_admin,
                FILIERES=FILIERES, NIVEAUX=NIVEAUX)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if (request.form.get("username") == ADMIN_USER
                and request.form.get("password") == ADMIN_PASSWORD):
            session["admin"] = True
            flash("Connecté en tant qu'administrateur.", "success")
            nxt = request.args.get("next") or url_for("index")
            return redirect(nxt if nxt.startswith("/") else url_for("index"))
        flash("Identifiants incorrects.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Déconnecté.", "info")
    return redirect(url_for("index"))


# ---------- Validation ----------
def lire_formulaire(f, ignorer_id=None):
    data = {k: (f.get(k) or "").strip() for k in
            ("numero", "nom", "prenom", "email", "filiere", "niveau")}
    erreurs = []
    for k, v in data.items():
        if not v:
            erreurs.append(f"Le champ « {k} » est obligatoire.")
    if data["email"] and not EMAIL_RE.match(data["email"]):
        erreurs.append("Adresse email invalide.")
    for champ in ("numero", "email"):
        if data[champ]:
            q = Etudiant.query.filter(getattr(Etudiant, champ) == data[champ])
            if ignorer_id:
                q = q.filter(Etudiant.id != ignorer_id)
            if q.first():
                erreurs.append(f"Ce {champ} existe déjà (il doit être unique).")
    return data, erreurs


# ---------- CRUD ----------
@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    filiere = request.args.get("filiere", "")
    niveau = request.args.get("niveau", "")
    req = Etudiant.query
    if q:
        like = f"%{q}%"
        req = req.filter(db.or_(Etudiant.nom.ilike(like), Etudiant.prenom.ilike(like),
                                Etudiant.numero.ilike(like), Etudiant.email.ilike(like)))
    if filiere:
        req = req.filter_by(filiere=filiere)
    if niveau:
        req = req.filter_by(niveau=niveau)
    etudiants = req.order_by(Etudiant.nom, Etudiant.prenom).all()
    return render_template("index.html", etudiants=etudiants, q=q,
                           filiere=filiere, niveau=niveau)


@app.route("/etudiants/ajouter", methods=["GET", "POST"])
@admin_requis
def ajouter():
    data = {}
    if request.method == "POST":
        data, erreurs = lire_formulaire(request.form)
        if not erreurs:
            db.session.add(Etudiant(**data))
            db.session.commit()
            flash("Étudiant ajouté.", "success")
            return redirect(url_for("index"))
        for e in erreurs:
            flash(e, "danger")
    return render_template("form.html", titre="Ajouter un étudiant", e=data)


@app.route("/etudiants/<int:id>/modifier", methods=["GET", "POST"])
@admin_requis
def modifier(id):
    etu = db.get_or_404(Etudiant, id)
    if request.method == "POST":
        data, erreurs = lire_formulaire(request.form, ignorer_id=id)
        if not erreurs:
            for k, v in data.items():
                setattr(etu, k, v)
            db.session.commit()
            flash("Étudiant modifié.", "success")
            return redirect(url_for("index"))
        for e in erreurs:
            flash(e, "danger")
        return render_template("form.html", titre="Modifier un étudiant", e=data)
    return render_template("form.html", titre="Modifier un étudiant", e=etu)


@app.route("/etudiants/<int:id>/supprimer", methods=["POST"])
@admin_requis
def supprimer(id):
    etu = db.get_or_404(Etudiant, id)
    db.session.delete(etu)
    db.session.commit()
    flash("Étudiant supprimé.", "success")
    return redirect(url_for("index"))


# ---------- Statistiques ----------
@app.route("/statistiques")
def statistiques():
    total = Etudiant.query.count()
    par_filiere = db.session.query(Etudiant.filiere, func.count()).group_by(
        Etudiant.filiere).order_by(Etudiant.filiere).all()
    par_niveau = db.session.query(Etudiant.niveau, func.count()).group_by(
        Etudiant.niveau).order_by(Etudiant.niveau).all()
    return render_template("stats.html", total=total,
                           par_filiere=[tuple(r) for r in par_filiere],
                           par_niveau=[tuple(r) for r in par_niveau])


# ---------- Export CSV ----------
@app.route("/export.csv")
@admin_requis
def export_csv():
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["numero", "nom", "prenom", "email", "filiere", "niveau"])
    for e in Etudiant.query.order_by(Etudiant.numero):
        w.writerow([e.numero, e.nom, e.prenom, e.email, e.filiere, e.niveau])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=etudiants.csv"})


# ---------- Interface d'administration de la base (Flask-Admin) ----------
class SecureIndex(AdminIndexView):
    def is_accessible(self):
        return est_admin()

    def inaccessible_callback(self, name, **kw):
        return redirect(url_for("login", next=request.path))


class SecureView(ModelView):
    column_searchable_list = ["numero", "nom", "prenom", "email"]
    column_filters = ["filiere", "niveau"]
    can_export = True

    def is_accessible(self):
        return est_admin()

    def inaccessible_callback(self, name, **kw):
        return redirect(url_for("login", next=request.path))


admin = Admin(app, name="Base de données", index_view=SecureIndex(url="/db-admin"))
admin.add_view(SecureView(Etudiant, db.session, name="Table étudiants"))


# ---------- Commandes CLI ----------
@app.cli.command("init-db")
def init_db():
    """Crée les tables."""
    db.create_all()
    print("Tables créées.")


@app.cli.command("seed")
def seed():
    """Insère des données FICTIVES."""
    import random
    db.create_all()
    noms = ["Ben Ali", "Trabelsi", "Gharbi", "Mansour", "Jlassi", "Haddad", "Karray",
            "Sassi", "Bouzid", "Chaabane", "Dridi", "Ferchichi"]
    prenoms = ["Ahmed", "Salma", "Yassine", "Nour", "Mehdi", "Ines", "Omar", "Rania",
               "Aymen", "Sirine", "Walid", "Amel"]
    random.seed(1)
    for i in range(1, 25):
        n, p = random.choice(noms), random.choice(prenoms)
        numero = f"ETU{2024000 + i}"
        if Etudiant.query.filter_by(numero=numero).first():
            continue
        db.session.add(Etudiant(
            numero=numero, nom=n, prenom=p,
            email=f"{p.lower()}.{n.lower().replace(' ', '')}{i}@exemple.tn",
            filiere=random.choice(FILIERES), niveau=random.choice(NIVEAUX)))
    db.session.commit()
    print("Données fictives insérées.")


with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
