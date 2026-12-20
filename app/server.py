"""Serveur HTTP Python et routeur principal de la plateforme You Immo 2027."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sqlite3
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

from app import io_utils, ui
from database import DEFAULT_DB_PATH, db_session, init_db
from database import repositories as repo


def _to_int(val: str | None) -> int | None:
    if val is None or not str(val).strip():
        return None
    return int(str(val).strip())


def _redirect(location: str, msg: str = "", err: str = "") -> tuple[int, list[tuple[str, str]], bytes]:
    params = {}
    if msg:
        params["msg"] = msg
    if err:
        params["err"] = err
    if params:
        sep = "&" if "?" in location else "?"
        location = f"{location}{sep}{urlencode(params)}"
    return 303, [("Location", location)], b""


def _html_response(html_body: str, status: int = 200) -> tuple[int, list[tuple[str, str]], bytes]:
    return status, [("Content-Type", "text/html; charset=utf-8")], html_body.encode("utf-8")


def _file_response(
    data: bytes,
    filename: str,
    content_type: str = "application/octet-stream",
) -> tuple[int, list[tuple[str, str]], bytes]:
    safe_name = filename.replace('"', "")
    headers = [
        ("Content-Type", content_type),
        ("Content-Disposition", f'attachment; filename="{safe_name}"'),
    ]
    return 200, headers, data


def _friendly_db_error(exc: Exception) -> str:
    if isinstance(exc, sqlite3.IntegrityError):
        msg = str(exc)
        if "UNIQUE constraint failed" in msg:
            return "Cet enregistrement existe déjà (nom ou numéro CNI/électeur en doublon)."
        return f"Contrainte de base de données non respectée : {msg}"
    return str(exc)


class RouterApp:
    """Routeur HTTP découplé du serveur pour exécution directe et tests unitaires."""

    def __init__(
        self,
        db_path: Path | str = DEFAULT_DB_PATH,
        uploads_dir: Path | str = io_utils.UPLOADS_DIR,
        require_auth: bool = True,
    ) -> None:
        self.db_path = db_path
        self.uploads_dir = Path(uploads_dir)
        self.require_auth = require_auth
        self.auth_user = os.environ.get("YOU_IMMO_USER", "admin")
        self.auth_pass = os.environ.get("YOU_IMMO_PASS", "youimmo2027")
        self.secret_key = os.environ.get("YOU_IMMO_SECRET", "you-immo-2027-secret-key").encode("utf-8")
        init_db(self.db_path, seed=True)

    def _sign_session(self, username: str) -> str:
        sig = hmac.new(self.secret_key, username.encode("utf-8"), hashlib.sha256).hexdigest()
        return f"{username}:{sig}"

    def _is_authenticated(self, cookie_header: str) -> bool:
        if not self.require_auth:
            return True
        if not cookie_header:
            return False
        cookie = SimpleCookie()
        cookie.load(cookie_header)
        morsel = cookie.get("you_immo_session")
        if not morsel or ":" not in morsel.value:
            return False
        username, _ = morsel.value.split(":", 1)
        expected = self._sign_session(username)
        return hmac.compare_digest(morsel.value, expected)

    def handle(
        self,
        method: str,
        raw_path: str,
        form: dict[str, list[str]] | None = None,
        files: dict[str, dict[str, Any]] | None = None,
        cookie_header: str = "",
    ) -> tuple[int, list[tuple[str, str]], bytes]:
        parsed = urlparse(raw_path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)
        msg = qs.get("msg", [""])[0]
        err = qs.get("err", [""])[0]
        form = form or {}
        files = files or {}

        def fget(key: str, default: str = "") -> str:
            vals = form.get(key)
            return vals[0] if vals else default

        def fget_list(key: str) -> list[int]:
            return [int(v) for v in form.get(key, []) if v.strip().isdigit()]

        # Routes d'authentification publiques
        if path == "/login":
            if method == "GET":
                return _html_response(ui.layout.render_login_page(err=err))
            if method == "POST":
                u = fget("username").strip()
                p = fget("password")
                with db_session(self.db_path) as conn:
                    user_row = repo.authenticate_user(conn, u, p)
                is_env_admin = hmac.compare_digest(u, self.auth_user) and hmac.compare_digest(p, self.auth_pass)
                if user_row or is_env_admin:
                    uname = user_row["username"] if user_row else self.auth_user
                    token = self._sign_session(uname)
                    return 303, [
                        ("Location", "/"),
                        ("Set-Cookie", f"you_immo_session={token}; Path=/; HttpOnly; SameSite=Lax"),
                    ], b""
                return _redirect("/login", err="Identifiant ou mot de passe incorrect.")

        if path == "/logout":
            return 303, [
                ("Location", "/login"),
                ("Set-Cookie", "you_immo_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"),
            ], b""

        if not self._is_authenticated(cookie_header):
            return _redirect("/login")

        with db_session(self.db_path) as conn:
            stats = repo.get_global_stats(conn)

            # -------------------- GET ROUTES --------------------
            if method == "GET":
                if path == "/":
                    departements = repo.list_departements(conn)
                    return _html_response(ui.render_communes_home([], stats, msg=msg, err=err, departements=departements))

                if m := re.fullmatch(r"/departements/(\d+)", path):
                    dept_id = int(m.group(1))
                    dept = repo.get_departement(conn, dept_id)
                    if not dept:
                        return _html_response("<h1>Département introuvable</h1>", 404)
                    communes = repo.list_communes(conn, departement_id=dept_id)
                    return _html_response(ui.render_departement_detail(dept, communes, stats, msg=msg, err=err))

                if m := re.fullmatch(r"/communes/(\d+)", path):
                    commune_id = int(m.group(1))
                    commune = repo.get_commune(conn, commune_id)
                    if not commune:
                        return _html_response("<h1>Commune introuvable</h1>", 404)
                    sc_id = _to_int(qs.get("sous_commune_id", [None])[0])
                    tab = qs.get("tab", ["quartiers"])[0]
                    sous_communes = repo.list_sous_communes(conn, commune_id)
                    quartiers = repo.list_quartiers(conn, commune_id, sous_commune_id=sc_id)
                    lieux = repo.list_lieux_de_vote(conn, commune_id)
                    return _html_response(
                        ui.render_commune_detail(
                            commune, sous_communes, quartiers, lieux, stats,
                            selected_sc_id=sc_id, active_tab=tab, msg=msg, err=err,
                        )
                    )

                if m := re.fullmatch(r"/quartiers/(\d+)", path):
                    quartier_id = int(m.group(1))
                    quartier = repo.get_quartier(conn, quartier_id)
                    if not quartier:
                        return _html_response("<h1>Quartier introuvable</h1>", 404)
                    responsables = repo.list_militants_by_quartier(conn, quartier_id, only_responsables=True)
                    militants = repo.list_militants_by_quartier(conn, quartier_id, only_responsables=None)
                    lieux_rattaches = repo.get_lieux_vote_for_quartier(conn, quartier_id)
                    lieux_commune = repo.list_lieux_de_vote(conn, quartier["commune_id"])
                    return _html_response(
                        ui.render_quartier_detail(
                            quartier, responsables, militants, lieux_rattaches, lieux_commune, stats, msg=msg, err=err
                        )
                    )

                if m := re.fullmatch(r"/lieux-de-vote/(\d+)", path):
                    lv_id = int(m.group(1))
                    lieu = repo.get_lieu_de_vote(conn, lv_id)
                    if not lieu:
                        return _html_response("<h1>Lieu de vote introuvable</h1>", 404)
                    quartiers_lies = repo.get_quartiers_for_lieu_vote(conn, lv_id)
                    tous_quartiers = repo.list_quartiers(conn, lieu["commune_id"])
                    militants = repo.list_militants_by_lieu_vote(conn, lv_id)
                    return _html_response(
                        ui.render_lieu_vote_detail(
                            lieu, quartiers_lies, tous_quartiers, militants, stats, msg=msg, err=err
                        )
                    )

                if path == "/audiences":
                    audiences = repo.list_audiences(conn)
                    return _html_response(ui.render_audiences_page(audiences, stats, msg=msg, err=err))

                if m := re.fullmatch(r"/audiences/(\d+)", path):
                    aud_id = int(m.group(1))
                    audience = repo.get_audience(conn, aud_id)
                    if not audience:
                        return _html_response("<h1>Audience introuvable</h1>", 404)
                    participants = repo.list_audience_participants(conn, aud_id)
                    militants = repo.list_all_militants(conn)
                    alliances = repo.list_alliances(conn)
                    return _html_response(
                        ui.render_audience_detail(
                            audience, participants, militants, alliances, stats, msg=msg, err=err
                        )
                    )

                if path == "/alliances":
                    alliances = repo.list_alliances(conn)
                    communes = repo.list_communes(conn)
                    quartiers = repo.list_all_quartiers_with_commune(conn)
                    return _html_response(
                        ui.render_alliances_page(alliances, communes, quartiers, stats, msg=msg, err=err)
                    )

                if path == "/transferts":
                    transferts = repo.list_transferts(conn)
                    quartiers = repo.list_all_quartiers_with_commune(conn)
                    lieux = repo.list_lieux_de_vote(conn)
                    return _html_response(
                        ui.render_transferts_page(transferts, quartiers, lieux, stats, msg=msg, err=err)
                    )

                if path == "/non-votants":
                    inclure = qs.get("historique", ["0"])[0] == "1"
                    non_votants = repo.list_non_votants(conn, inclure_transformes=inclure)
                    quartiers = repo.list_all_quartiers_with_commune(conn)
                    lieux = repo.list_lieux_de_vote(conn)
                    return _html_response(
                        ui.render_non_votants_page(
                            non_votants, quartiers, lieux, inclure, stats, msg=msg, err=err
                        )
                    )

                if path == "/recherche":
                    q = qs.get("q", [""])[0].strip()
                    results = repo.search_global(conn, q) if q else None
                    return _html_response(ui.render_search_page(q, results, stats))

                if path == "/utilisateurs":
                    users = repo.list_users(conn)
                    return _html_response(ui.render_users_page(users, stats, msg=msg, err=err))

                if path == "/ag":
                    ags = repo.list_ags(conn)
                    return _html_response(ui.render_ags_page(ags, stats, msg=msg, err=err))

                if path == "/ag/postes":
                    rows = conn.execute(
                        """
                        SELECT p.*, ag.titre AS ag_titre, ag.id AS ag_id
                        FROM ag_participants p
                        JOIN assemblees_generales ag ON ag.id = p.ag_id
                        ORDER BY ag.date_ag DESC, p.poste ASC, p.nom ASC, p.prenom ASC
                        """
                    ).fetchall()
                    return _html_response(ui.render_ag_postes_page(rows, stats, msg=msg, err=err))

                if m := re.fullmatch(r"/ag/(\d+)", path):
                    ag_id = int(m.group(1))
                    ag = repo.get_ag(conn, ag_id)
                    if not ag:
                        return _html_response("<h1>Assemblée Générale introuvable</h1>", 404)
                    participants = repo.list_ag_participants(conn, ag_id)
                    return _html_response(ui.render_ag_detail(ag, participants, stats, msg=msg, err=err))

                if m := re.fullmatch(r"/export/ag/(\d+)\.csv", path):
                    ag_id = int(m.group(1))
                    rows = repo.list_ag_participants(conn, ag_id)
                    headers = ["numero", "prenom", "nom", "poste", "commune_quartier", "telephone", "present"]
                    data = [
                        [idx, r["prenom"], r["nom"], r["poste"], r["commune_quartier"], r["telephone"], "Oui" if r["est_present"] else "Non"]
                        for idx, r in enumerate(rows, start=1)
                    ]
                    return _file_response(io_utils.rows_to_csv_bytes(headers, data), f"assemblee_generale_{ag_id}.csv", "text/csv; charset=utf-8")

                # --- Routes de modification (GET) ---
                if m := re.fullmatch(r"/departements/(\d+)/edit", path):
                    d = repo.get_departement(conn, int(m.group(1)))
                    if not d:
                        return _html_response("<h1>Département introuvable</h1>", 404)
                    fields = (
                        f'<div class="form-field"><label>Nom *</label><input type="text" name="nom" value="{ui.layout.e(d["nom"])}" required></div>'
                        f'<div class="form-field"><label>Région</label><input type="text" name="region" value="{ui.layout.e(d["region"])}"></div>'
                    )
                    return _html_response(ui.layout.render_edit_form(f"Modifier : {d['nom']}", "communes", f"/departements/{d['id']}/edit", "/", fields, stats))

                if m := re.fullmatch(r"/communes/(\d+)/edit", path):
                    c = repo.get_commune(conn, int(m.group(1)))
                    if not c:
                        return _html_response("<h1>Commune introuvable</h1>", 404)
                    fields = (
                        f'<div class="form-field"><label>Nom *</label><input type="text" name="nom" value="{ui.layout.e(c["nom"])}" required></div>'
                        f'<div class="form-field"><label>Département</label><input type="text" name="departement" value="{ui.layout.e(c["departement"])}"></div>'
                        f'<div class="form-field"><label>Cible principale ?</label><select name="est_cible_principale">'
                        f'<option value="0" {"selected" if not c["est_cible_principale"] else ""}>Non</option>'
                        f'<option value="1" {"selected" if c["est_cible_principale"] else ""}>Oui</option></select></div>'
                    )
                    return _html_response(ui.layout.render_edit_form(f"Modifier : {c['nom']}", "communes", f"/communes/{c['id']}/edit", "/", fields, stats))

                if m := re.fullmatch(r"/sous-communes/(\d+)/edit", path):
                    sc = repo.get_sous_commune(conn, int(m.group(1)))
                    if not sc:
                        return _html_response("<h1>Sous-commune introuvable</h1>", 404)
                    fields = (
                        f'<div class="form-field"><label>Nom *</label><input type="text" name="nom" value="{ui.layout.e(sc["nom"])}" required></div>'
                        f'<div class="form-field"><label>Description</label><input type="text" name="description" value="{ui.layout.e(sc["description"] or "")}"></div>'
                    )
                    return _html_response(ui.layout.render_edit_form(f"Modifier : {sc['nom']}", "communes", f"/sous-communes/{sc['id']}/edit", f"/communes/{sc['commune_id']}#sous-communes", fields, stats))

                if m := re.fullmatch(r"/quartiers/(\d+)/edit", path):
                    q = repo.get_quartier(conn, int(m.group(1)))
                    if not q:
                        return _html_response("<h1>Quartier introuvable</h1>", 404)
                    scs = repo.list_sous_communes(conn, q["commune_id"])
                    sc_opts = '<option value="">-- Direct --</option>' + "".join(
                        f'<option value="{s["id"]}" {"selected" if s["id"]==q["sous_commune_id"] else ""}>{ui.layout.e(s["nom"])}</option>' for s in scs
                    )
                    fields = (
                        f'<div class="form-field"><label>Nom *</label><input type="text" name="nom" value="{ui.layout.e(q["nom"])}" required></div>'
                        f'<div class="form-field"><label>Sous-commune</label><select name="sous_commune_id">{sc_opts}</select></div>'
                        f'<div class="form-field"><label>Population estimée</label><input type="number" name="population_estimee" value="{ui.layout.e(q["population_estimee"] or "")}"></div>'
                    )
                    return _html_response(ui.layout.render_edit_form(f"Modifier : {q['nom']}", "communes", f"/quartiers/{q['id']}/edit", f"/communes/{q['commune_id']}#quartiers", fields, stats))

                if m := re.fullmatch(r"/lieux-de-vote/(\d+)/edit", path):
                    lv = repo.get_lieu_de_vote(conn, int(m.group(1)))
                    if not lv:
                        return _html_response("<h1>Lieu de vote introuvable</h1>", 404)
                    fields = (
                        f'<div class="form-field"><label>Nom *</label><input type="text" name="nom" value="{ui.layout.e(lv["nom"])}" required></div>'
                        f'<div class="form-field"><label>Adresse</label><input type="text" name="adresse" value="{ui.layout.e(lv["adresse"] or "")}"></div>'
                        f'<div class="form-field"><label>Nombre de bureaux</label><input type="number" name="nombre_bureaux" min="1" value="{lv["nombre_bureaux"]}"></div>'
                    )
                    return _html_response(ui.layout.render_edit_form(f"Modifier : {lv['nom']}", "communes", f"/lieux-de-vote/{lv['id']}/edit", f"/communes/{lv['commune_id']}#lieux-vote", fields, stats))

                if m := re.fullmatch(r"/militants/(\d+)/edit", path):
                    mil = repo.get_militant(conn, int(m.group(1)))
                    if not mil:
                        return _html_response("<h1>Militant introuvable</h1>", 404)
                    q = repo.get_quartier(conn, mil["quartier_id"])
                    lvs = repo.list_lieux_de_vote(conn, q["commune_id"]) if q else []
                    lv_opts = '<option value="">-- Non précisé --</option>' + "".join(
                        f'<option value="{lv["id"]}" {"selected" if lv["id"]==mil["lieu_vote_id"] else ""}>{ui.layout.e(lv["nom"])}</option>' for lv in lvs
                    )
                    fields = (
                        f'<div class="form-field"><label>Prénom *</label><input type="text" name="prenom" value="{ui.layout.e(mil["prenom"])}" required></div>'
                        f'<div class="form-field"><label>Nom *</label><input type="text" name="nom" value="{ui.layout.e(mil["nom"])}" required></div>'
                        f'<div class="form-field"><label>Téléphone</label><input type="text" name="telephone" value="{ui.layout.e(mil["telephone"] or "")}"></div>'
                        f'<div class="form-field"><label>N° CNI</label><input type="text" name="numero_cni" value="{ui.layout.e(mil["numero_cni"] or "")}"></div>'
                        f'<div class="form-field"><label>Lieu de vote</label><select name="lieu_vote_id">{lv_opts}</select></div>'
                        f'<div class="form-field"><label>Responsable ?</label><select name="est_responsable"><option value="0" {"selected" if not mil["est_responsable"] else ""}>Non</option><option value="1" {"selected" if mil["est_responsable"] else ""}>Oui</option></select></div>'
                        f'<div class="form-field"><label>Coordinateur ?</label><select name="est_coordinateur"><option value="0" {"selected" if not mil["est_coordinateur"] else ""}>Non</option><option value="1" {"selected" if mil["est_coordinateur"] else ""}>Oui</option></select></div>'
                        f'<div class="form-field"><label>Fonction</label><input type="text" name="fonction" value="{ui.layout.e(mil["fonction"] or "")}"></div>'
                        f'<div class="form-field"><label>Statut électoral</label><select name="statut_electoral">'
                        f'<option value="votant_disponible" {"selected" if mil["statut_electoral"]=="votant_disponible" else ""}>Votant disponible</option>'
                        f'<option value="non_votant" {"selected" if mil["statut_electoral"]=="non_votant" else ""}>CNI Non-votant</option>'
                        f'<option value="en_cours_inscription" {"selected" if mil["statut_electoral"]=="en_cours_inscription" else ""}>Inscription en cours</option>'
                        f'<option value="a_transferer" {"selected" if mil["statut_electoral"]=="a_transferer" else ""}>À transférer</option>'
                        f'<option value="transfert_en_cours" {"selected" if mil["statut_electoral"]=="transfert_en_cours" else ""}>Transfert en cours</option></select></div>'
                    )
                    return _html_response(ui.layout.render_edit_form(f"Modifier : {mil['prenom']} {mil['nom']}", "communes", f"/militants/{mil['id']}/edit", f"/quartiers/{mil['quartier_id']}", fields, stats))

                if m := re.fullmatch(r"/audiences/(\d+)/edit", path):
                    aud = repo.get_audience(conn, int(m.group(1)))
                    if not aud:
                        return _html_response("<h1>Audience introuvable</h1>", 404)
                    fields = (
                        f'<div class="form-field"><label>Objet *</label><input type="text" name="objet" value="{ui.layout.e(aud["objet"])}" required></div>'
                        f'<div class="form-field"><label>Date</label><input type="text" name="date_audience" value="{ui.layout.e(aud["date_audience"])}"></div>'
                        f'<div class="form-field"><label>Lieu</label><input type="text" name="lieu" value="{ui.layout.e(aud["lieu"])}"></div>'
                        f'<div class="form-field"><label>Compte-rendu</label><textarea name="compte_rendu" rows="2">{ui.layout.e(aud["compte_rendu"] or "")}</textarea></div>'
                        f'<div class="form-field"><label>Décisions</label><textarea name="decisions_actions" rows="2">{ui.layout.e(aud["decisions_actions"] or "")}</textarea></div>'
                    )
                    return _html_response(ui.layout.render_edit_form(f"Modifier audience", "audiences", f"/audiences/{aud['id']}/edit", "/audiences", fields, stats))

                if m := re.fullmatch(r"/audiences/(\d+)/participants/(\d+)/edit", path):
                    aud_id, pid = int(m.group(1)), int(m.group(2))
                    p = repo.get_audience_participant(conn, pid)
                    if not p:
                        return _html_response("<h1>Participant introuvable</h1>", 404)
                    fields = (
                        f'<div class="form-field"><label>Prénom *</label><input type="text" name="prenom_libre" value="{ui.layout.e(p["prenom_libre"] or "")}" required></div>'
                        f'<div class="form-field"><label>Nom *</label><input type="text" name="nom_libre" value="{ui.layout.e(p["nom_libre"] or "")}" required></div>'
                        f'<div class="form-field"><label>Adresse</label><input type="text" name="adresse_libre" value="{ui.layout.e(p["adresse_libre"] or "")}"></div>'
                        f'<div class="form-field"><label>Téléphone</label><input type="text" name="telephone_libre" value="{ui.layout.e(p["telephone_libre"] or "")}"></div>'
                    )
                    return _html_response(ui.layout.render_edit_form("Modifier participant", "audiences", f"/audiences/{aud_id}/participants/{pid}/edit", f"/audiences/{aud_id}", fields, stats))

                if m := re.fullmatch(r"/alliances/(\d+)/edit", path):
                    al = repo.get_alliance(conn, int(m.group(1)))
                    if not al:
                        return _html_response("<h1>Alliance introuvable</h1>", 404)
                    fields = (
                        f'<div class="form-field"><label>Organisation *</label><input type="text" name="nom_organisation" value="{ui.layout.e(al["nom_organisation"])}" required></div>'
                        f'<div class="form-field"><label>Leader *</label><input type="text" name="leader_nom" value="{ui.layout.e(al["leader_nom"])}" required></div>'
                        f'<div class="form-field"><label>Téléphone</label><input type="text" name="telephone" value="{ui.layout.e(al["telephone"] or "")}"></div>'
                        f'<div class="form-field"><label>Poids estimé</label><input type="number" name="poids_electoral_estime" value="{ui.layout.e(al["poids_electoral_estime"] or "")}"></div>'
                        f'<div class="form-field"><label>Statut</label><select name="statut">'
                        f'<option value="en_discussion" {"selected" if al["statut"]=="en_discussion" else ""}>En discussion</option>'
                        f'<option value="confirmee" {"selected" if al["statut"]=="confirmee" else ""}>Confirmée</option>'
                        f'<option value="inactive" {"selected" if al["statut"]=="inactive" else ""}>Inactive</option></select></div>'
                        f'<div class="form-field"><label>Notes</label><input type="text" name="notes" value="{ui.layout.e(al["notes"] or "")}"></div>'
                    )
                    return _html_response(ui.layout.render_edit_form(f"Modifier : {al['nom_organisation']}", "alliances", f"/alliances/{al['id']}/edit", "/alliances", fields, stats))

                # --- Documents & Imports/Exports ---
                if path == "/documents":
                    cat = qs.get("cat", ["tous"])[0]
                    documents = repo.list_documents(conn, categorie=cat)
                    communes = repo.list_communes(conn)
                    quartiers = repo.list_all_quartiers_with_commune(conn)
                    return _html_response(
                        ui.render_documents_page(
                            documents, communes, quartiers, stats, selected_cat=cat, msg=msg, err=err
                        )
                    )

                if m := re.fullmatch(r"/documents/modele/([a-z_]+)", path):
                    fname, csv_bytes = io_utils.sample_csv_template(m.group(1))
                    return _file_response(csv_bytes, fname, "text/csv; charset=utf-8")

                if m := re.fullmatch(r"/documents/(\d+)/download", path):
                    doc = repo.get_document(conn, int(m.group(1)))
                    if not doc:
                        return _html_response("<h1>Document introuvable</h1>", 404)
                    file_path = self.uploads_dir / Path(doc["chemin_stockage"]).name
                    if not file_path.is_file():
                        return _html_response("<h1>Fichier absent sur le disque</h1>", 404)
                    return _file_response(file_path.read_bytes(), doc["nom_fichier_original"], doc["mime_type"])

                if path == "/export/militants.csv":
                    cid = _to_int(qs.get("commune_id", [None])[0])
                    qid = _to_int(qs.get("quartier_id", [None])[0])
                    rows = repo.export_militants_rows(conn, commune_id=cid, quartier_id=qid)
                    headers = [
                        "prenom", "nom", "telephone", "numero_cni", "numero_electeur",
                        "commune", "sous_commune", "quartier", "lieu_de_vote",
                        "responsable", "coordinateur", "fonction", "statut_electoral", "notes",
                    ]
                    data = [[r[h] for h in headers] for r in rows]
                    return _file_response(io_utils.rows_to_csv_bytes(headers, data), "militants_you_immo.csv", "text/csv; charset=utf-8")

                if path == "/export/quartiers.csv":
                    cid = _to_int(qs.get("commune_id", [None])[0])
                    rows = repo.export_quartiers_rows(conn, commune_id=cid)
                    headers = ["commune", "sous_commune", "quartier", "population_estimee", "nb_responsables", "nb_militants", "nb_votants"]
                    data = [[r[h] for h in headers] for r in rows]
                    return _file_response(io_utils.rows_to_csv_bytes(headers, data), "quartiers_you_immo.csv", "text/csv; charset=utf-8")

                if path == "/export/lieux-vote.csv":
                    rows = repo.list_lieux_de_vote(conn)
                    headers = ["commune", "lieu_de_vote", "adresse", "nombre_bureaux", "quartiers_rattaches"]
                    data = []
                    for r in rows:
                        qs_lies = ", ".join(q["nom"] for q in repo.get_quartiers_for_lieu_vote(conn, r["id"]))
                        data.append([r["commune_nom"], r["nom"], r["adresse"], r["nombre_bureaux"], qs_lies])
                    return _file_response(io_utils.rows_to_csv_bytes(headers, data), "lieux_de_vote_you_immo.csv", "text/csv; charset=utf-8")

                if path == "/export/non-votants.csv":
                    rows = repo.list_non_votants(conn, inclure_transformes=True)
                    headers = ["prenom", "nom", "telephone", "numero_cni", "commune", "quartier", "statut_electoral", "transforme_en_votant", "date_validation_votant", "observations"]
                    data = [
                        [r["prenom"], r["nom"], r["telephone"], r["numero_cni"], r["commune_nom"], r["quartier_nom"],
                         r["statut_electoral"], "Oui" if r["transforme_en_votant"] else "Non", r["date_validation_votant"], r["observations"]]
                        for r in rows
                    ]
                    return _file_response(io_utils.rows_to_csv_bytes(headers, data), "cartes_non_votants.csv", "text/csv; charset=utf-8")

                if path == "/export/transferts.csv":
                    rows = repo.list_transferts(conn)
                    headers = ["prenom", "nom", "telephone", "numero_cni", "commune_origine", "lieu_vote_origine", "commune_cible", "quartier", "lieu_vote_cible", "statut", "date_demande", "date_validation"]
                    data = [
                        [r["prenom"], r["nom"], r["telephone"], r["numero_cni"], r["commune_origine"], r["lieu_vote_origine"],
                         r["commune_cible_nom"], r["quartier_nom"], r["lieu_vote_cible_nom"], r["statut"], r["date_demande"], r["date_validation"]]
                        for r in rows
                    ]
                    return _file_response(io_utils.rows_to_csv_bytes(headers, data), "transferts_you_immo.csv", "text/csv; charset=utf-8")

                if path == "/export/alliances.csv":
                    rows = repo.list_alliances(conn)
                    headers = ["organisation", "leader", "telephone", "commune", "quartier", "poids_electoral_estime", "statut", "date_accord", "notes"]
                    data = [
                        [r["nom_organisation"], r["leader_nom"], r["telephone"], r["commune_nom"], r["quartier_nom"],
                         r["poids_electoral_estime"], r["statut"], r["date_accord"], r["notes"]]
                        for r in rows
                    ]
                    return _file_response(io_utils.rows_to_csv_bytes(headers, data), "alliances_you_immo.csv", "text/csv; charset=utf-8")

                if path == "/export/audiences.csv":
                    rows = repo.list_audiences(conn)
                    headers = ["date_audience", "objet", "lieu", "nb_participants", "compte_rendu", "decisions_actions"]
                    data = [[r[h] for h in headers] for r in rows]
                    return _file_response(io_utils.rows_to_csv_bytes(headers, data), "audiences_you_immo.csv", "text/csv; charset=utf-8")

                if path == "/export/sauvegarde.db":
                    db_file = Path(self.db_path)
                    if not db_file.is_file():
                        return _html_response("<h1>Base introuvable</h1>", 404)
                    return _file_response(db_file.read_bytes(), "campagne_you_immo_sauvegarde.db", "application/x-sqlite3")

                return _html_response("<h1>Page introuvable</h1>", 404)

            # -------------------- POST ROUTES --------------------
            if method == "POST":
                try:
                    if path == "/departements/create":
                        repo.create_departement(conn, nom=fget("nom"), region=fget("region", "Dakar"))
                        return _redirect("/", msg="Département ajouté avec succès.")

                    if m := re.fullmatch(r"/departements/(\d+)/edit", path):
                        repo.update_departement(conn, int(m.group(1)), fget("nom"), fget("region", "Dakar"))
                        return _redirect("/", msg="Département modifié.")

                    if m := re.fullmatch(r"/departements/(\d+)/delete", path):
                        repo.delete_departement(conn, int(m.group(1)))
                        return _redirect("/", msg="Département supprimé.")

                    if path == "/communes/create":
                        dept_id = _to_int(fget("departement_id"))
                        repo.create_commune(
                            conn,
                            nom=fget("nom"),
                            departement=fget("departement", "Keur Massar"),
                            est_cible_principale=fget("est_cible_principale") == "1",
                            departement_id=dept_id,
                        )
                        return _redirect(f"/departements/{dept_id}" if dept_id else "/", msg="Commune ajoutée avec succès.")

                    if m := re.fullmatch(r"/communes/(\d+)/sous-communes/create", path):
                        cid = int(m.group(1))
                        repo.create_sous_commune(
                            conn, cid, fget("nom"), fget("description"), quartier_ids=fget_list("quartier_ids")
                        )
                        return _redirect(f"/communes/{cid}#sous-communes", msg="Sous-comité ajouté.")

                    if m := re.fullmatch(r"/communes/(\d+)/quartiers/create", path):
                        cid = int(m.group(1))
                        repo.create_quartier(
                            conn,
                            commune_id=cid,
                            nom=fget("nom"),
                            sous_commune_id=_to_int(fget("sous_commune_id")),
                            population_estimee=_to_int(fget("population_estimee")),
                            lieu_vote_ids=fget_list("lieu_vote_ids"),
                        )
                        return _redirect(f"/communes/{cid}#quartiers", msg="Quartier ajouté avec succès.")

                    if m := re.fullmatch(r"/communes/(\d+)/lieux/create", path):
                        cid = int(m.group(1))
                        repo.create_lieu_de_vote(
                            conn,
                            commune_id=cid,
                            nom=fget("nom"),
                            adresse=fget("adresse"),
                            nombre_bureaux=_to_int(fget("nombre_bureaux")) or 1,
                            quartier_ids=fget_list("quartier_ids"),
                        )
                        return _redirect(f"/communes/{cid}#lieux-vote", msg="Lieu de vote ajouté avec succès.")

                    if m := re.fullmatch(r"/quartiers/(\d+)/militants/create", path):
                        qid = int(m.group(1))
                        est_resp = fget("est_responsable") == "1"
                        est_coord = fget("est_coordinateur") == "1"
                        statut = fget("statut_electoral", "votant_disponible")
                        repo.create_militant(
                            conn,
                            prenom=fget("prenom"),
                            nom=fget("nom"),
                            quartier_id=qid,
                            telephone=fget("telephone"),
                            numero_cni=fget("numero_cni"),
                            lieu_vote_id=_to_int(fget("lieu_vote_id")),
                            est_responsable=est_resp,
                            est_coordinateur=est_coord,
                            fonction=fget("fonction"),
                            statut_electoral=statut,
                        )
                        label = "Responsable" if est_resp else "Militant"
                        return _redirect(f"/quartiers/{qid}", msg=f"{label} ajouté avec succès.")

                    if m := re.fullmatch(r"/militants/(\d+)/promouvoir", path):
                        mid = int(m.group(1))
                        qid = _to_int(fget("quartier_id"))
                        repo.promote_militant_responsable(conn, mid)
                        target = f"/quartiers/{qid}" if qid else "/"
                        return _redirect(target, msg="Militant promu responsable du quartier.")

                    if m := re.fullmatch(r"/militants/(\d+)/delete", path):
                        mid = int(m.group(1))
                        qid = _to_int(fget("quartier_id"))
                        repo.delete_militant(conn, mid)
                        target = f"/quartiers/{qid}" if qid else "/"
                        return _redirect(target, msg="Militant supprimé.")

                    if m := re.fullmatch(r"/lieux-de-vote/(\d+)/link-quartier", path):
                        lvid = int(m.group(1))
                        qid = _to_int(fget("quartier_id"))
                        if qid:
                            repo.link_quartier_lieu_vote(conn, qid, lvid)
                        return _redirect(f"/lieux-de-vote/{lvid}", msg="Quartier rattaché à ce lieu de vote.")

                    if m := re.fullmatch(r"/lieux-de-vote/(\d+)/unlink-quartier", path):
                        lvid = int(m.group(1))
                        qid = _to_int(fget("quartier_id"))
                        if qid:
                            repo.unlink_quartier_lieu_vote(conn, qid, lvid)
                        return _redirect(f"/lieux-de-vote/{lvid}", msg="Quartier retiré de ce lieu de vote.")

                    if path == "/audiences/create":
                        aud_id = repo.create_audience(
                            conn,
                            objet=fget("objet"),
                            date_audience=fget("date_audience"),
                            lieu=fget("lieu", "Bureau You Immo"),
                            compte_rendu=fget("compte_rendu"),
                            decisions_actions=fget("decisions_actions"),
                        )
                        return _redirect(f"/audiences/{aud_id}", msg="Audience enregistrée. Vous pouvez ajouter les participants.")

                    if m := re.fullmatch(r"/audiences/(\d+)/participants/add", path):
                        aud_id = int(m.group(1))
                        repo.add_audience_participant(
                            conn,
                            audience_id=aud_id,
                            type_participant=fget("type_participant", "autre"),
                            militant_id=_to_int(fget("militant_id")),
                            alliance_id=_to_int(fget("alliance_id")),
                            prenom_libre=fget("prenom_libre"),
                            nom_libre=fget("nom_libre"),
                            adresse_libre=fget("adresse_libre"),
                            telephone_libre=fget("telephone_libre"),
                            role_ou_remarque=fget("role_ou_remarque"),
                        )
                        return _redirect(f"/audiences/{aud_id}", msg="Participant ajouté à la liste.")

                    if m := re.fullmatch(r"/audiences/(\d+)/participants/(\d+)/toggle-passe", path):
                        aud_id, pid = int(m.group(1)), int(m.group(2))
                        repo.toggle_audience_participant_passe(conn, pid)
                        return _redirect(f"/audiences/{aud_id}", msg="Statut de passage mis à jour.")

                    if path == "/alliances/create":
                        repo.create_alliance(
                            conn,
                            nom_organisation=fget("nom_organisation"),
                            leader_nom=fget("leader_nom"),
                            telephone=fget("telephone"),
                            commune_id=_to_int(fget("commune_id")),
                            quartier_id=_to_int(fget("quartier_id")),
                            poids_electoral_estime=_to_int(fget("poids_electoral_estime")),
                            statut=fget("statut", "en_discussion"),
                            notes=fget("notes"),
                        )
                        return _redirect("/alliances", msg="Alliance enregistrée.")

                    if m := re.fullmatch(r"/alliances/(\d+)/statut", path):
                        aid = int(m.group(1))
                        repo.update_alliance_statut(conn, aid, fget("statut"))
                        return _redirect("/alliances", msg="Statut de l'alliance mis à jour.")

                    if m := re.fullmatch(r"/alliances/(\d+)/delete", path):
                        repo.delete_alliance(conn, int(m.group(1)))
                        return _redirect("/alliances", msg="Alliance supprimée.")

                    if m := re.fullmatch(r"/audiences/(\d+)/delete", path):
                        repo.delete_audience(conn, int(m.group(1)))
                        return _redirect("/audiences", msg="Audience supprimée.")

                    if path == "/transferts/create":
                        qid = _to_int(fget("quartier_id"))
                        if not qid:
                            raise ValueError("Le quartier cible est obligatoire.")
                        repo.create_transfert(
                            conn,
                            prenom=fget("prenom"),
                            nom=fget("nom"),
                            quartier_id=qid,
                            commune_origine=fget("commune_origine"),
                            lieu_vote_origine=fget("lieu_vote_origine"),
                            lieu_vote_cible_id=_to_int(fget("lieu_vote_cible_id")),
                            telephone=fget("telephone"),
                            numero_cni=fget("numero_cni"),
                        )
                        return _redirect("/transferts", msg="Dossier de changement de lieu de vote ajouté.")

                    if m := re.fullmatch(r"/transferts/(\d+)/statut", path):
                        tid = int(m.group(1))
                        repo.update_transfert_statut(
                            conn,
                            transfert_id=tid,
                            statut=fget("statut"),
                            lieu_vote_cible_id=_to_int(fget("lieu_vote_cible_id")),
                        )
                        return _redirect("/transferts", msg="Statut du transfert mis à jour et synchronisé.")

                    if path == "/non-votants/create":
                        qid = _to_int(fget("quartier_id"))
                        if not qid:
                            raise ValueError("Le quartier est obligatoire.")
                        repo.create_non_votant(
                            conn,
                            prenom=fget("prenom"),
                            nom=fget("nom"),
                            quartier_id=qid,
                            telephone=fget("telephone"),
                            numero_cni=fget("numero_cni"),
                            observations=fget("observations"),
                        )
                        return _redirect("/non-votants", msg="Carte non-votant enregistrée et rattachée au quartier.")

                    if m := re.fullmatch(r"/non-votants/(\d+)/en-cours", path):
                        nv_id = int(m.group(1))
                        repo.mark_non_votant_en_cours(conn, nv_id)
                        return _redirect("/non-votants", msg="Dossier marqué en cours d'inscription.")

                    if m := re.fullmatch(r"/non-votants/(\d+)/transformer", path):
                        nv_id = int(m.group(1))
                        repo.transformer_non_votant_en_votant(
                            conn,
                            suivi_id=nv_id,
                            lieu_vote_id=_to_int(fget("lieu_vote_id")),
                        )
                        return _redirect(
                            "/non-votants",
                            msg="Carte transformée en Votant disponible et synchronisée dans la base des militants du quartier.",
                        )

                    if path == "/documents/upload":
                        up = files.get("fichier_doc")
                        if not up or not up.get("filename"):
                            raise ValueError("Veuillez sélectionner un fichier à importer.")
                        stored_name, size_bytes = io_utils.save_uploaded_file(
                            up["filename"], up["data"], uploads_dir=self.uploads_dir
                        )
                        repo.create_document(
                            conn,
                            titre=fget("titre"),
                            nom_fichier_original=up["filename"],
                            chemin_stockage=stored_name,
                            mime_type=up.get("content_type", "application/octet-stream"),
                            taille_octets=size_bytes,
                            categorie=fget("categorie", "general"),
                            commune_id=_to_int(fget("commune_id")),
                            quartier_id=_to_int(fget("quartier_id")),
                            notes=fget("notes"),
                        )
                        return _redirect("/documents", msg=f"Document « {up['filename']} » importé avec succès.")

                    if m := re.fullmatch(r"/documents/(\d+)/delete", path):
                        deleted = repo.delete_document(conn, int(m.group(1)))
                        if deleted:
                            io_utils.remove_uploaded_file(deleted["chemin_stockage"], uploads_dir=self.uploads_dir)
                        return _redirect("/documents", msg="Document supprimé.")

                    if path in ("/import/csv", "/import/liste"):
                        up = files.get("fichier_csv")
                        if not up or not up.get("data"):
                            raise ValueError("Veuillez sélectionner un fichier CSV ou Excel (.xlsx) à importer.")
                        parsed_rows = io_utils.parse_spreadsheet_dicts(up.get("filename", ""), up["data"])
                        if not parsed_rows:
                            raise ValueError("Le fichier est vide ou illisible.")
                        summary = repo.import_rows_csv(
                            conn,
                            import_type=fget("import_type", "militants"),
                            rows=parsed_rows,
                            default_quartier_id=_to_int(fget("default_quartier_id")),
                            default_commune_id=_to_int(fget("default_commune_id")),
                        )
                        target = fget("redirect_to") or "/documents"
                        msg_res = f"Import terminé : {summary['imported']} ligne(s) importée(s), {summary['skipped']} ignorée(s)."
                        if summary["errors"] and summary["imported"] == 0:
                            return _redirect(target, err=f"{msg_res} Détail : {summary['errors'][0]}")
                        return _redirect(target, msg=msg_res)

                    if path == "/import/sauvegarde":
                        up = files.get("fichier_db")
                        if not up or not up.get("data"):
                            raise ValueError("Veuillez sélectionner un fichier .db à restaurer.")
                        raw_db = up["data"]
                        if not raw_db.startswith(b"SQLite format 3\x00"):
                            raise ValueError("Le fichier fourni n'est pas une base SQLite valide.")
                        tmp_db = Path(self.db_path).with_suffix(".db.tmp")
                        tmp_db.write_bytes(raw_db)
                        try:
                            check_conn = sqlite3.connect(str(tmp_db))
                            res = check_conn.execute("PRAGMA integrity_check;").fetchone()
                            check_conn.close()
                            if not res or res[0] != "ok":
                                raise ValueError("La sauvegarde .db est corrompue.")
                            conn.commit()
                            conn.close()
                            tmp_db.replace(Path(self.db_path))
                            init_db(self.db_path, seed=False)
                        finally:
                            if tmp_db.exists():
                                tmp_db.unlink()
                        return _redirect("/documents", msg="Sauvegarde SQLite restaurée avec succès.")

                    if path == "/utilisateurs/create":
                        repo.create_user(
                            conn,
                            username=fget("username"),
                            password=fget("password"),
                            nom_complet=fget("nom_complet"),
                            role=fget("role", "agent"),
                        )
                        return _redirect("/utilisateurs", msg="Compte utilisateur créé avec succès.")

                    if m := re.fullmatch(r"/utilisateurs/(\d+)/toggle", path):
                        repo.toggle_user_actif(conn, int(m.group(1)))
                        return _redirect("/utilisateurs", msg="Statut du compte mis à jour.")

                    if m := re.fullmatch(r"/utilisateurs/(\d+)/delete", path):
                        repo.delete_user(conn, int(m.group(1)))
                        return _redirect("/utilisateurs", msg="Compte supprimé.")

                    # --- Routes de modification & suppression (POST) ---
                    if m := re.fullmatch(r"/communes/(\d+)/edit", path):
                        repo.update_commune(conn, int(m.group(1)), fget("nom"), fget("departement", "Keur Massar"), fget("est_cible_principale") == "1")
                        return _redirect("/", msg="Commune modifiée.")

                    if m := re.fullmatch(r"/communes/(\d+)/delete", path):
                        repo.delete_commune(conn, int(m.group(1)))
                        return _redirect("/", msg="Commune supprimée.")

                    if m := re.fullmatch(r"/sous-communes/(\d+)/edit", path):
                        sc_id = int(m.group(1))
                        sc = repo.get_sous_commune(conn, sc_id)
                        repo.update_sous_commune(conn, sc_id, fget("nom"), fget("description"))
                        return _redirect(f"/communes/{sc['commune_id']}#sous-communes" if sc else "/", msg="Sous-commune modifiée.")

                    if m := re.fullmatch(r"/sous-communes/(\d+)/delete", path):
                        cid = _to_int(fget("commune_id"))
                        repo.delete_sous_commune(conn, int(m.group(1)))
                        return _redirect(f"/communes/{cid}#sous-communes" if cid else "/", msg="Sous-commune supprimée.")

                    if m := re.fullmatch(r"/quartiers/(\d+)/edit", path):
                        qid = int(m.group(1))
                        q = repo.get_quartier(conn, qid)
                        repo.update_quartier(conn, qid, fget("nom"), _to_int(fget("sous_commune_id")), _to_int(fget("population_estimee")))
                        return _redirect(f"/communes/{q['commune_id']}#quartiers" if q else "/", msg="Quartier modifié.")

                    if m := re.fullmatch(r"/quartiers/(\d+)/delete", path):
                        cid = _to_int(fget("commune_id"))
                        repo.delete_quartier(conn, int(m.group(1)))
                        return _redirect(f"/communes/{cid}#quartiers" if cid else "/", msg="Quartier supprimé.")

                    if m := re.fullmatch(r"/lieux-de-vote/(\d+)/edit", path):
                        lvid = int(m.group(1))
                        lv = repo.get_lieu_de_vote(conn, lvid)
                        repo.update_lieu_de_vote(conn, lvid, fget("nom"), fget("adresse"), _to_int(fget("nombre_bureaux")) or 1)
                        return _redirect(f"/communes/{lv['commune_id']}#lieux-vote" if lv else "/", msg="Lieu de vote modifié.")

                    if m := re.fullmatch(r"/lieux-de-vote/(\d+)/delete", path):
                        cid = _to_int(fget("commune_id"))
                        repo.delete_lieu_de_vote(conn, int(m.group(1)))
                        return _redirect(f"/communes/{cid}#lieux-vote" if cid else "/", msg="Lieu de vote supprimé.")

                    if m := re.fullmatch(r"/militants/(\d+)/edit", path):
                        mid = int(m.group(1))
                        mil = repo.get_militant(conn, mid)
                        repo.update_militant(
                            conn, mid, fget("prenom"), fget("nom"), fget("telephone"), fget("numero_cni"),
                            _to_int(fget("lieu_vote_id")), fget("est_responsable") == "1", fget("est_coordinateur") == "1",
                            fget("fonction"), fget("statut_electoral", "votant_disponible"),
                        )
                        return _redirect(f"/quartiers/{mil['quartier_id']}" if mil else "/", msg="Fiche modifiée avec succès.")

                    if m := re.fullmatch(r"/audiences/(\d+)/edit", path):
                        aud_id = int(m.group(1))
                        repo.update_audience(conn, aud_id, fget("objet"), fget("date_audience"), fget("lieu", "Bureau You Immo"), fget("compte_rendu"), fget("decisions_actions"))
                        return _redirect("/audiences", msg="Audience modifiée.")

                    if m := re.fullmatch(r"/audiences/(\d+)/participants/(\d+)/edit", path):
                        aud_id, pid = int(m.group(1)), int(m.group(2))
                        repo.update_audience_participant(conn, pid, fget("prenom_libre"), fget("nom_libre"), fget("adresse_libre"), fget("telephone_libre"))
                        return _redirect(f"/audiences/{aud_id}", msg="Participant modifié.")

                    if m := re.fullmatch(r"/audiences/(\d+)/participants/(\d+)/delete", path):
                        aud_id, pid = int(m.group(1)), int(m.group(2))
                        repo.delete_audience_participant(conn, pid)
                        return _redirect(f"/audiences/{aud_id}", msg="Participant supprimé.")

                    if m := re.fullmatch(r"/alliances/(\d+)/edit", path):
                        repo.update_alliance(
                            conn, int(m.group(1)), fget("nom_organisation"), fget("leader_nom"), fget("telephone"),
                            _to_int(fget("poids_electoral_estime")), fget("statut", "en_discussion"), fget("notes"),
                        )
                        return _redirect("/alliances", msg="Alliance modifiée.")

                    # --- Assemblée Générale (ARC) ---
                    if path == "/ag/create":
                        ag_id = repo.create_ag(conn, fget("titre"), fget("date_ag"), fget("lieu", "Keur Massar"), fget("ordre_du_jour"))
                        return _redirect(f"/ag/{ag_id}", msg="Assemblée Générale créée.")

                    if m := re.fullmatch(r"/ag/(\d+)/delete", path):
                        repo.delete_ag(conn, int(m.group(1)))
                        return _redirect("/ag", msg="Assemblée Générale supprimée.")

                    if m := re.fullmatch(r"/ag/(\d+)/participants/add", path):
                        ag_id = int(m.group(1))
                        repo.add_ag_participant(
                            conn, ag_id, fget("prenom"), fget("nom"), fget("poste").strip() or "Militant(e)",
                            fget("commune_quartier"), fget("telephone"),
                        )
                        return _redirect(f"/ag/{ag_id}", msg="Participant ajouté avec son poste.")

                    if m := re.fullmatch(r"/ag/(\d+)/participants/import", path):
                        ag_id = int(m.group(1))
                        up = files.get("fichier")
                        if not up or not up.get("data"):
                            return _redirect(f"/ag/{ag_id}", err="Veuillez sélectionner un fichier CSV ou Excel (.xlsx).")
                        parsed_rows = io_utils.parse_spreadsheet_dicts(up.get("filename", ""), up["data"])
                        added = 0
                        skipped = 0
                        existing_names = {
                            (r["prenom"].strip().lower(), r["nom"].strip().lower())
                            for r in conn.execute(
                                "SELECT prenom, nom FROM ag_participants WHERE ag_id = ?", (ag_id,)
                            ).fetchall()
                        }
                        for row in parsed_rows:
                            prenom = (row.get("prenom") or "").strip()
                            nom = (row.get("nom") or "").strip()
                            if not prenom or not nom:
                                skipped += 1
                                continue
                            key = (prenom.lower(), nom.lower())
                            if key in existing_names:
                                skipped += 1
                                continue
                            existing_names.add(key)
                            poste = (row.get("poste") or "").strip() or "Militant(e)"
                            commune_quartier = (row.get("commune_quartier") or row.get("quartier") or row.get("commune") or "").strip()
                            telephone = (row.get("telephone") or row.get("tel") or "").strip()
                            pid = repo.add_ag_participant(conn, ag_id, prenom, nom, poste, commune_quartier, telephone)
                            present_val = (row.get("present") or "").strip().lower()
                            if present_val in {"oui", "1", "true", "présent", "present", "x"}:
                                repo.toggle_ag_participant_present(conn, pid)
                            added += 1
                        msg_txt = f"{added} participant(s) importé(s)."
                        if skipped:
                            msg_txt += f" ({skipped} ligne(s) ignorée(s) sans prénom/nom.)"
                        return _redirect(f"/ag/{ag_id}", msg=msg_txt)

                    if m := re.fullmatch(r"/ag/(\d+)/participants/(\d+)/toggle", path):
                        ag_id, pid = int(m.group(1)), int(m.group(2))
                        repo.toggle_ag_participant_present(conn, pid)
                        return _redirect(f"/ag/{ag_id}", msg="Présence mise à jour.")

                    if m := re.fullmatch(r"/ag/(\d+)/participants/(\d+)/ensemble", path):
                        ag_id, pid = int(m.group(1)), int(m.group(2))
                        repo.toggle_ag_participant_ensemble(conn, pid)
                        return _redirect(f"/ag/{ag_id}", msg="Statut dans l'ensemble mis à jour.")

                    if m := re.fullmatch(r"/ag/(\d+)/participants/(\d+)/delete", path):
                        ag_id, pid = int(m.group(1)), int(m.group(2))
                        repo.delete_ag_participant(conn, pid)
                        return _redirect(f"/ag/{ag_id}", msg="Participant retiré.")

                    return _html_response("<h1>Route POST introuvable</h1>", 404)
                except Exception as exc:
                    referer = fget("_referer") or "/"
                    return _redirect(referer, err=_friendly_db_error(exc))

        return _html_response("<h1>Méthode non supportée</h1>", 405)


def make_wsgi_app(router: RouterApp):
    """Retourne une application WSGI standard compatible PythonAnywhere."""
    from http import HTTPStatus

    def application(environ: dict[str, Any], start_response: Any) -> list[bytes]:
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path_info = environ.get("PATH_INFO", "/")
        query_string = environ.get("QUERY_STRING", "")
        raw_path = f"{path_info}?{query_string}" if query_string else path_info
        cookie_hdr = environ.get("HTTP_COOKIE", "")

        form: dict[str, list[str]] = {}
        files: dict[str, dict[str, Any]] = {}
        if method == "POST":
            try:
                length = int(environ.get("CONTENT_LENGTH") or "0")
            except ValueError:
                length = 0
            raw_bytes = environ["wsgi.input"].read(length) if length > 0 else b""
            content_type = environ.get("CONTENT_TYPE", "")
            if content_type.lower().startswith("multipart/form-data"):
                form, files = io_utils.parse_multipart_form(content_type, raw_bytes)
            else:
                form = parse_qs(raw_bytes.decode("utf-8", errors="replace"), keep_blank_values=True)
            if "_referer" not in form and environ.get("HTTP_REFERER"):
                form["_referer"] = [environ["HTTP_REFERER"]]

        status_code, headers, body = router.handle(
            method, raw_path, form=form, files=files, cookie_header=cookie_hdr
        )
        try:
            phrase = HTTPStatus(status_code).phrase
        except ValueError:
            phrase = "OK"
        headers_with_len = list(headers) + [("Content-Length", str(len(body)))]
        start_response(f"{status_code} {phrase}", headers_with_len)
        return [body]

    return application


def make_handler(router: RouterApp) -> type[BaseHTTPRequestHandler]:
    class CampaignRequestHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            cookie_hdr = self.headers.get("Cookie", "")
            status, headers, body = router.handle("GET", self.path, cookie_header=cookie_hdr)
            self._send(status, headers, body)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw_bytes = self.rfile.read(length) if length > 0 else b""
            content_type = self.headers.get("Content-Type", "")
            cookie_hdr = self.headers.get("Cookie", "")
            files: dict[str, dict[str, Any]] = {}
            if content_type.lower().startswith("multipart/form-data"):
                form, files = io_utils.parse_multipart_form(content_type, raw_bytes)
            else:
                form = parse_qs(raw_bytes.decode("utf-8", errors="replace"), keep_blank_values=True)
            if "_referer" not in form and "Referer" in self.headers:
                form["_referer"] = [self.headers["Referer"]]
            status, headers, body = router.handle("POST", self.path, form=form, files=files, cookie_header=cookie_hdr)
            self._send(status, headers, body)

        def _send(self, status: int, headers: list[tuple[str, str]], body: bytes) -> None:
            self.send_response(status)
            for k, v in headers:
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body:
                self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    return CampaignRequestHandler


def run_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    router = RouterApp(db_path=db_path)
    server = ThreadingHTTPServer((host, port), make_handler(router))
    print(f"Plateforme You Immo 2027 lancée sur http://{host}:{port}")
    print(f"Base de données SQLite : {Path(db_path).resolve()}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt du serveur.")
    finally:
        server.server_close()
