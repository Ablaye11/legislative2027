"""Utilitaires d'import/export CSV, modèles et stockage sécurisé de documents."""

from __future__ import annotations

import csv
import io
import re
import unicodedata
import uuid
import xml.etree.ElementTree as ET
import zipfile
from email.parser import BytesParser
from email.policy import default as email_default
from pathlib import Path
from typing import Any

from database.connection import PROJECT_ROOT

UPLOADS_DIR = PROJECT_ROOT / "uploads"

CSV_HEADER_ALIASES = {
    "prenom": "prenom",
    "prénom": "prenom",
    "first_name": "prenom",
    "nom": "nom",
    "last_name": "nom",
    "telephone": "telephone",
    "téléphone": "telephone",
    "tel": "telephone",
    "tél": "telephone",
    "numero_cni": "numero_cni",
    "n_cni": "numero_cni",
    "cni": "numero_cni",
    "numero_electeur": "numero_electeur",
    "electeur": "numero_electeur",
    "commune": "commune",
    "sous_commune": "sous_commune",
    "quartier": "quartier",
    "lieu_de_vote": "lieu_de_vote",
    "lieu_vote": "lieu_de_vote",
    "lieu_vote_cible": "lieu_vote_cible",
    "responsable": "responsable",
    "est_responsable": "responsable",
    "coordinateur": "coordinateur",
    "est_coordinateur": "coordinateur",
    "fonction": "fonction",
    "statut_electoral": "statut_electoral",
    "statut": "statut_electoral",
    "commune_origine": "commune_origine",
    "lieu_vote_origine": "lieu_vote_origine",
    "observations": "observations",
    "notes": "notes",
    "population_estimee": "population_estimee",
    "description": "description",
    "adresse": "adresse",
    "nombre_bureaux": "nombre_bureaux",
    "bureaux": "nombre_bureaux",
    "nom_organisation": "nom_organisation",
    "organisation": "nom_organisation",
    "parti": "nom_organisation",
    "leader_nom": "leader_nom",
    "leader": "leader_nom",
    "representant": "leader_nom",
    "poids_electoral_estime": "poids_electoral_estime",
    "poids_estime": "poids_electoral_estime",
    "quartiers_rattaches": "quartiers_rattaches",
}


def _normalize_header(name: str) -> str:
    clean = name.strip().lstrip("\ufeff").lower()
    clean = "".join(
        ch for ch in unicodedata.normalize("NFKD", clean) if not unicodedata.combining(ch)
    )
    clean = re.sub(r"[^a-z0-9]+", "_", clean).strip("_")
    return CSV_HEADER_ALIASES.get(clean, clean)


def decode_text_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def parse_csv_dicts(raw_bytes: bytes) -> list[dict[str, str]]:
    """Lit un fichier CSV (séparateur ';', ',' ou tabulation) avec en-têtes normalisés."""
    text = decode_text_bytes(raw_bytes).strip()
    if not text:
        return []
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t")
    except csv.Error:
        dialect = csv.excel
        if ";" in sample.splitlines()[0]:
            dialect.delimiter = ";"

    reader = csv.reader(io.StringIO(text), dialect)
    raw_rows = list(reader)
    if not raw_rows:
        return []

    headers = [_normalize_header(h) for h in raw_rows[0]]
    result: list[dict[str, str]] = []
    for values in raw_rows[1:]:
        if not any(v.strip() for v in values):
            continue
        row_dict: dict[str, str] = {}
        for i, header in enumerate(headers):
            if header:
                row_dict[header] = values[i].strip() if i < len(values) else ""
        result.append(row_dict)
    return result


def _col_letters_to_index(cell_ref: str) -> int:
    letters = "".join(ch for ch in cell_ref if ch.isalpha()).upper()
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def parse_xlsx_dicts(raw_bytes: bytes) -> list[dict[str, str]]:
    """Lit la première feuille d'un fichier Excel (.xlsx) sans dépendance externe."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root_ss = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root_ss:
                if si.tag.endswith("si"):
                    parts = [elem.text or "" for elem in si.iter() if elem.tag.endswith("t")]
                    shared_strings.append("".join(parts))

        sheet_names = sorted(
            n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
        )
        if not sheet_names:
            return []

        root_ws = ET.fromstring(zf.read(sheet_names[0]))
        raw_rows: list[list[str]] = []
        for row_el in root_ws.iter():
            if not row_el.tag.endswith("row"):
                continue
            row_vals: dict[int, str] = {}
            max_col = -1
            for cell in row_el:
                if not cell.tag.endswith("c"):
                    continue
                ref = cell.attrib.get("r", "")
                col_idx = _col_letters_to_index(ref) if ref else (max_col + 1)
                max_col = max(max_col, col_idx)
                ctype = cell.attrib.get("t", "")
                val_text = ""
                if ctype == "inlineStr":
                    val_text = "".join(t.text or "" for t in cell.iter() if t.tag.endswith("t"))
                else:
                    v_el = next((ch for ch in cell if ch.tag.endswith("v")), None)
                    if v_el is not None and v_el.text is not None:
                        if ctype == "s" and v_el.text.strip().isdigit():
                            s_idx = int(v_el.text.strip())
                            val_text = shared_strings[s_idx] if 0 <= s_idx < len(shared_strings) else ""
                        else:
                            val_text = v_el.text
                row_vals[col_idx] = val_text.strip()
            if max_col >= 0:
                raw_rows.append([row_vals.get(i, "") for i in range(max_col + 1)])

    if not raw_rows:
        return []

    headers = [_normalize_header(h) for h in raw_rows[0]]
    result: list[dict[str, str]] = []
    for values in raw_rows[1:]:
        if not any(v.strip() for v in values):
            continue
        row_dict: dict[str, str] = {}
        for i, header in enumerate(headers):
            if header:
                row_dict[header] = values[i].strip() if i < len(values) else ""
        result.append(row_dict)
    return result


def parse_spreadsheet_dicts(filename: str, raw_bytes: bytes) -> list[dict[str, str]]:
    """Lit automatiquement un fichier Excel (.xlsx) ou CSV (.csv)."""
    if filename.lower().endswith(".xlsx") or raw_bytes[:2] == b"PK":
        return parse_xlsx_dicts(raw_bytes)
    return parse_csv_dicts(raw_bytes)


def rows_to_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    """Génère un CSV UTF-8 avec BOM et séparateur ';' (compatible Excel français)."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if val is None else val for val in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def parse_multipart_form(
    content_type: str, body: bytes
) -> tuple[dict[str, list[str]], dict[str, dict[str, Any]]]:
    """Parse un formulaire multipart/form-data sans dépendance externe ni module déprécié."""
    header_bytes = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
    msg = BytesParser(policy=email_default).parsebytes(header_bytes + body)

    fields: dict[str, list[str]] = {}
    files: dict[str, dict[str, Any]] = {}
    if not msg.is_multipart():
        return fields, files

    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename is not None:
            files[name] = {
                "filename": Path(filename).name,
                "content_type": part.get_content_type() or "application/octet-stream",
                "data": payload,
            }
        else:
            charset = part.get_content_charset() or "utf-8"
            fields.setdefault(name, []).append(payload.decode(charset, errors="replace"))
    return fields, files


def save_uploaded_file(
    original_name: str,
    data: bytes,
    uploads_dir: Path | str = UPLOADS_DIR,
) -> tuple[str, int]:
    """Enregistre un document importé avec un nom unique sécurisé."""
    target_dir = Path(uploads_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_base = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(original_name).name).strip("._") or "document"
    stored_name = f"{uuid.uuid4().hex[:12]}_{safe_base}"
    dest = target_dir / stored_name
    dest.write_bytes(data)
    return stored_name, len(data)


def remove_uploaded_file(stored_name: str, uploads_dir: Path | str = UPLOADS_DIR) -> None:
    target = Path(uploads_dir) / Path(stored_name).name
    if target.is_file():
        target.unlink()


def sample_csv_template(template_type: str) -> tuple[str, bytes]:
    """Retourne un fichier modèle CSV prêt à remplir."""
    templates = {
        "militants": (
            "modele_militants.csv",
            ["prenom", "nom", "telephone", "numero_cni", "commune", "quartier", "lieu_de_vote", "responsable", "fonction", "statut_electoral"],
            [["Mariama", "Diallo", "771234567", "2789199400101", "Keur Massar Nord", "Nyandioran", "École Élémentaire Nyandioran", "Non", "", "votant_disponible"]],
        ),
        "non_votants": (
            "modele_non_votants.csv",
            ["prenom", "nom", "telephone", "numero_cni", "commune", "quartier", "observations"],
            [["Pape", "Seck", "782223344", "1789200400202", "Keur Massar Nord", "Nyandioran", "CNI valide, à inscrire"]],
        ),
        "transferts": (
            "modele_transferts.csv",
            ["prenom", "nom", "telephone", "numero_cni", "commune_origine", "lieu_vote_origine", "commune", "quartier", "lieu_de_vote"],
            [["Abdoulaye", "Ba", "779998877", "1789198800303", "Pikine", "École Pikine", "Keur Massar Nord", "Nyandioran", "École Élémentaire Nyandioran"]],
        ),
        "quartiers": (
            "modele_quartiers.csv",
            ["commune", "sous_commune", "quartier", "population_estimee"],
            [["Keur Massar Nord", "Zone Nyandioran & Alentours", "Nouveau Quartier Exemple", "12000"]],
        ),
        "sous_communes": (
            "modele_sous_communes.csv",
            ["commune", "nom", "description"],
            [["Keur Massar Nord", "Zone Exemple", "Description du secteur"]],
        ),
        "lieux_de_vote": (
            "modele_lieux_de_vote.csv",
            ["commune", "nom", "adresse", "nombre_bureaux", "quartiers_rattaches"],
            [["Keur Massar Nord", "École Exemple", "Avenue Principale", "6", "Nyandioran, Darou Salam"]],
        ),
        "alliances": (
            "modele_alliances.csv",
            ["nom_organisation", "leader_nom", "telephone", "commune", "quartier", "poids_electoral_estime", "statut", "notes"],
            [["Mouvement Exemple", "Mamadou Ba", "771002030", "Keur Massar Nord", "Nyandioran", "250", "confirmee", "Accord local"]],
        ),
        "communes": (
            "modele_communes.csv",
            ["nom", "departement"],
            [["Malika", "Keur Massar"]],
        ),
        "audiences": (
            "modele_audiences.csv",
            ["objet", "date_audience", "lieu", "compte_rendu", "decisions_actions"],
            [["Rencontre coordinateurs", "2026-12-05 10:00", "Bureau You Immo", "Échanges positifs", "Mobilisation terrain"]],
        ),
        "utilisateurs": (
            "modele_utilisateurs.csv",
            ["username", "nom_complet", "role", "password"],
            [["agent1", "Fatou Diallo", "agent", "MotDePasse123"]],
        ),
    }
    if template_type not in templates:
        template_type = "militants"
    filename, headers, rows = templates[template_type]
    return filename, rows_to_csv_bytes(headers, rows)

