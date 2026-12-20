"""Requêtes SQL organisées par Sections Mères et Sections Filles."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from typing import Any


# ============================================================================
# SYNTHÈSE GLOBALE (KPIs) — OPTIMISÉE EN REQUÊTES GROUPÉES
# ============================================================================
def get_global_stats(conn: sqlite3.Connection) -> dict[str, int]:
    """Statistiques globales affichées dans le tableau de bord."""
    m_row = conn.execute(
        """
        SELECT
            COUNT(*) AS total_militants,
            COALESCE(SUM(CASE WHEN statut_electoral = 'votant_disponible' THEN 1 ELSE 0 END), 0) AS total_votants,
            COALESCE(SUM(CASE WHEN est_responsable = 1 THEN 1 ELSE 0 END), 0) AS total_responsables
        FROM militants
        """
    ).fetchone()
    other = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM departements) AS total_departements,
            (SELECT COUNT(*) FROM communes) AS total_communes,
            (SELECT COUNT(*) FROM sous_communes) AS total_sous_communes,
            (SELECT COUNT(*) FROM quartiers) AS total_quartiers,
            (SELECT COUNT(*) FROM lieux_de_vote) AS total_lieux_vote,
            (SELECT COUNT(*) FROM suivi_non_votants WHERE transforme_en_votant = 0) AS total_non_votants,
            (SELECT COUNT(*) FROM transferts_electoraux WHERE statut != 'valide') AS total_transferts_en_cours,
            (SELECT COUNT(*) FROM alliances) AS total_alliances,
            (SELECT COUNT(*) FROM audiences) AS total_audiences,
            (SELECT COUNT(*) FROM documents) AS total_documents
        """
    ).fetchone()
    res = dict(other)
    res.update(dict(m_row))
    return res


# ============================================================================
# BLOC 1 — TERRITOIRE (MÈRE : DÉPARTEMENTS -> FILLES : COMMUNES, SOUS-COMITÉS, QUARTIERS, LIEUX DE VOTE)
# ============================================================================
def list_departements(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT
            d.*,
            (SELECT COUNT(*) FROM communes c WHERE c.departement_id = d.id) AS nb_communes,
            (SELECT COUNT(*) FROM quartiers q JOIN communes c ON c.id = q.commune_id WHERE c.departement_id = d.id) AS nb_quartiers,
            (SELECT COUNT(*) FROM militants m JOIN quartiers q ON q.id = m.quartier_id JOIN communes c ON c.id = q.commune_id WHERE c.departement_id = d.id) AS nb_militants
        FROM departements d
        ORDER BY d.nom ASC
        """
    ).fetchall()


def get_departement(conn: sqlite3.Connection, departement_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM departements WHERE id = ?", (departement_id,)).fetchone()


def create_departement(conn: sqlite3.Connection, nom: str, region: str = "Dakar") -> int:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom du département est obligatoire.")
    cur = conn.execute(
        "INSERT INTO departements (nom, region) VALUES (?, ?)",
        (nom, region.strip() or "Dakar"),
    )
    return cur.lastrowid


def update_departement(conn: sqlite3.Connection, departement_id: int, nom: str, region: str = "Dakar") -> None:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom du département est obligatoire.")
    conn.execute(
        "UPDATE departements SET nom = ?, region = ? WHERE id = ?",
        (nom, region.strip() or "Dakar", departement_id),
    )
    conn.execute("UPDATE communes SET departement = ? WHERE departement_id = ?", (nom, departement_id))


def delete_departement(conn: sqlite3.Connection, departement_id: int) -> None:
    conn.execute("DELETE FROM departements WHERE id = ?", (departement_id,))


def list_communes(conn: sqlite3.Connection, departement_id: int | None = None) -> list[sqlite3.Row]:
    where = "WHERE c.departement_id = ?" if departement_id is not None else ""
    params = [departement_id] if departement_id is not None else []
    return conn.execute(
        f"""
        SELECT
            c.*,
            (SELECT COUNT(*) FROM sous_communes sc WHERE sc.commune_id = c.id) AS nb_sous_communes,
            (SELECT COUNT(*) FROM quartiers q WHERE q.commune_id = c.id) AS nb_quartiers,
            (SELECT COUNT(*) FROM lieux_de_vote lv WHERE lv.commune_id = c.id) AS nb_lieux_vote,
            (SELECT COUNT(*) FROM militants m
             JOIN quartiers q ON q.id = m.quartier_id
             WHERE q.commune_id = c.id) AS nb_militants,
            (SELECT COUNT(*) FROM militants m
             JOIN quartiers q ON q.id = m.quartier_id
             WHERE q.commune_id = c.id AND m.est_responsable = 1) AS nb_responsables
        FROM communes c
        {where}
        ORDER BY c.est_cible_principale DESC, c.nom ASC
        """,
        params,
    ).fetchall()


def get_commune(conn: sqlite3.Connection, commune_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM communes WHERE id = ?", (commune_id,)).fetchone()


def create_commune(
    conn: sqlite3.Connection,
    nom: str,
    departement: str = "Keur Massar",
    est_cible_principale: bool = False,
    departement_id: int | None = None,
) -> int:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom de la commune est obligatoire.")
    dept_name = departement.strip() or "Keur Massar"
    if departement_id is not None:
        d = get_departement(conn, departement_id)
        if d:
            dept_name = d["nom"]
    else:
        d = conn.execute("SELECT id, nom FROM departements WHERE LOWER(nom) = LOWER(?)", (dept_name,)).fetchone()
        if d:
            departement_id = d["id"]
            dept_name = d["nom"]
        else:
            departement_id = create_departement(conn, dept_name)

    if est_cible_principale:
        conn.execute("UPDATE communes SET est_cible_principale = 0")
    cur = conn.execute(
        "INSERT INTO communes (departement_id, nom, departement, est_cible_principale) VALUES (?, ?, ?, ?)",
        (departement_id, nom, dept_name, 1 if est_cible_principale else 0),
    )
    return cur.lastrowid


# --- Fille 1.1 : Sous-communes ---
def list_sous_communes(conn: sqlite3.Connection, commune_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT sc.*,
               (SELECT COUNT(*) FROM quartiers q WHERE q.sous_commune_id = sc.id) AS nb_quartiers
        FROM sous_communes sc
        WHERE sc.commune_id = ?
        ORDER BY sc.nom ASC
        """,
        (commune_id,),
    ).fetchall()


def create_sous_commune(
    conn: sqlite3.Connection,
    commune_id: int,
    nom: str,
    description: str = "",
    quartier_ids: list[int] | None = None,
) -> int:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom du sous-comité est obligatoire.")
    cur = conn.execute(
        "INSERT INTO sous_communes (commune_id, nom, description) VALUES (?, ?, ?)",
        (commune_id, nom, description.strip() or None),
    )
    sc_id = cur.lastrowid
    if quartier_ids:
        for q_id in quartier_ids:
            conn.execute(
                "UPDATE quartiers SET sous_commune_id = ? WHERE id = ? AND commune_id = ?",
                (sc_id, q_id, commune_id),
            )
    return sc_id


# --- Fille 1.2 : Quartiers (Mère pour Responsables & Militants) ---
def list_quartiers(
    conn: sqlite3.Connection,
    commune_id: int,
    sous_commune_id: int | None = None,
) -> list[sqlite3.Row]:
    params: list[Any] = [commune_id]
    filter_sql = ""
    if sous_commune_id is not None:
        filter_sql = " AND q.sous_commune_id = ?"
        params.append(sous_commune_id)

    return conn.execute(
        f"""
        SELECT
            q.*,
            sc.nom AS sous_commune_nom,
            (SELECT COUNT(*) FROM militants m WHERE m.quartier_id = q.id) AS nb_militants,
            (SELECT COUNT(*) FROM militants m WHERE m.quartier_id = q.id AND m.statut_electoral = 'votant_disponible') AS nb_votants,
            (SELECT COUNT(*) FROM militants m WHERE m.quartier_id = q.id AND m.est_responsable = 1) AS nb_responsables,
            (SELECT COUNT(*) FROM quartier_lieu_vote qlv WHERE qlv.quartier_id = q.id) AS nb_lieux_vote
        FROM quartiers q
        LEFT JOIN sous_communes sc ON sc.id = q.sous_commune_id
        WHERE q.commune_id = ? {filter_sql}
        ORDER BY q.nom ASC
        """,
        params,
    ).fetchall()


def list_all_quartiers_with_commune(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT q.id, q.nom, c.id AS commune_id, c.nom AS commune_nom, sc.nom AS sous_commune_nom
        FROM quartiers q
        JOIN communes c ON c.id = q.commune_id
        LEFT JOIN sous_communes sc ON sc.id = q.sous_commune_id
        ORDER BY c.est_cible_principale DESC, c.nom ASC, q.nom ASC
        """
    ).fetchall()


def get_quartier(conn: sqlite3.Connection, quartier_id: int) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT q.*, c.nom AS commune_nom, sc.nom AS sous_commune_nom
        FROM quartiers q
        JOIN communes c ON c.id = q.commune_id
        LEFT JOIN sous_communes sc ON sc.id = q.sous_commune_id
        WHERE q.id = ?
        """,
        (quartier_id,),
    ).fetchone()


def create_quartier(
    conn: sqlite3.Connection,
    commune_id: int,
    nom: str,
    sous_commune_id: int | None = None,
    population_estimee: int | None = None,
    lieu_vote_ids: list[int] | None = None,
) -> int:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom du quartier est obligatoire.")
    if sous_commune_id is not None:
        sc = conn.execute(
            "SELECT id FROM sous_communes WHERE id = ? AND commune_id = ?",
            (sous_commune_id, commune_id),
        ).fetchone()
        if not sc:
            raise ValueError("La sous-commune sélectionnée n'appartient pas à cette commune.")

    cur = conn.execute(
        "INSERT INTO quartiers (commune_id, sous_commune_id, nom, population_estimee) VALUES (?, ?, ?, ?)",
        (commune_id, sous_commune_id, nom, population_estimee),
    )
    quartier_id = cur.lastrowid
    if lieu_vote_ids:
        for lv_id in lieu_vote_ids:
            link_quartier_lieu_vote(conn, quartier_id, lv_id)
    return quartier_id


# --- Fille 1.3 : Lieux de vote & Liaison Quartiers ---
def list_lieux_de_vote(conn: sqlite3.Connection, commune_id: int | None = None) -> list[sqlite3.Row]:
    if commune_id is not None:
        return conn.execute(
            """
            SELECT lv.*, c.nom AS commune_nom,
                   (SELECT COUNT(*) FROM quartier_lieu_vote qlv WHERE qlv.lieu_vote_id = lv.id) AS nb_quartiers,
                   (SELECT COUNT(*) FROM militants m WHERE m.lieu_vote_id = lv.id) AS nb_militants
            FROM lieux_de_vote lv
            JOIN communes c ON c.id = lv.commune_id
            WHERE lv.commune_id = ?
            ORDER BY lv.nom ASC
            """,
            (commune_id,),
        ).fetchall()
    return conn.execute(
        """
        SELECT lv.*, c.nom AS commune_nom,
               (SELECT COUNT(*) FROM quartier_lieu_vote qlv WHERE qlv.lieu_vote_id = lv.id) AS nb_quartiers,
               (SELECT COUNT(*) FROM militants m WHERE m.lieu_vote_id = lv.id) AS nb_militants
        FROM lieux_de_vote lv
        JOIN communes c ON c.id = lv.commune_id
        ORDER BY c.est_cible_principale DESC, c.nom ASC, lv.nom ASC
        """
    ).fetchall()


def get_lieu_de_vote(conn: sqlite3.Connection, lieu_vote_id: int) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT lv.*, c.nom AS commune_nom
        FROM lieux_de_vote lv
        JOIN communes c ON c.id = lv.commune_id
        WHERE lv.id = ?
        """,
        (lieu_vote_id,),
    ).fetchone()


def get_quartiers_for_lieu_vote(conn: sqlite3.Connection, lieu_vote_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT q.*, sc.nom AS sous_commune_nom,
               (SELECT COUNT(*) FROM militants m WHERE m.quartier_id = q.id AND m.statut_electoral = 'votant_disponible') AS nb_votants
        FROM quartiers q
        JOIN quartier_lieu_vote qlv ON qlv.quartier_id = q.id
        LEFT JOIN sous_communes sc ON sc.id = q.sous_commune_id
        WHERE qlv.lieu_vote_id = ?
        ORDER BY q.nom ASC
        """,
        (lieu_vote_id,),
    ).fetchall()


def get_lieux_vote_for_quartier(conn: sqlite3.Connection, quartier_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT lv.*
        FROM lieux_de_vote lv
        JOIN quartier_lieu_vote qlv ON qlv.lieu_vote_id = lv.id
        WHERE qlv.quartier_id = ?
        ORDER BY lv.nom ASC
        """,
        (quartier_id,),
    ).fetchall()


def create_lieu_de_vote(
    conn: sqlite3.Connection,
    commune_id: int,
    nom: str,
    adresse: str = "",
    nombre_bureaux: int = 1,
    quartier_ids: list[int] | None = None,
) -> int:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom du lieu de vote est obligatoire.")
    cur = conn.execute(
        "INSERT INTO lieux_de_vote (commune_id, nom, adresse, nombre_bureaux) VALUES (?, ?, ?, ?)",
        (commune_id, nom, adresse.strip() or None, max(1, int(nombre_bureaux))),
    )
    lv_id = cur.lastrowid
    if quartier_ids:
        for q_id in quartier_ids:
            link_quartier_lieu_vote(conn, q_id, lv_id)
    return lv_id


def link_quartier_lieu_vote(conn: sqlite3.Connection, quartier_id: int, lieu_vote_id: int) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO quartier_lieu_vote (quartier_id, lieu_vote_id) VALUES (?, ?)",
        (quartier_id, lieu_vote_id),
    )


def unlink_quartier_lieu_vote(conn: sqlite3.Connection, quartier_id: int, lieu_vote_id: int) -> None:
    conn.execute(
        "DELETE FROM quartier_lieu_vote WHERE quartier_id = ? AND lieu_vote_id = ?",
        (quartier_id, lieu_vote_id),
    )


# ============================================================================
# BLOC 2 — MILITANTS, RESPONSABLES & OPÉRATIONS ÉLECTORALES
# ============================================================================
def list_militants_by_quartier(
    conn: sqlite3.Connection,
    quartier_id: int,
    only_responsables: bool | None = None,
) -> list[sqlite3.Row]:
    extra = ""
    if only_responsables is True:
        extra = " AND m.est_responsable = 1"
    elif only_responsables is False:
        extra = " AND m.est_responsable = 0"

    return conn.execute(
        f"""
        SELECT m.*, lv.nom AS lieu_vote_nom
        FROM militants m
        LEFT JOIN lieux_de_vote lv ON lv.id = m.lieu_vote_id
        WHERE m.quartier_id = ? {extra}
        ORDER BY m.est_responsable DESC, m.est_coordinateur DESC, m.nom ASC, m.prenom ASC
        """,
        (quartier_id,),
    ).fetchall()


def list_militants_by_lieu_vote(conn: sqlite3.Connection, lieu_vote_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT m.*, q.nom AS quartier_nom
        FROM militants m
        JOIN quartiers q ON q.id = m.quartier_id
        WHERE m.lieu_vote_id = ?
        ORDER BY m.est_responsable DESC, m.nom ASC, m.prenom ASC
        """,
        (lieu_vote_id,),
    ).fetchall()


def list_all_militants(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT m.*, q.nom AS quartier_nom, c.nom AS commune_nom, lv.nom AS lieu_vote_nom
        FROM militants m
        JOIN quartiers q ON q.id = m.quartier_id
        JOIN communes c ON c.id = q.commune_id
        LEFT JOIN lieux_de_vote lv ON lv.id = m.lieu_vote_id
        ORDER BY m.est_coordinateur DESC, m.est_responsable DESC, m.nom ASC, m.prenom ASC
        """
    ).fetchall()


def create_militant(
    conn: sqlite3.Connection,
    prenom: str,
    nom: str,
    quartier_id: int,
    telephone: str = "",
    numero_cni: str = "",
    numero_electeur: str = "",
    lieu_vote_id: int | None = None,
    est_responsable: bool = False,
    est_coordinateur: bool = False,
    fonction: str = "",
    statut_electoral: str = "votant_disponible",
    notes: str = "",
    commune_origine: str = "",
    lieu_vote_origine: str = "",
) -> int:
    prenom = prenom.strip()
    nom = nom.strip()
    if not prenom or not nom:
        raise ValueError("Le prénom et le nom sont obligatoires.")

    cur = conn.execute(
        """
        INSERT INTO militants (
            prenom, nom, telephone, numero_cni, numero_electeur,
            quartier_id, lieu_vote_id, est_responsable, est_coordinateur,
            fonction, statut_electoral, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            prenom,
            nom,
            telephone.strip() or None,
            numero_cni.strip() or None,
            numero_electeur.strip() or None,
            quartier_id,
            lieu_vote_id,
            1 if est_responsable else 0,
            1 if est_coordinateur else 0,
            fonction.strip() or None,
            statut_electoral,
            notes.strip() or None,
        ),
    )
    militant_id = cur.lastrowid

    # Synchronisation automatique avec les sections filles opérationnelles
    if statut_electoral in ("non_votant", "en_cours_inscription"):
        conn.execute(
            "INSERT INTO suivi_non_votants (militant_id, a_cni_valide, observations) VALUES (?, 1, ?)",
            (militant_id, notes.strip() or "Ajouté comme non-votant"),
        )
    elif statut_electoral in ("a_transferer", "transfert_en_cours"):
        quartier = get_quartier(conn, quartier_id)
        commune_cible_id = quartier["commune_id"] if quartier else 1
        conn.execute(
            """
            INSERT INTO transferts_electoraux (
                militant_id, commune_origine, lieu_vote_origine,
                commune_cible_id, lieu_vote_cible_id, statut, observations
            ) VALUES (?, ?, ?, ?, ?, 'a_faire', ?)
            """,
            (
                militant_id,
                commune_origine.strip() or "Autre commune",
                lieu_vote_origine.strip() or None,
                commune_cible_id,
                lieu_vote_id,
                notes.strip() or None,
            ),
        )

    return militant_id


def promote_militant_responsable(
    conn: sqlite3.Connection,
    militant_id: int,
    fonction: str = "",
    est_coordinateur: bool = False,
) -> None:
    conn.execute(
        """
        UPDATE militants
        SET est_responsable = 1,
            est_coordinateur = CASE WHEN ? = 1 THEN 1 ELSE est_coordinateur END,
            fonction = COALESCE(NULLIF(?, ''), fonction, 'Responsable de quartier'),
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (1 if est_coordinateur else 0, fonction.strip(), militant_id),
    )


# --- Fille 2.1 : Cartes Non-Votants ---
def list_non_votants(conn: sqlite3.Connection, inclure_transformes: bool = False) -> list[sqlite3.Row]:
    where_clause = "" if inclure_transformes else "WHERE snv.transforme_en_votant = 0"
    return conn.execute(
        f"""
        SELECT snv.*, m.prenom, m.nom, m.telephone, m.numero_cni, m.statut_electoral,
               m.quartier_id, q.nom AS quartier_nom, c.id AS commune_id, c.nom AS commune_nom,
               lv.nom AS lieu_vote_nom
        FROM suivi_non_votants snv
        JOIN militants m ON m.id = snv.militant_id
        JOIN quartiers q ON q.id = m.quartier_id
        JOIN communes c ON c.id = q.commune_id
        LEFT JOIN lieux_de_vote lv ON lv.id = m.lieu_vote_id
        {where_clause}
        ORDER BY snv.transforme_en_votant ASC, snv.date_signalement DESC, m.nom ASC
        """
    ).fetchall()


def create_non_votant(
    conn: sqlite3.Connection,
    prenom: str,
    nom: str,
    quartier_id: int,
    telephone: str = "",
    numero_cni: str = "",
    a_cni_valide: bool = True,
    observations: str = "",
) -> int:
    militant_id = create_militant(
        conn,
        prenom=prenom,
        nom=nom,
        quartier_id=quartier_id,
        telephone=telephone,
        numero_cni=numero_cni,
        statut_electoral="non_votant",
        notes=observations,
    )
    conn.execute(
        "UPDATE suivi_non_votants SET a_cni_valide = ?, observations = ? WHERE militant_id = ?",
        (1 if a_cni_valide else 0, observations.strip() or None, militant_id),
    )
    return militant_id


def transformer_non_votant_en_votant(
    conn: sqlite3.Connection,
    suivi_id: int,
    lieu_vote_id: int | None = None,
    numero_electeur: str = "",
) -> None:
    row = conn.execute("SELECT militant_id FROM suivi_non_votants WHERE id = ?", (suivi_id,)).fetchone()
    if not row:
        raise ValueError("Dossier non-votant introuvable.")
    militant_id = row["militant_id"]
    if lieu_vote_id is not None or numero_electeur.strip():
        conn.execute(
            """
            UPDATE militants
            SET lieu_vote_id = COALESCE(?, lieu_vote_id),
                numero_electeur = COALESCE(NULLIF(?, ''), numero_electeur),
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (lieu_vote_id, numero_electeur.strip(), militant_id),
        )
    conn.execute(
        """
        UPDATE suivi_non_votants
        SET transforme_en_votant = 1,
            date_validation_votant = COALESCE(date_validation_votant, DATE('now'))
        WHERE id = ?
        """,
        (suivi_id,),
    )


def mark_non_votant_en_cours(conn: sqlite3.Connection, suivi_id: int) -> None:
    row = conn.execute("SELECT militant_id FROM suivi_non_votants WHERE id = ?", (suivi_id,)).fetchone()
    if not row:
        raise ValueError("Dossier non-votant introuvable.")
    conn.execute(
        "UPDATE suivi_non_votants SET date_depot_dossier = COALESCE(date_depot_dossier, DATE('now')) WHERE id = ?",
        (suivi_id,),
    )
    conn.execute(
        "UPDATE militants SET statut_electoral = 'en_cours_inscription', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (row["militant_id"],),
    )


# --- Fille 2.2 : Transferts Électoraux ---
def list_transferts(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT t.*, m.prenom, m.nom, m.telephone, m.numero_cni, m.statut_electoral,
               q.nom AS quartier_nom, cc.nom AS commune_cible_nom,
               lvc.nom AS lieu_vote_cible_nom
        FROM transferts_electoraux t
        JOIN militants m ON m.id = t.militant_id
        JOIN quartiers q ON q.id = m.quartier_id
        JOIN communes cc ON cc.id = t.commune_cible_id
        LEFT JOIN lieux_de_vote lvc ON lvc.id = t.lieu_vote_cible_id
        ORDER BY
            CASE t.statut
                WHEN 'a_faire' THEN 1
                WHEN 'dossier_depose' THEN 2
                WHEN 'valide' THEN 3
                ELSE 4
            END,
            t.date_demande DESC
        """
    ).fetchall()


def create_transfert(
    conn: sqlite3.Connection,
    prenom: str,
    nom: str,
    quartier_id: int,
    commune_origine: str,
    lieu_vote_origine: str = "",
    lieu_vote_cible_id: int | None = None,
    telephone: str = "",
    numero_cni: str = "",
    observations: str = "",
) -> int:
    commune_origine = commune_origine.strip()
    if not commune_origine:
        raise ValueError("La commune d'origine est obligatoire (ex: Pikine, Thiès).")
    return create_militant(
        conn,
        prenom=prenom,
        nom=nom,
        quartier_id=quartier_id,
        telephone=telephone,
        numero_cni=numero_cni,
        lieu_vote_id=lieu_vote_cible_id,
        statut_electoral="a_transferer",
        notes=observations,
        commune_origine=commune_origine,
        lieu_vote_origine=lieu_vote_origine,
    )


def update_transfert_statut(
    conn: sqlite3.Connection,
    transfert_id: int,
    statut: str,
    lieu_vote_cible_id: int | None = None,
) -> None:
    if statut not in ("a_faire", "dossier_depose", "valide", "rejete"):
        raise ValueError("Statut de transfert invalide.")
    row = conn.execute("SELECT militant_id FROM transferts_electoraux WHERE id = ?", (transfert_id,)).fetchone()
    if not row:
        raise ValueError("Dossier de transfert introuvable.")
    if lieu_vote_cible_id is not None:
        conn.execute(
            "UPDATE transferts_electoraux SET lieu_vote_cible_id = ? WHERE id = ?",
            (lieu_vote_cible_id, transfert_id),
        )
    conn.execute("UPDATE transferts_electoraux SET statut = ? WHERE id = ?", (statut, transfert_id))
    if statut == "dossier_depose":
        conn.execute(
            "UPDATE militants SET statut_electoral = 'transfert_en_cours', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (row["militant_id"],),
        )


# ============================================================================
# BLOC 3 — BUREAU & PARTENAIRES (ALLIANCES & AUDIENCES MÈRE -> PARTICIPANTS FILLE)
# ============================================================================
def list_alliances(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT a.*, c.nom AS commune_nom, q.nom AS quartier_nom
        FROM alliances a
        LEFT JOIN communes c ON c.id = a.commune_id
        LEFT JOIN quartiers q ON q.id = a.quartier_id
        ORDER BY
            CASE a.statut WHEN 'confirmee' THEN 1 WHEN 'en_discussion' THEN 2 ELSE 3 END,
            a.nom_organisation ASC
        """
    ).fetchall()


def create_alliance(
    conn: sqlite3.Connection,
    nom_organisation: str,
    leader_nom: str,
    telephone: str = "",
    commune_id: int | None = None,
    quartier_id: int | None = None,
    poids_electoral_estime: int | None = None,
    statut: str = "en_discussion",
    notes: str = "",
) -> int:
    nom_organisation = nom_organisation.strip()
    leader_nom = leader_nom.strip()
    if not nom_organisation or not leader_nom:
        raise ValueError("Le nom de l'organisation et celui du leader sont obligatoires.")
    cur = conn.execute(
        """
        INSERT INTO alliances (
            nom_organisation, leader_nom, telephone, commune_id, quartier_id,
            poids_electoral_estime, statut, date_accord, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, CASE WHEN ? = 'confirmee' THEN DATE('now') ELSE NULL END, ?)
        """,
        (
            nom_organisation,
            leader_nom,
            telephone.strip() or None,
            commune_id,
            quartier_id,
            poids_electoral_estime,
            statut,
            statut,
            notes.strip() or None,
        ),
    )
    return cur.lastrowid


def update_alliance_statut(conn: sqlite3.Connection, alliance_id: int, statut: str) -> None:
    if statut not in ("en_discussion", "confirmee", "inactive"):
        raise ValueError("Statut d'alliance invalide.")
    conn.execute(
        """
        UPDATE alliances
        SET statut = ?,
            date_accord = CASE WHEN ? = 'confirmee' AND date_accord IS NULL THEN DATE('now') ELSE date_accord END
        WHERE id = ?
        """,
        (statut, statut, alliance_id),
    )


def list_audiences(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT a.*,
               (SELECT COUNT(*) FROM audience_participants ap WHERE ap.audience_id = a.id) AS nb_participants
        FROM audiences a
        ORDER BY a.date_audience DESC, a.id DESC
        """
    ).fetchall()


def get_audience(conn: sqlite3.Connection, audience_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM audiences WHERE id = ?", (audience_id,)).fetchone()


def list_audience_participants(conn: sqlite3.Connection, audience_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT ap.*,
               m.prenom AS militant_prenom, m.nom AS militant_nom, m.telephone AS militant_tel,
               m.fonction AS militant_fonction, q.nom AS militant_quartier,
               al.nom_organisation AS alliance_org, al.leader_nom AS alliance_leader, al.telephone AS alliance_tel
        FROM audience_participants ap
        LEFT JOIN militants m ON m.id = ap.militant_id
        LEFT JOIN quartiers q ON q.id = m.quartier_id
        LEFT JOIN alliances al ON al.id = ap.alliance_id
        WHERE ap.audience_id = ?
        ORDER BY ap.id ASC
        """,
        (audience_id,),
    ).fetchall()


def create_audience(
    conn: sqlite3.Connection,
    objet: str,
    date_audience: str = "",
    lieu: str = "Bureau You Immo",
    compte_rendu: str = "",
    decisions_actions: str = "",
) -> int:
    objet = objet.strip()
    if not objet:
        raise ValueError("L'objet de l'audience est obligatoire.")
    date_val = date_audience.strip().replace("T", " ") or None
    if date_val:
        cur = conn.execute(
            "INSERT INTO audiences (date_audience, objet, lieu, compte_rendu, decisions_actions) VALUES (?, ?, ?, ?, ?)",
            (date_val, objet, lieu.strip() or "Bureau You Immo", compte_rendu.strip() or None, decisions_actions.strip() or None),
        )
    else:
        cur = conn.execute(
            "INSERT INTO audiences (objet, lieu, compte_rendu, decisions_actions) VALUES (?, ?, ?, ?)",
            (objet, lieu.strip() or "Bureau You Immo", compte_rendu.strip() or None, decisions_actions.strip() or None),
        )
    return cur.lastrowid


def add_audience_participant(
    conn: sqlite3.Connection,
    audience_id: int,
    type_participant: str,
    militant_id: int | None = None,
    alliance_id: int | None = None,
    prenom_libre: str = "",
    nom_libre: str = "",
    adresse_libre: str = "",
    telephone_libre: str = "",
    role_ou_remarque: str = "",
) -> int:
    if type_participant not in ("coordinateur", "responsable", "militant", "alliance", "autre"):
        raise ValueError("Type de participant invalide.")
    if not militant_id and not alliance_id and not nom_libre.strip() and not prenom_libre.strip():
        raise ValueError("Sélectionnez un membre/alliance ou saisissez un prénom et nom.")
    cur = conn.execute(
        """
        INSERT INTO audience_participants (
            audience_id, type_participant, militant_id, alliance_id,
            prenom_libre, nom_libre, adresse_libre, telephone_libre, role_ou_remarque, est_passe
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
        """,
        (
            audience_id,
            type_participant,
            militant_id,
            alliance_id,
            prenom_libre.strip() or None,
            nom_libre.strip() or None,
            adresse_libre.strip() or None,
            telephone_libre.strip() or None,
            role_ou_remarque.strip() or None,
        ),
    )
    return cur.lastrowid


def toggle_audience_participant_passe(conn: sqlite3.Connection, participant_id: int) -> None:
    conn.execute(
        "UPDATE audience_participants SET est_passe = 1 - est_passe WHERE id = ?",
        (participant_id,),
    )


# ============================================================================
# RECHERCHE GLOBALE
# ============================================================================
def search_global(conn: sqlite3.Connection, query: str) -> dict[str, list[sqlite3.Row]]:
    q = f"%{query.strip()}%"
    militants = conn.execute(
        """
        SELECT m.*, qr.nom AS quartier_nom, c.nom AS commune_nom
        FROM militants m
        JOIN quartiers qr ON qr.id = m.quartier_id
        JOIN communes c ON c.id = qr.commune_id
        WHERE m.prenom LIKE ? OR m.nom LIKE ? OR m.telephone LIKE ? OR m.numero_cni LIKE ?
        ORDER BY m.nom ASC, m.prenom ASC
        LIMIT 50
        """,
        (q, q, q, q),
    ).fetchall()
    quartiers = conn.execute(
        """
        SELECT qr.*, c.nom AS commune_nom, sc.nom AS sous_commune_nom
        FROM quartiers qr
        JOIN communes c ON c.id = qr.commune_id
        LEFT JOIN sous_communes sc ON sc.id = qr.sous_commune_id
        WHERE qr.nom LIKE ?
        ORDER BY qr.nom ASC
        LIMIT 30
        """,
        (q,),
    ).fetchall()
    lieux = conn.execute(
        """
        SELECT lv.*, c.nom AS commune_nom
        FROM lieux_de_vote lv
        JOIN communes c ON c.id = lv.commune_id
        WHERE lv.nom LIKE ? OR lv.adresse LIKE ?
        ORDER BY lv.nom ASC
        LIMIT 30
        """,
        (q, q),
    ).fetchall()
    alliances = conn.execute(
        """
        SELECT a.*, c.nom AS commune_nom
        FROM alliances a
        LEFT JOIN communes c ON c.id = a.commune_id
        WHERE a.nom_organisation LIKE ? OR a.leader_nom LIKE ?
        ORDER BY a.nom_organisation ASC
        LIMIT 30
        """,
        (q, q),
    ).fetchall()
    return {
        "militants": militants,
        "quartiers": quartiers,
        "lieux": lieux,
        "alliances": alliances,
    }


# ============================================================================
# BLOC 4 — DOCUMENTS JOINTS & IMPORT / EXPORT DE LISTES
# ============================================================================
def list_documents(conn: sqlite3.Connection, categorie: str | None = None) -> list[sqlite3.Row]:
    where = ""
    params: list[Any] = []
    if categorie and categorie != "tous":
        where = "WHERE d.categorie = ?"
        params.append(categorie)
    return conn.execute(
        f"""
        SELECT d.*, c.nom AS commune_nom, q.nom AS quartier_nom
        FROM documents d
        LEFT JOIN communes c ON c.id = d.commune_id
        LEFT JOIN quartiers q ON q.id = d.quartier_id
        {where}
        ORDER BY d.created_at DESC, d.id DESC
        """,
        params,
    ).fetchall()


def get_document(conn: sqlite3.Connection, doc_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()


def create_document(
    conn: sqlite3.Connection,
    titre: str,
    nom_fichier_original: str,
    chemin_stockage: str,
    mime_type: str = "application/octet-stream",
    taille_octets: int = 0,
    categorie: str = "general",
    commune_id: int | None = None,
    quartier_id: int | None = None,
    notes: str = "",
) -> int:
    titre = titre.strip() or nom_fichier_original
    if categorie not in ("general", "liste", "audience", "alliance", "transfert", "non_votant"):
        categorie = "general"
    cur = conn.execute(
        """
        INSERT INTO documents (
            titre, categorie, commune_id, quartier_id,
            nom_fichier_original, chemin_stockage, mime_type, taille_octets, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            titre,
            categorie,
            commune_id,
            quartier_id,
            nom_fichier_original,
            chemin_stockage,
            mime_type,
            taille_octets,
            notes.strip() or None,
        ),
    )
    return cur.lastrowid


def delete_document(conn: sqlite3.Connection, doc_id: int) -> sqlite3.Row | None:
    doc = get_document(conn, doc_id)
    if doc:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    return doc


def delete_militant(conn: sqlite3.Connection, militant_id: int) -> None:
    conn.execute("DELETE FROM militants WHERE id = ?", (militant_id,))


def update_commune(
    conn: sqlite3.Connection,
    commune_id: int,
    nom: str,
    departement: str = "Keur Massar",
    est_cible_principale: bool = False,
) -> None:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom de la commune est obligatoire.")
    if est_cible_principale:
        conn.execute("UPDATE communes SET est_cible_principale = 0")
    conn.execute(
        "UPDATE communes SET nom = ?, departement = ?, est_cible_principale = ? WHERE id = ?",
        (nom, departement.strip() or "Keur Massar", 1 if est_cible_principale else 0, commune_id),
    )


def delete_commune(conn: sqlite3.Connection, commune_id: int) -> None:
    conn.execute("DELETE FROM communes WHERE id = ?", (commune_id,))


def get_sous_commune(conn: sqlite3.Connection, sc_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM sous_communes WHERE id = ?", (sc_id,)).fetchone()


def update_sous_commune(conn: sqlite3.Connection, sc_id: int, nom: str, description: str = "") -> None:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom de la sous-commune est obligatoire.")
    conn.execute(
        "UPDATE sous_communes SET nom = ?, description = ? WHERE id = ?",
        (nom, description.strip() or None, sc_id),
    )


def delete_sous_commune(conn: sqlite3.Connection, sc_id: int) -> None:
    conn.execute("DELETE FROM sous_communes WHERE id = ?", (sc_id,))


def update_quartier(
    conn: sqlite3.Connection,
    quartier_id: int,
    nom: str,
    sous_commune_id: int | None = None,
    population_estimee: int | None = None,
) -> None:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom du quartier est obligatoire.")
    conn.execute(
        "UPDATE quartiers SET nom = ?, sous_commune_id = ?, population_estimee = ? WHERE id = ?",
        (nom, sous_commune_id, population_estimee, quartier_id),
    )


def delete_quartier(conn: sqlite3.Connection, quartier_id: int) -> None:
    conn.execute("DELETE FROM militants WHERE quartier_id = ?", (quartier_id,))
    conn.execute("DELETE FROM quartiers WHERE id = ?", (quartier_id,))


def update_lieu_de_vote(
    conn: sqlite3.Connection,
    lieu_vote_id: int,
    nom: str,
    adresse: str = "",
    nombre_bureaux: int = 1,
) -> None:
    nom = nom.strip()
    if not nom:
        raise ValueError("Le nom du lieu de vote est obligatoire.")
    conn.execute(
        "UPDATE lieux_de_vote SET nom = ?, adresse = ?, nombre_bureaux = ? WHERE id = ?",
        (nom, adresse.strip() or None, max(1, int(nombre_bureaux)), lieu_vote_id),
    )


def delete_lieu_de_vote(conn: sqlite3.Connection, lieu_vote_id: int) -> None:
    conn.execute("DELETE FROM lieux_de_vote WHERE id = ?", (lieu_vote_id,))


def get_militant(conn: sqlite3.Connection, militant_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM militants WHERE id = ?", (militant_id,)).fetchone()


def update_militant(
    conn: sqlite3.Connection,
    militant_id: int,
    prenom: str,
    nom: str,
    telephone: str = "",
    numero_cni: str = "",
    lieu_vote_id: int | None = None,
    est_responsable: bool = False,
    est_coordinateur: bool = False,
    fonction: str = "",
    statut_electoral: str = "votant_disponible",
) -> None:
    prenom = prenom.strip()
    nom = nom.strip()
    if not prenom or not nom:
        raise ValueError("Le prénom et le nom sont obligatoires.")
    conn.execute(
        """
        UPDATE militants
        SET prenom = ?, nom = ?, telephone = ?, numero_cni = ?,
            lieu_vote_id = ?, est_responsable = ?, est_coordinateur = ?,
            fonction = ?, statut_electoral = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            prenom,
            nom,
            telephone.strip() or None,
            numero_cni.strip() or None,
            lieu_vote_id,
            1 if est_responsable else 0,
            1 if est_coordinateur else 0,
            fonction.strip() or None,
            statut_electoral,
            militant_id,
        ),
    )


def get_alliance(conn: sqlite3.Connection, alliance_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM alliances WHERE id = ?", (alliance_id,)).fetchone()


def update_alliance(
    conn: sqlite3.Connection,
    alliance_id: int,
    nom_organisation: str,
    leader_nom: str,
    telephone: str = "",
    poids_electoral_estime: int | None = None,
    statut: str = "en_discussion",
    notes: str = "",
) -> None:
    nom_organisation = nom_organisation.strip()
    leader_nom = leader_nom.strip()
    if not nom_organisation or not leader_nom:
        raise ValueError("Le nom de l'organisation et celui du leader sont obligatoires.")
    conn.execute(
        """
        UPDATE alliances
        SET nom_organisation = ?, leader_nom = ?, telephone = ?,
            poids_electoral_estime = ?, statut = ?, notes = ?
        WHERE id = ?
        """,
        (
            nom_organisation,
            leader_nom,
            telephone.strip() or None,
            poids_electoral_estime,
            statut,
            notes.strip() or None,
            alliance_id,
        ),
    )


def update_audience(
    conn: sqlite3.Connection,
    audience_id: int,
    objet: str,
    date_audience: str = "",
    lieu: str = "Bureau You Immo",
    compte_rendu: str = "",
    decisions_actions: str = "",
) -> None:
    objet = objet.strip()
    if not objet:
        raise ValueError("L'objet de l'audience est obligatoire.")
    date_val = date_audience.strip().replace("T", " ") or None
    if date_val:
        conn.execute(
            "UPDATE audiences SET date_audience = ?, objet = ?, lieu = ?, compte_rendu = ?, decisions_actions = ? WHERE id = ?",
            (date_val, objet, lieu.strip() or "Bureau You Immo", compte_rendu.strip() or None, decisions_actions.strip() or None, audience_id),
        )
    else:
        conn.execute(
            "UPDATE audiences SET objet = ?, lieu = ?, compte_rendu = ?, decisions_actions = ? WHERE id = ?",
            (objet, lieu.strip() or "Bureau You Immo", compte_rendu.strip() or None, decisions_actions.strip() or None, audience_id),
        )


def get_audience_participant(conn: sqlite3.Connection, participant_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM audience_participants WHERE id = ?", (participant_id,)).fetchone()


def update_audience_participant(
    conn: sqlite3.Connection,
    participant_id: int,
    prenom_libre: str,
    nom_libre: str,
    adresse_libre: str = "",
    telephone_libre: str = "",
) -> None:
    if not prenom_libre.strip() or not nom_libre.strip():
        raise ValueError("Le prénom et le nom sont obligatoires.")
    conn.execute(
        """
        UPDATE audience_participants
        SET prenom_libre = ?, nom_libre = ?, adresse_libre = ?, telephone_libre = ?
        WHERE id = ?
        """,
        (prenom_libre.strip(), nom_libre.strip(), adresse_libre.strip() or None, telephone_libre.strip() or None, participant_id),
    )


def delete_audience_participant(conn: sqlite3.Connection, participant_id: int) -> None:
    conn.execute("DELETE FROM audience_participants WHERE id = ?", (participant_id,))


def delete_alliance(conn: sqlite3.Connection, alliance_id: int) -> None:
    conn.execute("DELETE FROM alliances WHERE id = ?", (alliance_id,))


def delete_audience(conn: sqlite3.Connection, audience_id: int) -> None:
    conn.execute("DELETE FROM audiences WHERE id = ?", (audience_id,))


def export_militants_rows(
    conn: sqlite3.Connection,
    commune_id: int | None = None,
    quartier_id: int | None = None,
) -> list[sqlite3.Row]:
    clauses = []
    params: list[Any] = []
    if commune_id is not None:
        clauses.append("c.id = ?")
        params.append(commune_id)
    if quartier_id is not None:
        clauses.append("q.id = ?")
        params.append(quartier_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return conn.execute(
        f"""
        SELECT
            m.prenom, m.nom, m.telephone, m.numero_cni, m.numero_electeur,
            c.nom AS commune, sc.nom AS sous_commune, q.nom AS quartier,
            lv.nom AS lieu_de_vote,
            CASE WHEN m.est_responsable = 1 THEN 'Oui' ELSE 'Non' END AS responsable,
            CASE WHEN m.est_coordinateur = 1 THEN 'Oui' ELSE 'Non' END AS coordinateur,
            m.fonction, m.statut_electoral, m.notes
        FROM militants m
        JOIN quartiers q ON q.id = m.quartier_id
        JOIN communes c ON c.id = q.commune_id
        LEFT JOIN sous_communes sc ON sc.id = q.sous_commune_id
        LEFT JOIN lieux_de_vote lv ON lv.id = m.lieu_vote_id
        {where}
        ORDER BY c.nom ASC, q.nom ASC, m.est_responsable DESC, m.nom ASC, m.prenom ASC
        """,
        params,
    ).fetchall()


def export_quartiers_rows(conn: sqlite3.Connection, commune_id: int | None = None) -> list[sqlite3.Row]:
    where = "WHERE c.id = ?" if commune_id is not None else ""
    params = [commune_id] if commune_id is not None else []
    return conn.execute(
        f"""
        SELECT
            c.nom AS commune, sc.nom AS sous_commune, q.nom AS quartier,
            q.population_estimee,
            (SELECT COUNT(*) FROM militants m WHERE m.quartier_id = q.id AND m.est_responsable = 1) AS nb_responsables,
            (SELECT COUNT(*) FROM militants m WHERE m.quartier_id = q.id) AS nb_militants,
            (SELECT COUNT(*) FROM militants m WHERE m.quartier_id = q.id AND m.statut_electoral = 'votant_disponible') AS nb_votants
        FROM quartiers q
        JOIN communes c ON c.id = q.commune_id
        LEFT JOIN sous_communes sc ON sc.id = q.sous_commune_id
        {where}
        ORDER BY c.nom ASC, q.nom ASC
        """,
        params,
    ).fetchall()


def _resolve_quartier_id(
    conn: sqlite3.Connection,
    quartier_nom: str,
    commune_nom: str,
    default_quartier_id: int | None,
) -> int:
    q_nom = quartier_nom.strip()
    c_nom = commune_nom.strip()
    if q_nom and c_nom:
        row = conn.execute(
            """
            SELECT q.id FROM quartiers q
            JOIN communes c ON c.id = q.commune_id
            WHERE LOWER(q.nom) = LOWER(?) AND LOWER(c.nom) = LOWER(?)
            """,
            (q_nom, c_nom),
        ).fetchone()
        if row:
            return row["id"]
    if q_nom:
        row = conn.execute(
            "SELECT id FROM quartiers WHERE LOWER(nom) = LOWER(?) LIMIT 1",
            (q_nom,),
        ).fetchone()
        if row:
            return row["id"]
        if c_nom:
            commune = conn.execute(
                "SELECT id FROM communes WHERE LOWER(nom) = LOWER(?)", (c_nom,)
            ).fetchone()
            cid = commune["id"] if commune else create_commune(conn, c_nom)
            return create_quartier(conn, cid, q_nom)
    if default_quartier_id is not None:
        return default_quartier_id
    raise ValueError("Quartier introuvable et aucun quartier par défaut sélectionné.")


def _resolve_lieu_vote_id(conn: sqlite3.Connection, lieu_nom: str, quartier_id: int) -> int | None:
    nom = lieu_nom.strip()
    if not nom:
        return None
    quartier = get_quartier(conn, quartier_id)
    if not quartier:
        return None
    row = conn.execute(
        "SELECT id FROM lieux_de_vote WHERE LOWER(nom) = LOWER(?) AND commune_id = ?",
        (nom, quartier["commune_id"]),
    ).fetchone()
    if row:
        return row["id"]
    return create_lieu_de_vote(conn, quartier["commune_id"], nom, quartier_ids=[quartier_id])


def import_rows_csv(
    conn: sqlite3.Connection,
    import_type: str,
    rows: list[dict[str, str]],
    default_quartier_id: int | None = None,
    default_commune_id: int | None = None,
) -> dict[str, Any]:
    """Importe une liste normalisée de dictionnaires CSV selon le type demandé."""
    imported = 0
    skipped = 0
    errors: list[str] = []

    for idx, row in enumerate(rows, start=2):
        conn.execute("SAVEPOINT imp_row")
        try:
            def _resolve_commune_id_for_row() -> int | None:
                c_nom = (row.get("commune") or "").strip()
                if c_nom:
                    c_row = conn.execute("SELECT id FROM communes WHERE LOWER(nom) = LOWER(?)", (c_nom,)).fetchone()
                    return c_row["id"] if c_row else create_commune(conn, c_nom)
                return default_commune_id

            if import_type == "communes":
                c_nom = (row.get("commune") or row.get("nom") or "").strip()
                if not c_nom:
                    conn.execute("RELEASE SAVEPOINT imp_row")
                    skipped += 1
                    continue
                create_commune(conn, c_nom, row.get("departement", "Keur Massar"))
                imported += 1
                conn.execute("RELEASE SAVEPOINT imp_row")
                continue

            if import_type == "audiences":
                objet = (row.get("objet") or "").strip()
                if not objet:
                    conn.execute("RELEASE SAVEPOINT imp_row")
                    skipped += 1
                    continue
                create_audience(
                    conn,
                    objet=objet,
                    date_audience=row.get("date_audience", ""),
                    lieu=row.get("lieu", "Bureau You Immo") or "Bureau You Immo",
                    compte_rendu=row.get("compte_rendu", ""),
                    decisions_actions=row.get("decisions_actions", ""),
                )
                imported += 1
                conn.execute("RELEASE SAVEPOINT imp_row")
                continue

            if import_type == "utilisateurs":
                uname = (row.get("username") or "").strip()
                nom_c = (row.get("nom_complet") or row.get("nom") or "").strip()
                pwd = (row.get("password") or "").strip()
                if not uname or not nom_c or not pwd:
                    conn.execute("RELEASE SAVEPOINT imp_row")
                    skipped += 1
                    continue
                create_user(conn, uname, pwd, nom_c, row.get("role", "agent"))
                imported += 1
                conn.execute("RELEASE SAVEPOINT imp_row")
                continue

            if import_type == "sous_communes":
                sc_nom = (row.get("sous_commune") or row.get("nom") or "").strip()
                if not sc_nom:
                    conn.execute("RELEASE SAVEPOINT imp_row")
                    skipped += 1
                    continue
                cid = _resolve_commune_id_for_row()
                if not cid:
                    raise ValueError("Commune manquante.")
                create_sous_commune(conn, cid, sc_nom, row.get("description", ""))
                imported += 1
                conn.execute("RELEASE SAVEPOINT imp_row")
                continue

            if import_type == "quartiers":
                q_nom = (row.get("quartier") or row.get("nom") or "").strip()
                if not q_nom:
                    conn.execute("RELEASE SAVEPOINT imp_row")
                    skipped += 1
                    continue
                cid = _resolve_commune_id_for_row()
                if not cid:
                    raise ValueError("Commune manquante.")
                sc_id = None
                sc_nom = (row.get("sous_commune") or "").strip()
                if sc_nom:
                    sc_row = conn.execute(
                        "SELECT id FROM sous_communes WHERE commune_id = ? AND LOWER(nom) = LOWER(?)",
                        (cid, sc_nom),
                    ).fetchone()
                    sc_id = sc_row["id"] if sc_row else create_sous_commune(conn, cid, sc_nom)
                pop = int(row["population_estimee"]) if (row.get("population_estimee") or "").strip().isdigit() else None
                create_quartier(conn, cid, q_nom, sous_commune_id=sc_id, population_estimee=pop)
                imported += 1
                conn.execute("RELEASE SAVEPOINT imp_row")
                continue

            if import_type == "lieux_de_vote":
                lv_nom = (row.get("lieu_de_vote") or row.get("nom") or "").strip()
                if not lv_nom:
                    conn.execute("RELEASE SAVEPOINT imp_row")
                    skipped += 1
                    continue
                cid = _resolve_commune_id_for_row()
                if not cid:
                    raise ValueError("Commune manquante.")
                nb_b = int(row["nombre_bureaux"]) if (row.get("nombre_bureaux") or "").strip().isdigit() else 1
                q_ids: list[int] = []
                for q_part in (row.get("quartiers_rattaches") or "").split(","):
                    qn = q_part.strip()
                    if not qn:
                        continue
                    q_row = conn.execute(
                        "SELECT id FROM quartiers WHERE commune_id = ? AND LOWER(nom) = LOWER(?)", (cid, qn)
                    ).fetchone()
                    q_ids.append(q_row["id"] if q_row else create_quartier(conn, cid, qn))
                create_lieu_de_vote(conn, cid, lv_nom, row.get("adresse", ""), nb_b, quartier_ids=q_ids)
                imported += 1
                conn.execute("RELEASE SAVEPOINT imp_row")
                continue

            if import_type == "alliances":
                org = (row.get("nom_organisation") or row.get("nom") or "").strip()
                leader = (row.get("leader_nom") or "").strip()
                if not org or not leader:
                    conn.execute("RELEASE SAVEPOINT imp_row")
                    skipped += 1
                    continue
                cid = _resolve_commune_id_for_row()
                qid = None
                q_nom = (row.get("quartier") or "").strip()
                if q_nom and cid:
                    q_row = conn.execute(
                        "SELECT id FROM quartiers WHERE commune_id = ? AND LOWER(nom) = LOWER(?)", (cid, q_nom)
                    ).fetchone()
                    qid = q_row["id"] if q_row else None
                poids = int(row["poids_electoral_estime"]) if (row.get("poids_electoral_estime") or "").strip().isdigit() else None
                statut_al = (row.get("statut_electoral") or "en_discussion").strip()
                if statut_al not in ("en_discussion", "confirmee", "inactive"):
                    statut_al = "en_discussion"
                create_alliance(
                    conn,
                    nom_organisation=org,
                    leader_nom=leader,
                    telephone=(row.get("telephone") or "").strip(),
                    commune_id=cid,
                    quartier_id=qid,
                    poids_electoral_estime=poids,
                    statut=statut_al,
                    notes=row.get("notes", ""),
                )
                imported += 1
                conn.execute("RELEASE SAVEPOINT imp_row")
                continue

            prenom = (row.get("prenom") or "").strip()
            nom = (row.get("nom") or "").strip()
            if not prenom or not nom:
                conn.execute("RELEASE SAVEPOINT imp_row")
                skipped += 1
                continue

            qid = _resolve_quartier_id(
                conn,
                row.get("quartier", ""),
                row.get("commune", ""),
                default_quartier_id,
            )
            tel = (row.get("telephone") or "").strip()
            cni = (row.get("numero_cni") or row.get("cni") or "").strip()

            if import_type == "non_votants":
                create_non_votant(
                    conn,
                    prenom=prenom,
                    nom=nom,
                    quartier_id=qid,
                    telephone=tel,
                    numero_cni=cni,
                    observations=row.get("observations", ""),
                )
            elif import_type == "transferts":
                commune_origine = (row.get("commune_origine") or "Autre commune").strip()
                lv_cible_id = _resolve_lieu_vote_id(conn, row.get("lieu_de_vote", "") or row.get("lieu_vote_cible", ""), qid)
                create_transfert(
                    conn,
                    prenom=prenom,
                    nom=nom,
                    quartier_id=qid,
                    commune_origine=commune_origine,
                    lieu_vote_origine=row.get("lieu_vote_origine", ""),
                    lieu_vote_cible_id=lv_cible_id,
                    telephone=tel,
                    numero_cni=cni,
                    observations=row.get("observations", ""),
                )
            else:  # militants / responsables
                resp_val = (row.get("responsable") or row.get("est_responsable") or "").strip().lower()
                coord_val = (row.get("coordinateur") or row.get("est_coordinateur") or "").strip().lower()
                est_resp = resp_val in ("1", "oui", "true", "vrai", "x")
                est_coord = coord_val in ("1", "oui", "true", "vrai", "x")
                statut = (row.get("statut_electoral") or "votant_disponible").strip()
                if statut not in ("votant_disponible", "non_votant", "en_cours_inscription", "a_transferer", "transfert_en_cours"):
                    statut = "votant_disponible"
                lv_id = _resolve_lieu_vote_id(conn, row.get("lieu_de_vote", ""), qid)
                create_militant(
                    conn,
                    prenom=prenom,
                    nom=nom,
                    quartier_id=qid,
                    telephone=tel,
                    numero_cni=cni,
                    numero_electeur=row.get("numero_electeur", ""),
                    lieu_vote_id=lv_id,
                    est_responsable=est_resp,
                    est_coordinateur=est_coord,
                    fonction=row.get("fonction", ""),
                    statut_electoral=statut,
                    notes=row.get("notes", ""),
                    commune_origine=row.get("commune_origine", ""),
                )
            imported += 1
            conn.execute("RELEASE SAVEPOINT imp_row")
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK TO SAVEPOINT imp_row")
            conn.execute("RELEASE SAVEPOINT imp_row")
            skipped += 1
            errors.append(f"Ligne {idx} ignorée (doublon CNI/nom).")
        except Exception as exc:
            conn.execute("ROLLBACK TO SAVEPOINT imp_row")
            conn.execute("RELEASE SAVEPOINT imp_row")
            skipped += 1
            errors.append(f"Ligne {idx} : {exc}")

    return {"imported": imported, "skipped": skipped, "errors": errors[:10]}


# ============================================================================
# BLOC 5 — COMPTES UTILISATEURS (MULTI-UTILISATEURS)
# ============================================================================
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${dk}"


def verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return hmac.compare_digest(dk, expected)


def authenticate_user(conn: sqlite3.Connection, username: str, password: str) -> sqlite3.Row | None:
    row = conn.execute(
        "SELECT * FROM utilisateurs WHERE LOWER(username) = LOWER(?) AND actif = 1",
        (username.strip(),),
    ).fetchone()
    if row and verify_password(password, row["password_hash"]):
        return row
    return None


def list_users(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, username, nom_complet, role, actif, created_at FROM utilisateurs ORDER BY id ASC"
    ).fetchall()


def create_user(
    conn: sqlite3.Connection,
    username: str,
    password: str,
    nom_complet: str,
    role: str = "agent",
) -> int:
    username = username.strip()
    nom_complet = nom_complet.strip()
    if not username or not password or not nom_complet:
        raise ValueError("Identifiant, nom complet et mot de passe sont obligatoires.")
    if role not in ("admin", "coordinateur", "agent"):
        role = "agent"
    cur = conn.execute(
        "INSERT INTO utilisateurs (username, nom_complet, role, password_hash, actif) VALUES (?, ?, ?, ?, 1)",
        (username, nom_complet, role, hash_password(password)),
    )
    return cur.lastrowid


def toggle_user_actif(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute("UPDATE utilisateurs SET actif = 1 - actif WHERE id = ?", (user_id,))


def delete_user(conn: sqlite3.Connection, user_id: int) -> None:
    total_admins = conn.execute(
        "SELECT COUNT(*) FROM utilisateurs WHERE role = 'admin' AND actif = 1"
    ).fetchone()[0]
    target = conn.execute("SELECT role, actif FROM utilisateurs WHERE id = ?", (user_id,)).fetchone()
    if target and target["role"] == "admin" and target["actif"] == 1 and total_admins <= 1:
        raise ValueError("Impossible de supprimer le dernier administrateur actif.")
    conn.execute("DELETE FROM utilisateurs WHERE id = ?", (user_id,))


# ============================================================================
# BLOC 6 — ASSEMBLÉE GÉNÉRALE (ARC) & ÉMARGEMENT PAR POSTE
# ============================================================================
def list_ags(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT ag.*,
               (SELECT COUNT(*) FROM ag_participants p WHERE p.ag_id = ag.id) AS nb_inscrits,
               (SELECT COUNT(*) FROM ag_participants p WHERE p.ag_id = ag.id AND p.est_present = 1) AS nb_presents
        FROM assemblees_generales ag
        ORDER BY ag.date_ag DESC, ag.id DESC
        """
    ).fetchall()


def get_ag(conn: sqlite3.Connection, ag_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM assemblees_generales WHERE id = ?", (ag_id,)).fetchone()


def create_ag(
    conn: sqlite3.Connection,
    titre: str,
    date_ag: str = "",
    lieu: str = "Keur Massar",
    ordre_du_jour: str = "",
) -> int:
    titre = titre.strip()
    if not titre:
        raise ValueError("Le titre de l'Assemblée Générale est obligatoire.")
    date_val = date_ag.strip().replace("T", " ") or None
    if date_val:
        cur = conn.execute(
            "INSERT INTO assemblees_generales (titre, date_ag, lieu, ordre_du_jour) VALUES (?, ?, ?, ?)",
            (titre, date_val, lieu.strip() or "Keur Massar", ordre_du_jour.strip() or None),
        )
    else:
        cur = conn.execute(
            "INSERT INTO assemblees_generales (titre, lieu, ordre_du_jour) VALUES (?, ?, ?)",
            (titre, lieu.strip() or "Keur Massar", ordre_du_jour.strip() or None),
        )
    return cur.lastrowid


def delete_ag(conn: sqlite3.Connection, ag_id: int) -> None:
    conn.execute("DELETE FROM assemblees_generales WHERE id = ?", (ag_id,))


def list_ag_participants(conn: sqlite3.Connection, ag_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM ag_participants WHERE ag_id = ? ORDER BY id ASC",
        (ag_id,),
    ).fetchall()


def add_ag_participant(
    conn: sqlite3.Connection,
    ag_id: int,
    prenom: str,
    nom: str,
    poste: str = "Militant(e)",
    commune_quartier: str = "",
    telephone: str = "",
) -> int:
    prenom = prenom.strip()
    nom = nom.strip()
    if not prenom or not nom:
        raise ValueError("Le prénom et le nom sont obligatoires.")
    cur = conn.execute(
        """
        INSERT INTO ag_participants (ag_id, prenom, nom, poste, commune_quartier, telephone, est_present)
        VALUES (?, ?, ?, ?, ?, ?, 0)
        """,
        (ag_id, prenom, nom, poste.strip() or "Militant(e)", commune_quartier.strip() or None, telephone.strip() or None),
    )
    return cur.lastrowid


def toggle_ag_participant_present(conn: sqlite3.Connection, participant_id: int) -> None:
    conn.execute("UPDATE ag_participants SET est_present = 1 - est_present WHERE id = ?", (participant_id,))


def toggle_ag_participant_ensemble(conn: sqlite3.Connection, participant_id: int) -> None:
    conn.execute("UPDATE ag_participants SET dans_ensemble = 1 - dans_ensemble WHERE id = ?", (participant_id,))


def delete_ag_participant(conn: sqlite3.Connection, participant_id: int) -> None:
    conn.execute("DELETE FROM ag_participants WHERE id = ?", (participant_id,))


