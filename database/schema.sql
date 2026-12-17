-- ============================================================================
-- BASE DE DONNÉES CAMPAGNE ÉLECTORALE 2027 - YOU IMMO (KEUR MASSAR NORD)
-- Architecture ordonnée en SECTIONS MÈRES et SECTIONS FILLES (SQLite 3)
-- ============================================================================

PRAGMA foreign_keys = ON;

-- ============================================================================
-- BLOC 1 — SECTION MÈRE : TERRITOIRE (DÉPARTEMENTS -> COMMUNES)
--   └── Fille 1.0 : Communes (rattachées à un Département)
--   └── Fille 1.1 : Sous-comités
--   └── Fille 1.2 : Quartiers (devient Section Mère pour Responsables & Militants)
--   └── Fille 1.3 : Lieux de vote & liaison N:M Quartiers <-> Lieux de vote
-- ============================================================================

CREATE TABLE IF NOT EXISTS departements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL UNIQUE,
    region TEXT NOT NULL DEFAULT 'Dakar',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS communes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    departement_id INTEGER REFERENCES departements(id) ON DELETE CASCADE,
    nom TEXT NOT NULL UNIQUE,
    departement TEXT NOT NULL DEFAULT 'Keur Massar',
    est_cible_principale INTEGER NOT NULL DEFAULT 0 CHECK (est_cible_principale IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Fille 1.1 : Sous-communes (rattachées à une Commune Mère)
CREATE TABLE IF NOT EXISTS sous_communes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    commune_id INTEGER NOT NULL REFERENCES communes(id) ON DELETE CASCADE,
    nom TEXT NOT NULL,
    description TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (commune_id, nom)
);

-- Fille 1.2 : Quartiers (rattachés à une Commune Mère et optionnellement une Sous-commune)
CREATE TABLE IF NOT EXISTS quartiers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    commune_id INTEGER NOT NULL REFERENCES communes(id) ON DELETE CASCADE,
    sous_commune_id INTEGER REFERENCES sous_communes(id) ON DELETE SET NULL,
    nom TEXT NOT NULL,
    population_estimee INTEGER,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (commune_id, nom)
);

-- Fille 1.3 : Lieux de vote (rattachés à une Commune Mère)
CREATE TABLE IF NOT EXISTS lieux_de_vote (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    commune_id INTEGER NOT NULL REFERENCES communes(id) ON DELETE CASCADE,
    nom TEXT NOT NULL,
    adresse TEXT,
    nombre_bureaux INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (commune_id, nom)
);

-- Table de liaison Mère/Fille : quels quartiers votent dans quel lieu de vote
CREATE TABLE IF NOT EXISTS quartier_lieu_vote (
    quartier_id INTEGER NOT NULL REFERENCES quartiers(id) ON DELETE CASCADE,
    lieu_vote_id INTEGER NOT NULL REFERENCES lieux_de_vote(id) ON DELETE CASCADE,
    PRIMARY KEY (quartier_id, lieu_vote_id)
);

-- ============================================================================
-- BLOC 2 — SECTION MÈRE : MILITANTS, RESPONSABLES & SYNCHRONISATION ÉLECTORALE
--   └── Rattachés au Quartier (Mère) et au Lieu de vote
--   └── Fille 2.1 : Suivi des cartes non-votantes (synchronisation auto)
--   └── Fille 2.2 : Changements de lieu de vote / transferts (synchronisation auto)
-- ============================================================================

CREATE TABLE IF NOT EXISTS militants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prenom TEXT NOT NULL,
    nom TEXT NOT NULL,
    telephone TEXT,
    numero_cni TEXT UNIQUE,
    numero_electeur TEXT UNIQUE,
    quartier_id INTEGER NOT NULL REFERENCES quartiers(id) ON DELETE RESTRICT,
    lieu_vote_id INTEGER REFERENCES lieux_de_vote(id) ON DELETE SET NULL,
    est_responsable INTEGER NOT NULL DEFAULT 0 CHECK (est_responsable IN (0, 1)),
    est_coordinateur INTEGER NOT NULL DEFAULT 0 CHECK (est_coordinateur IN (0, 1)),
    fonction TEXT,
    statut_electoral TEXT NOT NULL DEFAULT 'votant_disponible' CHECK (
        statut_electoral IN (
            'votant_disponible',
            'non_votant',
            'en_cours_inscription',
            'a_transferer',
            'transfert_en_cours'
        )
    ),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Fille 2.1 : Suivi des cartes d'identité non-votantes
CREATE TABLE IF NOT EXISTS suivi_non_votants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    militant_id INTEGER NOT NULL UNIQUE REFERENCES militants(id) ON DELETE CASCADE,
    date_signalement TEXT NOT NULL DEFAULT (DATE('now')),
    a_cni_valide INTEGER NOT NULL DEFAULT 1 CHECK (a_cni_valide IN (0, 1)),
    date_depot_dossier TEXT,
    date_validation_votant TEXT,
    transforme_en_votant INTEGER NOT NULL DEFAULT 0 CHECK (transforme_en_votant IN (0, 1)),
    observations TEXT
);

CREATE TRIGGER IF NOT EXISTS trg_sync_non_votant_update
AFTER UPDATE OF transforme_en_votant ON suivi_non_votants
FOR EACH ROW
WHEN NEW.transforme_en_votant = 1 AND OLD.transforme_en_votant = 0
BEGIN
    UPDATE militants
    SET statut_electoral = 'votant_disponible',
        updated_at = CURRENT_TIMESTAMP
    WHERE id = NEW.militant_id;

    UPDATE suivi_non_votants
    SET date_validation_votant = COALESCE(date_validation_votant, DATE('now'))
    WHERE id = NEW.id;
END;

-- Fille 2.2 : Changements de lieu de vote (transferts depuis Pikine, Thiès, etc.)
CREATE TABLE IF NOT EXISTS transferts_electoraux (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    militant_id INTEGER NOT NULL UNIQUE REFERENCES militants(id) ON DELETE CASCADE,
    commune_origine TEXT NOT NULL,
    lieu_vote_origine TEXT,
    commune_cible_id INTEGER NOT NULL REFERENCES communes(id),
    lieu_vote_cible_id INTEGER REFERENCES lieux_de_vote(id) ON DELETE SET NULL,
    statut TEXT NOT NULL DEFAULT 'a_faire' CHECK (
        statut IN ('a_faire', 'dossier_depose', 'valide', 'rejete')
    ),
    date_demande TEXT NOT NULL DEFAULT (DATE('now')),
    date_validation TEXT,
    observations TEXT
);

CREATE TRIGGER IF NOT EXISTS trg_sync_transfert_update
AFTER UPDATE OF statut ON transferts_electoraux
FOR EACH ROW
WHEN NEW.statut = 'valide' AND OLD.statut != 'valide'
BEGIN
    UPDATE militants
    SET statut_electoral = 'votant_disponible',
        lieu_vote_id = COALESCE(NEW.lieu_vote_cible_id, lieu_vote_id),
        updated_at = CURRENT_TIMESTAMP
    WHERE id = NEW.militant_id;

    UPDATE transferts_electoraux
    SET date_validation = COALESCE(date_validation, DATE('now'))
    WHERE id = NEW.id;
END;

-- ============================================================================
-- BLOC 3 — SECTION MÈRE : BUREAU & PARTENAIRES (ALLIANCES & AUDIENCES)
--   └── Alliances (partis, mouvements, leaders)
--   └── Audiences (Mère) -> Participants à l'audience (Fille)
-- ============================================================================

CREATE TABLE IF NOT EXISTS alliances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom_organisation TEXT NOT NULL,
    leader_nom TEXT NOT NULL,
    telephone TEXT,
    commune_id INTEGER REFERENCES communes(id) ON DELETE SET NULL,
    quartier_id INTEGER REFERENCES quartiers(id) ON DELETE SET NULL,
    poids_electoral_estime INTEGER,
    statut TEXT NOT NULL DEFAULT 'en_discussion' CHECK (
        statut IN ('en_discussion', 'confirmee', 'inactive')
    ),
    date_accord TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- BLOC 3C — COMPTES UTILISATEURS (MULTI-UTILISATEURS)
-- ============================================================================
CREATE TABLE IF NOT EXISTS utilisateurs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    nom_complet TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'agent' CHECK (role IN ('admin', 'coordinateur', 'agent')),
    password_hash TEXT NOT NULL,
    actif INTEGER NOT NULL DEFAULT 1 CHECK (actif IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- BLOC 3D — ASSEMBLÉE GÉNÉRALE (ARC) & ÉMARGEMENT PAR POSTE
-- ============================================================================
CREATE TABLE IF NOT EXISTS assemblees_generales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titre TEXT NOT NULL,
    date_ag TEXT NOT NULL DEFAULT (DATETIME('now', 'localtime')),
    lieu TEXT NOT NULL DEFAULT 'Keur Massar',
    ordre_du_jour TEXT,
    compte_rendu TEXT,
    resolutions TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ag_participants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ag_id INTEGER NOT NULL REFERENCES assemblees_generales(id) ON DELETE CASCADE,
    prenom TEXT NOT NULL,
    nom TEXT NOT NULL,
    poste TEXT NOT NULL DEFAULT 'Militant(e)',
    commune_quartier TEXT,
    telephone TEXT,
    est_present INTEGER NOT NULL DEFAULT 0 CHECK (est_present IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Section Mère : Audience au bureau
CREATE TABLE IF NOT EXISTS audiences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date_audience TEXT NOT NULL DEFAULT (DATETIME('now', 'localtime')),
    objet TEXT NOT NULL,
    compte_rendu TEXT,
    decisions_actions TEXT,
    lieu TEXT NOT NULL DEFAULT 'Bureau You Immo',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Section Fille : Participants reçus lors d'une audience
CREATE TABLE IF NOT EXISTS audience_participants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audience_id INTEGER NOT NULL REFERENCES audiences(id) ON DELETE CASCADE,
    type_participant TEXT NOT NULL CHECK (
        type_participant IN ('coordinateur', 'responsable', 'militant', 'alliance', 'autre')
    ),
    militant_id INTEGER REFERENCES militants(id) ON DELETE SET NULL,
    alliance_id INTEGER REFERENCES alliances(id) ON DELETE SET NULL,
    prenom_libre TEXT,
    nom_libre TEXT,
    adresse_libre TEXT,
    telephone_libre TEXT,
    role_ou_remarque TEXT,
    est_passe INTEGER NOT NULL DEFAULT 0 CHECK (est_passe IN (0, 1))
);

-- ============================================================================
-- BLOC 3B — BIBLIOTHÈQUE DE DOCUMENTS & PIÈCES JUSTIFICATIVES
-- ============================================================================
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titre TEXT NOT NULL,
    categorie TEXT NOT NULL DEFAULT 'general' CHECK (
        categorie IN ('general', 'liste', 'audience', 'alliance', 'transfert', 'non_votant')
    ),
    commune_id INTEGER REFERENCES communes(id) ON DELETE SET NULL,
    quartier_id INTEGER REFERENCES quartiers(id) ON DELETE SET NULL,
    nom_fichier_original TEXT NOT NULL,
    chemin_stockage TEXT NOT NULL UNIQUE,
    mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
    taille_octets INTEGER NOT NULL DEFAULT 0,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- BLOC 3C — COMPTES UTILISATEURS (MULTI-UTILISATEURS)
-- ============================================================================
CREATE TABLE IF NOT EXISTS utilisateurs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    nom_complet TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'agent' CHECK (role IN ('admin', 'coordinateur', 'agent')),
    password_hash TEXT NOT NULL,
    actif INTEGER NOT NULL DEFAULT 1 CHECK (actif IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- BLOC 3D — ASSEMBLÉE GÉNÉRALE (ARC) & ÉMARGEMENT PAR POSTE
-- ============================================================================
CREATE TABLE IF NOT EXISTS assemblees_generales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titre TEXT NOT NULL,
    date_ag TEXT NOT NULL DEFAULT (DATETIME('now', 'localtime')),
    lieu TEXT NOT NULL DEFAULT 'Keur Massar',
    ordre_du_jour TEXT,
    compte_rendu TEXT,
    resolutions TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ag_participants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ag_id INTEGER NOT NULL REFERENCES assemblees_generales(id) ON DELETE CASCADE,
    prenom TEXT NOT NULL,
    nom TEXT NOT NULL,
    poste TEXT NOT NULL DEFAULT 'Militant(e)',
    commune_quartier TEXT,
    telephone TEXT,
    est_present INTEGER NOT NULL DEFAULT 0 CHECK (est_present IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- BLOC 4 — INDEX & VUE DE SYNCHRONISATION
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_sous_communes_commune ON sous_communes(commune_id);
CREATE INDEX IF NOT EXISTS idx_quartiers_commune ON quartiers(commune_id);
CREATE INDEX IF NOT EXISTS idx_quartiers_sous_commune ON quartiers(sous_commune_id);
CREATE INDEX IF NOT EXISTS idx_lieux_commune ON lieux_de_vote(commune_id);
CREATE INDEX IF NOT EXISTS idx_militants_quartier ON militants(quartier_id);
CREATE INDEX IF NOT EXISTS idx_militants_statut ON militants(statut_electoral);

CREATE VIEW IF NOT EXISTS vue_militants_votants AS
SELECT
    m.id,
    m.prenom,
    m.nom,
    m.telephone,
    m.numero_cni,
    m.numero_electeur,
    m.est_responsable,
    m.est_coordinateur,
    m.fonction,
    m.statut_electoral,
    q.id AS quartier_id,
    q.nom AS quartier_nom,
    sc.id AS sous_commune_id,
    sc.nom AS sous_commune_nom,
    c.id AS commune_id,
    c.nom AS commune_nom,
    lv.id AS lieu_vote_id,
    lv.nom AS lieu_vote_nom
FROM militants m
JOIN quartiers q ON q.id = m.quartier_id
JOIN communes c ON c.id = q.commune_id
LEFT JOIN sous_communes sc ON sc.id = q.sous_commune_id
LEFT JOIN lieux_de_vote lv ON lv.id = m.lieu_vote_id
WHERE m.statut_electoral = 'votant_disponible';
 