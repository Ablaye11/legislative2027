"""Vues de gestion des Documents joints et d'Import / Export de listes CSV."""

from __future__ import annotations

import sqlite3

from .layout import ICONS, action_drawer, e, render_layout, section_fille, section_mere, table_toolbar

CATEGORIE_LABELS = {
    "general": ("Document général", "badge-gray"),
    "liste": ("Liste électorale", "badge-green"),
    "audience": ("Compte-rendu audience", "badge-blue"),
    "alliance": ("Protocole d'alliance", "badge-purple"),
    "transfert": ("Dossier transfert", "badge-amber"),
    "non_votant": ("Dossier non-votant", "badge-red"),
}


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} o"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} Ko"
    return f"{size_bytes / (1024 * 1024):.1f} Mo"


def render_documents_page(
    documents: list[sqlite3.Row],
    communes: list[sqlite3.Row],
    quartiers: list[sqlite3.Row],
    stats: dict[str, int],
    selected_cat: str = "tous",
    msg: str = "",
    err: str = "",
) -> str:
    c_options = '<option value="">-- Aucune / Général --</option>' + "".join(
        f'<option value="{c["id"]}">{e(c["nom"])}</option>' for c in communes
    )
    q_options = '<option value="">-- Aucun / Général --</option>' + "".join(
        f'<option value="{q["id"]}">{e(q["commune_nom"])} — {e(q["nom"])}</option>' for q in quartiers
    )
    q_req_options = '<option value="">-- Uniquement si colonne quartier absente du CSV --</option>' + "".join(
        f'<option value="{q["id"]}">{e(q["commune_nom"])} — {e(q["nom"])}</option>' for q in quartiers
    )

    # 1. Export rapide de toutes les listes
    export_html = """
    <div class="grid-cards">
      <div class="card" style="margin-bottom:0;">
        <h4 style="margin:0 0 6px;">Militants &amp; Responsables</h4>
        <p class="muted" style="margin:0 0 10px;">Tous les militants, responsables et coordinateurs avec quartier et statut.</p>
        <a class="btn btn-sm" href="/export/militants.csv">Exporter CSV (Excel)</a>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h4 style="margin:0 0 6px;">Cartes Non-Votants</h4>
        <p class="muted" style="margin:0 0 10px;">Liste de suivi des cartes CNI non-votantes et statut de transformation.</p>
        <a class="btn btn-sm" href="/export/non-votants.csv">Exporter CSV (Excel)</a>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h4 style="margin:0 0 6px;">Changements Lieu de Vote</h4>
        <p class="muted" style="margin:0 0 10px;">Militants à transférer (commune d'origine, cible et avancement).</p>
        <a class="btn btn-sm" href="/export/transferts.csv">Exporter CSV (Excel)</a>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h4 style="margin:0 0 6px;">Quartiers &amp; Lieux de Vote</h4>
        <p class="muted" style="margin:0 0 10px;">Statistiques par quartier ou liste des centres de vote et quartiers liés.</p>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <a class="btn btn-sm" href="/export/quartiers.csv">Quartiers CSV</a>
          <a class="btn btn-sm btn-secondary" href="/export/lieux-vote.csv">Lieux de vote CSV</a>
        </div>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h4 style="margin:0 0 6px;">Alliances &amp; Audiences</h4>
        <p class="muted" style="margin:0 0 10px;">Partenaires alliés et comptes-rendus d'audiences au bureau.</p>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <a class="btn btn-sm" href="/export/alliances.csv">Alliances CSV</a>
          <a class="btn btn-sm btn-secondary" href="/export/audiences.csv">Audiences CSV</a>
        </div>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h4 style="margin:0 0 6px;">Sauvegarde Complète</h4>
        <p class="muted" style="margin:0 0 10px;">Télécharger la base de données SQLite complète (.db).</p>
        <a class="btn btn-sm btn-secondary" href="/export/sauvegarde.db">Télécharger la base (.db)</a>
      </div>
    </div>
    """

    # 2. Import de listes CSV / Excel (.xlsx)
    import_html = f"""
    <form method="POST" action="/import/liste" enctype="multipart/form-data">
      <div class="form-grid">
        <div class="form-field">
          <label>Type de liste à importer *</label>
          <select name="import_type" required>
            <option value="militants">Militants &amp; Responsables</option>
            <option value="non_votants">Cartes Non-Votants</option>
            <option value="transferts">Changements de lieu de vote</option>
            <option value="communes">Communes</option>
            <option value="sous_communes">Sous-communes</option>
            <option value="quartiers">Quartiers</option>
            <option value="lieux_de_vote">Lieux de vote</option>
            <option value="alliances">Alliances politiques</option>
            <option value="audiences">Audiences</option>
            <option value="utilisateurs">Comptes utilisateurs</option>
          </select>
        </div>
        <div class="form-field">
          <label>Fichier Excel (.xlsx) ou CSV (.csv) *</label>
          <input type="file" name="fichier_csv" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" required>
        </div>
        <div class="form-field">
          <label>Quartier par défaut (si absent du fichier)</label>
          <select name="default_quartier_id">{q_req_options}</select>
        </div>
        <div class="form-field">
          <label>Commune par défaut (si absente du fichier)</label>
          <select name="default_commune_id">{c_options}</select>
        </div>
      </div>
      <div style="margin-top:12px; display:flex; flex-wrap:wrap; gap:8px; align-items:center;">
        <button type="submit" class="btn">Importer la liste (Excel / CSV)</button>
        <span class="muted">Modèles CSV :</span>
        <a class="btn btn-sm btn-secondary" href="/documents/modele/militants">Militants</a>
        <a class="btn btn-sm btn-secondary" href="/documents/modele/non_votants">Non-Votants</a>
        <a class="btn btn-sm btn-secondary" href="/documents/modele/transferts">Transferts</a>
        <a class="btn btn-sm btn-secondary" href="/documents/modele/quartiers">Quartiers</a>
        <a class="btn btn-sm btn-secondary" href="/documents/modele/sous_communes">Sous-communes</a>
        <a class="btn btn-sm btn-secondary" href="/documents/modele/lieux_de_vote">Lieux de vote</a>
        <a class="btn btn-sm btn-secondary" href="/documents/modele/alliances">Alliances</a>
      </div>
    </form>
    <div class="card" style="margin-top:14px; margin-bottom:0;">
      <div class="card-header"><h4>Importer / Restaurer une sauvegarde complète (.db)</h4></div>
      <form method="POST" action="/import/sauvegarde" enctype="multipart/form-data" style="display:flex; flex-wrap:wrap; gap:10px; align-items:end;">
        <div class="form-field" style="flex:1; min-width:220px;">
          <label>Fichier SQLite (.db) *</label>
          <input type="file" name="fichier_db" accept=".db,.sqlite,.sqlite3" required>
        </div>
        <button type="submit" class="btn btn-secondary">Importer et restaurer la base (.db)</button>
      </form>
    </div>
    """

    # 3. Bibliothèque de documents (PDF, Word, Excel, Images...)
    upload_doc_html = f"""
    <form method="POST" action="/documents/upload" enctype="multipart/form-data">
      <div class="form-grid">
        <div class="form-field">
          <label>Titre du document *</label>
          <input type="text" name="titre" placeholder="Ex: PV Audience Nyandioran, Liste PDF..." required>
        </div>
        <div class="form-field">
          <label>Catégorie</label>
          <select name="categorie">
            <option value="general">Document général</option>
            <option value="liste">Liste électorale</option>
            <option value="audience">Compte-rendu audience</option>
            <option value="alliance">Protocole d'alliance</option>
            <option value="transfert">Dossier transfert</option>
            <option value="non_votant">Dossier non-votant</option>
          </select>
        </div>
        <div class="form-field">
          <label>Fichier (PDF, Image, Word, Excel, CSV...) *</label>
          <input type="file" name="fichier_doc" required>
        </div>
        <div class="form-field"><label>Commune liée (optionnel)</label><select name="commune_id">{c_options}</select></div>
        <div class="form-field"><label>Quartier lié (optionnel)</label><select name="quartier_id">{q_options}</select></div>
        <div class="form-field"><label>Notes</label><input type="text" name="notes" placeholder="Précisions..."></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Importer le document</button></div>
    </form>
    """

    cat_tabs = '<div class="tabs">'
    cats = [("tous", "Tous")] + [(k, v[0]) for k, v in CATEGORIE_LABELS.items()]
    for key, label in cats:
        cls = "active" if selected_cat == key else ""
        cat_tabs += f'<a class="tab-link {cls}" href="/documents?cat={e(key)}">{e(label)}</a>'
    cat_tabs += "</div>"

    doc_rows = ""
    for d in documents:
        cat_label, cat_css = CATEGORIE_LABELS.get(d["categorie"], (d["categorie"], "badge-gray"))
        zone = " — ".join(x for x in (d["commune_nom"], d["quartier_nom"]) if x) or "-"
        doc_rows += f"""
        <tr>
          <td><strong>{e(d['titre'])}</strong><br><span class="muted">{e(d['nom_fichier_original'])}</span></td>
          <td><span class="badge {cat_css}">{e(cat_label)}</span></td>
          <td>{e(zone)}</td>
          <td>{_format_size(d['taille_octets'])}</td>
          <td>{e(d['created_at'])}</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a class="btn btn-sm" href="/documents/{d['id']}/download">Télécharger / Exporter</a>
              <form method="POST" action="/documents/{d['id']}/delete" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not doc_rows:
        doc_rows = '<tr><td colspan="6" class="muted">Aucun document enregistré pour le moment.</td></tr>'

    docs_list_html = f"""
    {cat_tabs}
    {table_toolbar("Filtrer un document...")}
    <div class="table-wrap"><table>
      <thead><tr><th>Document</th><th>Catégorie</th><th>Zone liée</th><th>Taille</th><th>Date</th><th>Actions</th></tr></thead>
      <tbody>{doc_rows}</tbody>
    </table></div>
    """

    body = section_mere(
        "Documents, Imports & Exports",
        "Exportez vos listes vers Excel/CSV, importez des fichiers CSV en masse ou archivez vos pièces (PDF, scans, accords).",
        section_fille("1", "Exporter les listes & sauvegardes", "Téléchargement direct au format CSV (Excel) ou sauvegarde SQLite", export_html)
        + section_fille("2", "Importer une liste (Excel .xlsx / CSV) ou Sauvegarde (.db)", "Ajoutez rapidement des militants, non-votants, transferts, quartiers, lieux ou alliances", import_html)
        + section_fille("3", f"Bibliothèque de Documents ({len(documents)})", "Importer et archiver des PDF, images, Word, Excel ou comptes-rendus", action_drawer("Importer un nouveau document", upload_doc_html) + '<div style="margin-top:14px;">' + docs_list_html + "</div>"),
    )
    return render_layout("Documents & Imports/Exports", "documents", stats, body, msg=msg, err=err)
