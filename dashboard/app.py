"""Application Web du tableau de bord (Flask).

Lecture seule : le tableau de bord ne modifie jamais la base.
L'accès est protégé par une page de connexion (identifiants dans config.yaml,
admin / admin par défaut : à changer avant tout déploiement).

Lancement depuis la racine du projet :
    python -m dashboard.app
"""

import csv
import hmac
import io
import json
import secrets
import time
from datetime import date, datetime, timedelta

from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for

from common.events import TIMESTAMP_FORMAT
from edge import database

CONFIG_PATH = "config/config.yaml"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000
DEFAULT_STATUS_FILE = "data/status.json"
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin"

# Anti force brute : après 5 échecs de connexion, l'adresse est bloquée 60 secondes
MAX_FAILED_LOGINS = 5
LOGIN_LOCK_SECONDS = 60
_monotonic = time.monotonic  # remplaçable dans les tests

# Colonnes de l'export CSV : celles du contrat commun, dans le même ordre
CSV_COLUMNS = (
    "event_id", "timestamp", "camera_id", "track_id",
    "status", "confidence", "frames_observed",
)

# Le navigateur n'a le droit de charger que des fichiers de ce serveur :
# aucune ressource externe, ce qui garantit le fonctionnement hors-ligne.
CONTENT_SECURITY_POLICY = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"

# Au-delà de cette durée, les jours sans passage ne sont pas ajoutés au graphique
MAX_JOURS_REMPLIS = 400

# Champs numériques lus (s'ils existent) dans le fichier d'état système
_CHAMPS_ETAT = ("fps", "temperature_c")


class BadRequest(ValueError):
    """Paramètre de requête invalide (renvoyé en erreur 400)."""


def load_settings(config_path: str = CONFIG_PATH) -> dict:
    """Section 'dashboard' de config.yaml (hôte, port, état système, connexion)."""
    try:
        import yaml

        with open(config_path, encoding="utf-8") as f:
            section = (yaml.safe_load(f) or {}).get("dashboard") or {}
    except (OSError, ImportError):
        section = {}
    login = section.get("login") or {}
    return {
        "host": section.get("host", DEFAULT_HOST),
        "port": int(section.get("port", DEFAULT_PORT)),
        "status_file": section.get("status_file", DEFAULT_STATUS_FILE),
        "login_required": bool(login.get("enabled", True)),
        "username": str(login.get("username", DEFAULT_USERNAME)),
        "password": str(login.get("password", DEFAULT_PASSWORD)),
        "secret_key": str(login["secret_key"]) if login.get("secret_key") else None,
    }


def _parse_day(texte: str, nom: str) -> date:
    try:
        return datetime.strptime(texte, "%Y-%m-%d").date()
    except ValueError:
        raise BadRequest(f"{nom} invalide : {texte!r} (attendu : AAAA-MM-JJ)") from None


def parse_period(args) -> tuple:
    """Lit les paramètres 'debut' et 'fin' (dates AAAA-MM-JJ, fin incluse).

    Retourne (start, end) au format des horodatages de la base : start inclus,
    end exclu (minuit du lendemain de 'fin'). Chaque borne vaut None si absente.
    """
    debut = args.get("debut")
    fin = args.get("fin")
    start = end = None
    d1 = d2 = None
    if debut:
        d1 = _parse_day(debut, "debut")
        start = datetime.combine(d1, datetime.min.time()).strftime(TIMESTAMP_FORMAT)
    if fin:
        d2 = _parse_day(fin, "fin")
        end = datetime.combine(d2 + timedelta(days=1), datetime.min.time()).strftime(
            TIMESTAMP_FORMAT
        )
    if d1 and d2 and d1 > d2:
        raise BadRequest("debut doit être antérieur ou égal à fin")
    return start, end


def fill_days(rows: list, args) -> list:
    """Ajoute les jours sans passage (avec des zéros) entre les bornes."""
    if not rows:
        return []
    premier = _parse_day(args["debut"], "debut") if args.get("debut") else _parse_day(rows[0]["day"], "day")
    dernier = _parse_day(args["fin"], "fin") if args.get("fin") else _parse_day(rows[-1]["day"], "day")
    if (dernier - premier).days > MAX_JOURS_REMPLIS:
        return rows  # période trop longue : on garde seulement les jours avec passages
    existants = {r["day"]: r for r in rows}
    vide = {"total": 0, "helmet": 0, "no_helmet": 0, "uncertain": 0}
    complet, jour = [], premier
    while jour <= dernier:
        cle = jour.isoformat()
        complet.append(existants.get(cle, {"day": cle, **vide}))
        jour += timedelta(days=1)
    return complet


def csv_safe(value):
    """Neutralise les formules : un tableur exécute un texte commençant par = + - @."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def read_system_status(status_file: str):
    """État système écrit par le traitement embarqué (fichier JSON optionnel).

    Format détaillé dans docs/etat-systeme.md. Retourne None si le fichier est
    absent ou illisible. Sinon, un dictionnaire avec fps, temperature_c
    (nombres ou None) et last_frame_at (texte ou None).
    """
    try:
        with open(status_file, encoding="utf-8") as f:
            brut = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(brut, dict):
        return None
    etat = {}
    for champ in _CHAMPS_ETAT:
        valeur = brut.get(champ)
        etat[champ] = (
            valeur if isinstance(valeur, (int, float)) and not isinstance(valeur, bool) else None
        )
    derniere = brut.get("last_frame_at")
    etat["last_frame_at"] = derniere if isinstance(derniere, str) else None
    return etat


def _egaux(a: str, b: str) -> bool:
    """Comparaison en temps constant (accepte les accents)."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def create_app(
    db_path: str = None,
    now=None,
    status_file: str = None,
    login_required: bool = None,
    credentials: tuple = None,
    secret_key: str = None,
) -> Flask:
    """Fabrique l'application.

    db_path        : chemin de la base (défaut : config.yaml)
    now            : fonction renvoyant l'heure actuelle (pour les tests)
    status_file    : fichier d'état système (défaut : config.yaml)
    login_required : False pour désactiver la connexion (défaut : config.yaml, sinon True)
    credentials    : (identifiant, mot de passe) (défaut : config.yaml, sinon admin / admin)
    secret_key     : clé de signature des sessions (défaut : config.yaml, sinon aléatoire :
                     les connexions sont alors perdues à chaque redémarrage)
    """
    app = Flask(__name__)
    reglages = load_settings()
    app.config["DB_PATH"] = database.init_db(db_path)
    app.config["STATUS_FILE"] = status_file or reglages["status_file"]
    app.config["HOST"] = reglages["host"]
    app.config["PORT"] = reglages["port"]
    app.config["LOGIN_REQUIRED"] = (
        reglages["login_required"] if login_required is None else bool(login_required)
    )
    identifiant, mot_de_passe = credentials or (reglages["username"], reglages["password"])
    app.config.update(
        SECRET_KEY=secret_key or reglages["secret_key"] or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    maintenant = now or datetime.now
    echecs = {}  # adresse -> instants des échecs de connexion récents

    def db():
        return app.config["DB_PATH"]

    def trop_d_echecs(adresse: str) -> bool:
        recents = [t for t in echecs.get(adresse, []) if _monotonic() - t < LOGIN_LOCK_SECONDS]
        if recents:
            echecs[adresse] = recents
        else:
            echecs.pop(adresse, None)
        return len(recents) >= MAX_FAILED_LOGINS

    @app.errorhandler(BadRequest)
    def mauvaise_requete(erreur):
        return jsonify(error=str(erreur)), 400

    @app.before_request
    def exiger_connexion():
        """Tout est protégé, sauf la page de connexion et les fichiers statiques."""
        if not app.config["LOGIN_REQUIRED"] or session.get("user"):
            return None
        if request.endpoint in (None, "login", "static"):
            return None
        if request.path.startswith("/api/") or request.path == "/export.csv":
            return jsonify(error="authentification requise"), 401
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """Page de connexion."""
        if not app.config["LOGIN_REQUIRED"] or session.get("user"):
            return redirect(url_for("index"))
        erreur, code = None, 200
        if request.method == "POST":
            adresse = request.remote_addr or "?"
            if trop_d_echecs(adresse):
                erreur, code = "Trop de tentatives. Réessayez dans une minute.", 429
            else:
                ok_id = _egaux(request.form.get("username", ""), identifiant)
                ok_mdp = _egaux(request.form.get("password", ""), mot_de_passe)
                if ok_id and ok_mdp:
                    echecs.pop(adresse, None)
                    session.clear()
                    session["user"] = identifiant
                    # toujours vers l'accueil : pas de redirection vers une adresse choisie par l'URL
                    return redirect(url_for("index"))
                echecs.setdefault(adresse, []).append(_monotonic())
                erreur, code = "Identifiant ou mot de passe incorrect.", 401
        return render_template("login.html", erreur=erreur), code

    @app.post("/logout")
    def logout():
        """Déconnexion."""
        session.clear()
        return redirect(url_for("login"))

    @app.get("/api/summary")
    def api_summary():
        """Totaux de la période, du jour et cumulés."""
        start, end = parse_period(request.args)
        aujourd_hui = maintenant().date()
        debut_jour = datetime.combine(aujourd_hui, datetime.min.time())
        return jsonify(
            period=database.stats_summary(start, end, db_path=db()),
            today=database.stats_summary(
                debut_jour.strftime(TIMESTAMP_FORMAT),
                (debut_jour + timedelta(days=1)).strftime(TIMESTAMP_FORMAT),
                db_path=db(),
            ),
            total=database.stats_summary(db_path=db()),
        )

    @app.get("/api/hourly")
    def api_hourly():
        """Passages par heure de la journée, cumulés sur la période."""
        start, end = parse_period(request.args)
        return jsonify(database.stats_by_hour(start, end, db_path=db()))

    @app.get("/api/daily")
    def api_daily():
        """Passages par jour, jours vides compris."""
        start, end = parse_period(request.args)
        return jsonify(fill_days(database.stats_by_day(start, end, db_path=db()), request.args))

    @app.get("/api/recent")
    def api_recent():
        """Derniers passages (de 1 à 200, 20 par défaut)."""
        try:
            limite = int(request.args.get("limit", 20))
        except ValueError:
            raise BadRequest("limit doit être un entier") from None
        limite = max(1, min(limite, 200))
        return jsonify([e.to_dict() for e in database.get_events(limit=limite, db_path=db())])

    @app.get("/api/status")
    def api_status():
        """Dernier événement reçu, état système (si disponible) et heure du serveur.

        server_epoch (secondes depuis 1970) permet au navigateur de détecter une
        horloge du serveur déréglée, sans dépendre des fuseaux horaires.
        """
        dernier = database.get_last_event(db_path=db())
        heure = maintenant()
        return jsonify(
            now=heure.strftime(TIMESTAMP_FORMAT),
            server_epoch=int(heure.timestamp()),
            event_count=database.count_events(db_path=db()),
            last_event=dernier.to_dict() if dernier else None,
            system=read_system_status(app.config["STATUS_FILE"]),
        )

    @app.get("/")
    def index():
        """Page du tableau de bord."""
        return render_template(
            "index.html",
            login_required=app.config["LOGIN_REQUIRED"],
            user=session.get("user"),
        )

    @app.get("/export.csv")
    def export_csv():
        """Export des passages de la période, du plus ancien au plus récent.

        Paramètres : debut, fin (comme l'API) ; sep=semicolon pour un fichier
        séparé par des points-virgules (Excel en français).
        """
        start, end = parse_period(request.args)
        separateur = ";" if request.args.get("sep") == "semicolon" else ","
        sortie = io.StringIO()
        ecrivain = csv.writer(sortie, delimiter=separateur)
        ecrivain.writerow(CSV_COLUMNS)
        for evenement in database.get_events(start, end, db_path=db(), ascending=True):
            donnees = evenement.to_dict()
            ecrivain.writerow([csv_safe(donnees[c]) for c in CSV_COLUMNS])
        # dates déjà validées par parse_period : sans risque dans un nom de fichier
        debut, fin = request.args.get("debut"), request.args.get("fin")
        nom = f"passages_{debut or 'debut'}_{fin or 'fin'}.csv" if (debut or fin) else "passages_tout.csv"
        return Response(
            "﻿" + sortie.getvalue(),  # BOM : Excel reconnaît l'UTF-8
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{nom}"'},
        )

    @app.after_request
    def ajouter_entetes(reponse):
        reponse.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        reponse.headers.setdefault("X-Content-Type-Options", "nosniff")
        if request.path.startswith("/api/") or request.path in ("/export.csv", "/login", "/logout"):
            reponse.headers["Cache-Control"] = "no-store"  # chiffres toujours à jour
        return reponse

    return app


if __name__ == "__main__":
    application = create_app()
    # debug=False : le mode debug de Flask permet d'exécuter du code à distance
    application.run(
        host=application.config["HOST"], port=application.config["PORT"], debug=False
    )
