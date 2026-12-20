"""Gestion de la connexion SQLite et initialisation de la base You Immo 2027."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
DEFAULT_DB_PATH = Path(os.environ.get("YOU_IMMO_DB", PROJECT_ROOT / "campagne_you_immo.db"))


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Ouvre une connexion SQLite optimisée avec clés étrangères et mode WAL."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA temp_store = MEMORY;")
    return conn


@contextmanager
def db_session(db_path: Path | str = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Context manager gérant commit, rollback et fermeture."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str = DEFAULT_DB_PATH, seed: bool = True) -> None:
    """Initialise le schéma SQLite et insère les données de départ si la base est vide."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(schema_sql)
        # Migration douce pour les bases existantes
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(audience_participants)").fetchall()}
        if "prenom_libre" not in cols:
            conn.execute("ALTER TABLE audience_participants ADD COLUMN prenom_libre TEXT")
        if "adresse_libre" not in cols:
            conn.execute("ALTER TABLE audience_participants ADD COLUMN adresse_libre TEXT")
        if "est_passe" not in cols:
            conn.execute("ALTER TABLE audience_participants ADD COLUMN est_passe INTEGER NOT NULL DEFAULT 0")
        c_cols = {r["name"] for r in conn.execute("PRAGMA table_info(communes)").fetchall()}
        if "departement_id" not in c_cols:
            conn.execute("ALTER TABLE communes ADD COLUMN departement_id INTEGER")
        ag_cols = {r["name"] for r in conn.execute("PRAGMA table_info(ag_participants)").fetchall()}
        if "dans_ensemble" not in ag_cols:
            conn.execute("ALTER TABLE ag_participants ADD COLUMN dans_ensemble INTEGER NOT NULL DEFAULT 0")
        if seed:
            count = conn.execute("SELECT COUNT(*) FROM communes").fetchone()[0]
            if count == 0:
                _seed_initial_data(conn)
        # Rattacher toute commune existante à son département
        for c_row in conn.execute("SELECT id, departement FROM communes WHERE departement_id IS NULL").fetchall():
            d_nom = (c_row["departement"] or "Keur Massar").strip()
            d_row = conn.execute("SELECT id FROM departements WHERE LOWER(nom) = LOWER(?)", (d_nom,)).fetchone()
            if d_row:
                d_id = d_row["id"]
            else:
                d_id = conn.execute("INSERT INTO departements (nom, region) VALUES (?, 'Dakar')", (d_nom,)).lastrowid
            conn.execute("UPDATE communes SET departement_id = ? WHERE id = ?", (d_id, c_row["id"]))
        user_count = conn.execute("SELECT COUNT(*) FROM utilisateurs").fetchone()[0]
        if user_count == 0:
            from .repositories import hash_password

            default_user = os.environ.get("YOU_IMMO_USER", "admin")
            default_pass = os.environ.get("YOU_IMMO_PASS", "youimmo2027")
            conn.execute(
                "INSERT INTO utilisateurs (username, nom_complet, role, password_hash, actif) VALUES (?, ?, 'admin', ?, 1)",
                (default_user, "Administrateur You Immo", hash_password(default_pass)),
            )


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    """Données initiales organisées par Sections Mères et Filles."""
    # Section Mère : Département
    km_dept_id = conn.execute(
        "INSERT INTO departements (nom, region) VALUES ('Keur Massar', 'Dakar')"
    ).lastrowid

    # Fille 1.0 : Communes du département
    conn.executemany(
        "INSERT INTO communes (departement_id, nom, departement, est_cible_principale) VALUES (?, ?, ?, ?)",
        [
            (km_dept_id, "Keur Massar Nord", "Keur Massar", 1),
            (km_dept_id, "Keur Massar Sud", "Keur Massar", 0),
            (km_dept_id, "Yeumbeul Nord", "Keur Massar", 0),
            (km_dept_id, "Yeumbeul Sud", "Keur Massar", 0),
            (km_dept_id, "Boune", "Keur Massar", 0),
        ],
    )

    kmn_id = conn.execute(
        "SELECT id FROM communes WHERE nom = 'Keur Massar Nord'"
    ).fetchone()["id"]
    kms_id = conn.execute(
        "SELECT id FROM communes WHERE nom = 'Keur Massar Sud'"
    ).fetchone()["id"]

    # Fille 1 : Sous-communes de Keur Massar Nord
    conn.execute(
        "INSERT INTO sous_communes (commune_id, nom, description) VALUES (?, ?, ?)",
        (kmn_id, "Zone Nyandioran & Alentours", "Secteur nord-est de Keur Massar Nord"),
    )
    conn.execute(
        "INSERT INTO sous_communes (commune_id, nom, description) VALUES (?, ?, ?)",
        (kmn_id, "Zone Almadies 2 / Darou Salam", "Secteur résidentiel en expansion"),
    )
    sc_nyandioran_id = conn.execute(
        "SELECT id FROM sous_communes WHERE commune_id = ? AND nom LIKE 'Zone Nyandioran%'",
        (kmn_id,),
    ).fetchone()["id"]

    # Fille 2 : Quartiers
    conn.execute(
        "INSERT INTO quartiers (commune_id, sous_commune_id, nom, population_estimee) VALUES (?, ?, ?, ?)",
        (kmn_id, sc_nyandioran_id, "Nyandioran", 18500),
    )
    conn.execute(
        "INSERT INTO quartiers (commune_id, sous_commune_id, nom, population_estimee) VALUES (?, ?, ?, ?)",
        (kmn_id, sc_nyandioran_id, "Darou Salam", 14200),
    )
    conn.execute(
        "INSERT INTO quartiers (commune_id, sous_commune_id, nom, population_estimee) VALUES (?, ?, ?, ?)",
        (kmn_id, None, "Aïnoumady", 11800),
    )
    conn.execute(
        "INSERT INTO quartiers (commune_id, sous_commune_id, nom, population_estimee) VALUES (?, ?, ?, ?)",
        (kms_id, None, "Keur Massar Village", 16000),
    )

    nyandioran_id = conn.execute("SELECT id FROM quartiers WHERE nom = 'Nyandioran'").fetchone()["id"]
    darou_id = conn.execute("SELECT id FROM quartiers WHERE nom = 'Darou Salam'").fetchone()["id"]
    ainoumady_id = conn.execute("SELECT id FROM quartiers WHERE nom = 'Aïnoumady'").fetchone()["id"]

    # Fille 3 : Lieux de vote & liaison Quartiers <-> Lieux de vote
    conn.execute(
        "INSERT INTO lieux_de_vote (commune_id, nom, adresse, nombre_bureaux) VALUES (?, ?, ?, ?)",
        (kmn_id, "École Élémentaire Nyandioran", "Quartier Nyandioran, Rue 12", 8),
    )
    conn.execute(
        "INSERT INTO lieux_de_vote (commune_id, nom, adresse, nombre_bureaux) VALUES (?, ?, ?, ?)",
        (kmn_id, "CEM Keur Massar Nord", "Avenue principale", 12),
    )
    ecole_ny_id = conn.execute(
        "SELECT id FROM lieux_de_vote WHERE nom = 'École Élémentaire Nyandioran'"
    ).fetchone()["id"]
    cem_kmn_id = conn.execute(
        "SELECT id FROM lieux_de_vote WHERE nom = 'CEM Keur Massar Nord'"
    ).fetchone()["id"]

    conn.executemany(
        "INSERT INTO quartier_lieu_vote (quartier_id, lieu_vote_id) VALUES (?, ?)",
        [
            (nyandioran_id, ecole_ny_id),
            (darou_id, ecole_ny_id),
            (nyandioran_id, cem_kmn_id),
            (ainoumady_id, cem_kmn_id),
        ],
    )

    # Filles du Quartier Nyandioran : Responsables & Militants
    conn.execute(
        """
        INSERT INTO militants (
            prenom, nom, telephone, numero_cni, quartier_id, lieu_vote_id,
            est_responsable, est_coordinateur, fonction, statut_electoral
        ) VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?, 'votant_disponible')
        """,
        ("Moussa", "Diop", "77 555 10 20", "1789198500123", nyandioran_id, ecole_ny_id, "Coordinateur de quartier"),
    )
    conn.execute(
        """
        INSERT INTO militants (
            prenom, nom, telephone, numero_cni, quartier_id, lieu_vote_id,
            est_responsable, est_coordinateur, fonction, statut_electoral
        ) VALUES (?, ?, ?, ?, ?, ?, 1, 0, ?, 'votant_disponible')
        """,
        ("Aminata", "Ndiaye", "77 412 33 44", "2789199000456", nyandioran_id, ecole_ny_id, "Responsable des femmes"),
    )
    conn.execute(
        """
        INSERT INTO militants (
            prenom, nom, telephone, numero_cni, quartier_id, lieu_vote_id,
            est_responsable, est_coordinateur, statut_electoral
        ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, 'votant_disponible')
        """,
        ("Ibrahima", "Fall", "76 800 11 22", "1789199500789", nyandioran_id, cem_kmn_id),
    )

    # Opérations électorales : Non-votant à suivre
    cur = conn.execute(
        """
        INSERT INTO militants (
            prenom, nom, telephone, numero_cni, quartier_id, lieu_vote_id,
            est_responsable, est_coordinateur, statut_electoral, notes
        ) VALUES (?, ?, ?, ?, ?, NULL, 0, 0, 'non_votant', ?)
        """,
        ("Fatou", "Sarr", "78 301 99 00", "2789200300111", nyandioran_id,
         "CNI sans mention électorale, à accompagner pour inscription"),
    )
    conn.execute(
        "INSERT INTO suivi_non_votants (militant_id, a_cni_valide, observations) VALUES (?, 1, ?)",
        (cur.lastrowid, "Rendez-vous préfecture prévu cette semaine"),
    )

    # Opérations électorales : Transfert depuis Pikine
    cur_tr = conn.execute(
        """
        INSERT INTO militants (
            prenom, nom, telephone, numero_cni, quartier_id, lieu_vote_id,
            est_responsable, est_coordinateur, statut_electoral, notes
        ) VALUES (?, ?, ?, ?, ?, NULL, 0, 0, 'a_transferer', ?)
        """,
        ("Cheikh", "Gueye", "77 920 45 67", "1789199200321", nyandioran_id,
         "Habite Nyandioran mais vote encore à Pikine"),
    )
    conn.execute(
        """
        INSERT INTO transferts_electoraux (
            militant_id, commune_origine, lieu_vote_origine,
            commune_cible_id, lieu_vote_cible_id, statut, observations
        ) VALUES (?, ?, ?, ?, ?, 'a_faire', ?)
        """,
        (cur_tr.lastrowid, "Pikine", "École Pikine Est", kmn_id, ecole_ny_id, "Certificat de résidence prêt"),
    )

    # Bureau & Partenaires : Alliance + Audience Mère -> Participants Fille
    cur_al = conn.execute(
        """
        INSERT INTO alliances (
            nom_organisation, leader_nom, telephone, commune_id, quartier_id,
            poids_electoral_estime, statut, notes
        ) VALUES (?, ?, ?, ?, ?, ?, 'confirmee', ?)
        """,
        ("Mouvement Vision Keur Massar", "Ousmane Sow", "77 611 22 33",
         kmn_id, nyandioran_id, 450, "Soutien officiel pour la mairie 2027"),
    )
    alliance_id = cur_al.lastrowid

    cur_aud = conn.execute(
        "INSERT INTO audiences (objet, compte_rendu, decisions_actions, lieu) VALUES (?, ?, ?, ?)",
        (
            "Coordination secteur Nyandioran & ralliement Vision Keur Massar",
            "Rencontre avec le coordinateur Moussa Diop et le mouvement allié pour planifier la mobilisation.",
            "Lancer le recensement des non-votants et des transferts dès lundi.",
            "Bureau You Immo",
        ),
    )
    aud_id = cur_aud.lastrowid
    moussa_id = conn.execute("SELECT id FROM militants WHERE telephone = '77 555 10 20'").fetchone()["id"]
    conn.execute(
        "INSERT INTO audience_participants (audience_id, type_participant, militant_id, role_ou_remarque) VALUES (?, 'coordinateur', ?, ?)",
        (aud_id, moussa_id, "Présentation de la feuille de route Nyandioran"),
    )
    conn.execute(
        "INSERT INTO audience_participants (audience_id, type_participant, alliance_id, role_ou_remarque) VALUES (?, 'alliance', ?, ?)",
        (aud_id, alliance_id, "Engagement de 450 membres actifs"),
    )

