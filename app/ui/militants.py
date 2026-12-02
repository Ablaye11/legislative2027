"""Vues des Opérations Électorales : Cartes Non-Votants et Changements de lieu de vote."""

from __future__ import annotations

import sqlite3

from .layout import (
    ICONS,
    action_drawer,
    avatar_person,
    badge_electoral,
    badge_transfert,
    e,
    import_drawer,
    render_layout,
    section_fille,
    section_mere,
    table_toolbar,
)


def render_non_votants_page(
    non_votants: list[sqlite3.Row],
    quartiers: list[sqlite3.Row],
    lieux_vote: list[sqlite3.Row],
    inclure_transformes: bool,
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    q_options = "".join(
        f'<option value="{q["id"]}">{e(q["commune_nom"])} — {e(q["nom"])}</option>' for q in quartiers
    )

    rows = ""
    for nv in non_votants:
        if nv["transforme_en_votant"]:
            action_html = f'<span class="badge badge-green"><span class="badge-dot"></span>Synchronisé le {e(nv["date_validation_votant"] or "-")}</span>'
        else:
            lv_opts = '<option value="">Lieu de vote (optionnel)</option>' + "".join(
                f'<option value="{lv["id"]}">{e(lv["nom"])}</option>'
                for lv in lieux_vote
                if lv["commune_id"] == nv["commune_id"]
            )
            action_html = f"""
            <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
              <form method="POST" action="/non-votants/{nv['id']}/en-cours" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-secondary">Dépôt en cours</button>
              </form>
              <form method="POST" action="/non-votants/{nv['id']}/transformer" style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
                <select name="lieu_vote_id" style="padding:5px 8px; border-radius:8px; border:1px solid var(--border); max-width:170px;">
                  {lv_opts}
                </select>
                <button type="submit" class="btn btn-sm">Transformer en Votant disponible</button>
              </form>
            </div>"""

        rows += f"""
        <tr>
          <td>
            <div class="person-cell">
              {avatar_person(nv['prenom'], nv['nom'])}
              <div><strong>{e(nv['prenom'])} {e(nv['nom'])}</strong><br><span class="muted">{e(nv['telephone'] or '-')}</span></div>
            </div>
          </td>
          <td>{e(nv['numero_cni'] or '-')}</td>
          <td><a href="/quartiers/{nv['quartier_id']}">{e(nv['commune_nom'])} — {e(nv['quartier_nom'])}</a></td>
          <td>{badge_electoral(nv['statut_electoral'])}</td>
          <td>{e(nv['observations'] or '-')}</td>
          <td>{action_html}</td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="6" class="muted">Aucune carte non-votant en attente.</td></tr>'

    toggle_link = (
        '<a class="btn btn-sm btn-secondary" href="/non-votants">Masquer les transformées</a>'
        if inclure_transformes
        else '<a class="btn btn-sm btn-secondary" href="/non-votants?historique=1">Voir l\'historique</a>'
    )

    add_form = f"""
    <form method="POST" action="/non-votants/create">
      <div class="form-grid">
        <div class="form-field"><label>Prénom *</label><input type="text" name="prenom" required></div>
        <div class="form-field"><label>Nom *</label><input type="text" name="nom" required></div>
        <div class="form-field"><label>Téléphone</label><input type="text" name="telephone" placeholder="77 ..."></div>
        <div class="form-field"><label>N° CNI</label><input type="text" name="numero_cni"></div>
        <div class="form-field"><label>Quartier de rattachement *</label><select name="quartier_id" required>{q_options}</select></div>
        <div class="form-field"><label>Observations</label><input type="text" name="observations" placeholder="Ex: CNI valide, attente inscription"></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Enregistrer le non-votant</button></div>
    </form>
    """

    list_html = f"""
    {table_toolbar(
        "Filtrer une personne, CNI ou quartier...",
        export_url="/export/non-votants.csv",
        export_label="Exporter CSV",
        extra_html=f'{toggle_link}<a class="btn btn-sm btn-secondary" href="/documents">{ICONS["folder"]}<span>Importer CSV</span></a>',
    )}
    <div class="table-wrap"><table>
      <thead><tr><th>Personne</th><th>N° CNI</th><th>Quartier</th><th>Statut</th><th>Observations</th><th>Transformation &amp; Synchronisation</th></tr></thead>
      <tbody>{rows}</tbody>
    </table></div>
    """

    body = section_mere(
        "Cartes Non-Votants",
        "Chaque carte transformée en <strong>Votant disponible</strong> se synchronise automatiquement dans la base des militants de son quartier.",
        action_drawer("Ajouter une carte CNI Non-Votant", add_form)
        + import_drawer("Importer une liste de Non-Votants (Excel / CSV)", "non_votants", "/non-votants")
        + section_fille("1", "Suivi progressif & Transformation", "Validez l'inscription pour basculer automatiquement dans les militants votants", list_html),
    )
    return render_layout("Cartes Non-Votants", "non_votants", stats, body, msg=msg, err=err)


def render_transferts_page(
    transferts: list[sqlite3.Row],
    quartiers: list[sqlite3.Row],
    lieux_vote: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    q_options = "".join(
        f'<option value="{q["id"]}">{e(q["commune_nom"])} — {e(q["nom"])}</option>' for q in quartiers
    )
    lv_options = '<option value="">-- À attribuer --</option>' + "".join(
        f'<option value="{lv["id"]}">{e(lv["commune_nom"])} — {e(lv["nom"])}</option>' for lv in lieux_vote
    )

    rows = ""
    for t in transferts:
        if t["statut"] != "valide":
            lv_select = "".join(
                f'<option value="{lv["id"]}" {"selected" if lv["id"]==t["lieu_vote_cible_id"] else ""}>{e(lv["nom"])}</option>'
                for lv in lieux_vote
            )
            actions = f"""
            <form method="POST" action="/transferts/{t['id']}/statut" style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
              <select name="lieu_vote_cible_id" style="padding:5px 8px; border-radius:8px; border:1px solid var(--border); max-width:170px;">
                <option value="">Lieu cible inchangé</option>{lv_select}
              </select>
              <button type="submit" name="statut" value="dossier_depose" class="btn btn-sm btn-secondary">Dossier déposé</button>
              <button type="submit" name="statut" value="valide" class="btn btn-sm">Valider transfert</button>
            </form>"""
        else:
            actions = '<span class="badge badge-green"><span class="badge-dot"></span>Synchronisé dans militants</span>'

        rows += f"""
        <tr>
          <td>
            <div class="person-cell">
              {avatar_person(t['prenom'], t['nom'])}
              <div><strong>{e(t['prenom'])} {e(t['nom'])}</strong><br><span class="muted">{e(t['telephone'] or '-')}</span></div>
            </div>
          </td>
          <td>{e(t['commune_origine'])}<br><span class="muted">{e(t['lieu_vote_origine'] or '')}</span></td>
          <td>{e(t['commune_cible_nom'])} — {e(t['quartier_nom'])}<br><span class="muted">{e(t['lieu_vote_cible_nom'] or 'Lieu à choisir')}</span></td>
          <td>{badge_transfert(t['statut'])}</td>
          <td>{actions}</td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="5" class="muted">Aucun dossier de changement de lieu de vote.</td></tr>'

    add_form = f"""
    <form method="POST" action="/transferts/create">
      <div class="form-grid">
        <div class="form-field"><label>Prénom *</label><input type="text" name="prenom" required></div>
        <div class="form-field"><label>Nom *</label><input type="text" name="nom" required></div>
        <div class="form-field"><label>Téléphone</label><input type="text" name="telephone" placeholder="77 ..."></div>
        <div class="form-field"><label>N° CNI</label><input type="text" name="numero_cni"></div>
        <div class="form-field"><label>Commune d'origine (ex: Pikine, Thiès) *</label><input type="text" name="commune_origine" required></div>
        <div class="form-field"><label>Ancien lieu de vote</label><input type="text" name="lieu_vote_origine"></div>
        <div class="form-field"><label>Quartier de résidence (cible) *</label><select name="quartier_id" required>{q_options}</select></div>
        <div class="form-field"><label>Lieu de vote souhaité</label><select name="lieu_vote_cible_id">{lv_options}</select></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Enregistrer la demande de transfert</button></div>
    </form>
    """

    list_html = f"""
    {table_toolbar(
        "Filtrer par nom, commune d'origine ou quartier...",
        export_url="/export/transferts.csv",
        export_label="Exporter CSV",
        extra_html=f'<a class="btn btn-sm btn-secondary" href="/documents">{ICONS["folder"]}<span>Importer CSV</span></a>',
    )}
    <div class="table-wrap"><table>
      <thead><tr><th>Militant</th><th>Origine actuelle</th><th>Destination cible</th><th>Statut</th><th>Progression &amp; Synchronisation</th></tr></thead>
      <tbody>{rows}</tbody>
    </table></div>
    """

    body = section_mere(
        "Changements de Lieu de Vote",
        "Accompagnement des militants votant actuellement dans d'autres communes (Pikine, Thiès, etc.).",
        action_drawer("Ajouter un militant à transférer", add_form)
        + import_drawer("Importer une liste de transferts (Excel / CSV)", "transferts", "/transferts")
        + section_fille("1", "Suivi des transferts", "La validation synchronise automatiquement le militant en Votant disponible", list_html),
    )
    return render_layout("Changements de Lieu de Vote", "transferts", stats, body, msg=msg, err=err)
