"""Vues territoriales avec tableau de bord analytique, filtres instantanés et exports."""

from __future__ import annotations

import sqlite3

from .layout import (
    ICONS,
    action_drawer,
    avatar_person,
    badge_electoral,
    e,
    import_drawer,
    phone_link,
    render_layout,
    section_fille,
    section_mere,
    table_toolbar,
)


def render_communes_home(
    communes: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
    departements: list[sqlite3.Row] | None = None,
) -> str:
    total_m = max(1, stats["total_militants"])
    pct_votants = round((stats["total_votants"] / total_m) * 100)
    pct_nv = round((stats["total_non_votants"] / total_m) * 100)
    pct_tr = max(0, 100 - pct_votants - pct_nv) if stats["total_transferts_en_cours"] else 0
    if pct_votants + pct_nv + pct_tr > 100:
        pct_tr = max(0, 100 - pct_votants - pct_nv)

    analytics_banner = f"""
    <div class="analytics-banner">
      <div class="analytics-progress">
        <div style="display:flex; justify-content:space-between; align-items:baseline; gap:8px;">
          <strong style="font-size:14px;">Indice de préparation électorale (2027)</strong>
          <span style="font-size:14px; font-weight:700; color:var(--primary);">{pct_votants}% prêts à voter</span>
        </div>
        <div class="progress-track">
          <div class="progress-seg-green" style="width:{pct_votants}%;"></div>
          <div class="progress-seg-red" style="width:{pct_nv}%;"></div>
          <div class="progress-seg-purple" style="width:{pct_tr}%;"></div>
        </div>
        <div class="progress-legend">
          <span class="legend-item"><span class="dot" style="background:#059669;"></span>Votants disponibles ({stats['total_votants']})</span>
          <span class="legend-item"><span class="dot" style="background:#ef4444;"></span>Non-votants à régulariser ({stats['total_non_votants']})</span>
          <span class="legend-item"><span class="dot" style="background:#8b5cf6;"></span>Transferts en cours ({stats['total_transferts_en_cours']})</span>
        </div>
      </div>
    </div>
    """

    cards_html = ""
    for c in communes:
        target_cls = " target" if c["est_cible_principale"] else ""
        badge = '<span class="badge badge-green"><span class="badge-dot"></span>Objectif Mairie 2027</span>' if c["est_cible_principale"] else ""
        cards_html += f"""
        <div class="commune-card{target_cls}">
          <a href="/communes/{c['id']}" style="text-decoration:none; color:inherit; display:block;">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
              <div class="commune-title">{e(c['nom'])}</div>
              {badge}
            </div>
            <div class="muted">Département : {e(c['departement'])}</div>
            <div class="commune-meta">
              <span><strong>{c['nb_sous_communes']}</strong> sous-comité(s)</span>
              <span><strong>{c['nb_quartiers']}</strong> quartier(s)</span>
              <span><strong>{c['nb_lieux_vote']}</strong> lieu(x) de vote</span>
              <span><strong>{c['nb_responsables']}</strong> responsable(s)</span>
              <span><strong>{c['nb_militants']}</strong> militant(s)</span>
            </div>
          </a>
          <div style="display:flex; gap:6px; margin-top:12px; padding-top:10px; border-top:1px solid var(--border);">
            <a class="btn btn-sm btn-secondary" href="/communes/{c['id']}/edit">Modifier</a>
            <form method="POST" action="/communes/{c['id']}/delete" onsubmit="return confirm('Supprimer cette commune et tout son contenu ?');" style="display:inline;">
              <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
            </form>
          </div>
        </div>"""

    dept_cards_html = ""
    for d in (departements or []):
        dept_cards_html += f"""
        <div class="commune-card">
          <a href="/departements/{d['id']}" style="text-decoration:none; color:inherit; display:block;">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
              <div class="commune-title">{e(d['nom'])}</div>
              <span class="badge badge-blue">{e(d['region'])}</span>
            </div>
            <div class="commune-meta">
              <span><strong>{d['nb_communes']}</strong> commune(s)</span>
              <span><strong>{d['nb_quartiers']}</strong> quartier(s)</span>
              <span><strong>{d['nb_militants']}</strong> militant(s)</span>
            </div>
          </a>
          <div style="display:flex; gap:6px; margin-top:12px; padding-top:10px; border-top:1px solid var(--border);">
            <a class="btn btn-sm" href="/departements/{d['id']}">Ouvrir</a>
            <a class="btn btn-sm btn-secondary" href="/departements/{d['id']}/edit">Modifier</a>
            <form method="POST" action="/departements/{d['id']}/delete" onsubmit="return confirm('Supprimer ce département et ses communes ?');" style="display:inline;">
              <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
            </form>
          </div>
        </div>"""

    add_dept_form = """
    <form method="POST" action="/departements/create">
      <div class="form-grid">
        <div class="form-field"><label>Nom du département *</label><input type="text" name="nom" placeholder="Ex: Keur Massar, Pikine..." required></div>
        <div class="form-field"><label>Région</label><input type="text" name="region" value="Dakar"></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Enregistrer le département</button></div>
    </form>
    """

    body = analytics_banner + section_mere(
        "Les Départements",
        "Cliquez sur un département (ex. Keur Massar) pour voir et gérer ses communes.",
        f'<div class="grid-cards">{dept_cards_html}</div>'
        + action_drawer("Ajouter un nouveau Département", add_dept_form),
    )
    return render_layout("Tableau de Bord — Départements", "communes", stats, body, msg=msg, err=err)


def render_departement_detail(
    departement: sqlite3.Row,
    communes: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    cards_html = ""
    for c in communes:
        target_cls = " target" if c["est_cible_principale"] else ""
        badge = '<span class="badge badge-green"><span class="badge-dot"></span>Objectif Mairie 2027</span>' if c["est_cible_principale"] else ""
        cards_html += f"""
        <div class="commune-card{target_cls}">
          <a href="/communes/{c['id']}" style="text-decoration:none; color:inherit; display:block;">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
              <div class="commune-title">{e(c['nom'])}</div>
              {badge}
            </div>
            <div class="muted">Département : {e(departement['nom'])}</div>
            <div class="commune-meta">
              <span><strong>{c['nb_sous_communes']}</strong> sous-comité(s)</span>
              <span><strong>{c['nb_quartiers']}</strong> quartier(s)</span>
              <span><strong>{c['nb_lieux_vote']}</strong> lieu(x) de vote</span>
              <span><strong>{c['nb_responsables']}</strong> responsable(s)</span>
              <span><strong>{c['nb_militants']}</strong> militant(s)</span>
            </div>
          </a>
          <div style="display:flex; gap:6px; margin-top:12px; padding-top:10px; border-top:1px solid var(--border);">
            <a class="btn btn-sm" href="/communes/{c['id']}">Ouvrir</a>
            <a class="btn btn-sm btn-secondary" href="/communes/{c['id']}/edit">Modifier</a>
            <form method="POST" action="/communes/{c['id']}/delete" onsubmit="return confirm('Supprimer cette commune et tout son contenu ?');" style="display:inline;">
              <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
            </form>
          </div>
        </div>"""
    if not cards_html:
        cards_html = '<div class="muted">Aucune commune enregistrée dans ce département.</div>'

    add_commune_form = f"""
    <form method="POST" action="/communes/create">
      <input type="hidden" name="departement_id" value="{departement['id']}">
      <div class="form-grid">
        <div class="form-field">
          <label>Nom de la commune *</label>
          <input type="text" name="nom" placeholder="Ex: Malika, Jaxaay-Parcelles..." required>
        </div>
        <div class="form-field">
          <label>Commune cible principale ?</label>
          <select name="est_cible_principale">
            <option value="0">Non</option>
            <option value="1">Oui (Cible Mairie 2027)</option>
          </select>
        </div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Enregistrer la commune</button></div>
    </form>
    """

    breadcrumb = f'<div class="breadcrumb"><a href="/">Départements</a> <span>›</span> <span><strong>{e(departement["nom"])}</strong></span></div>'
    contenu = (
        f'<div class="grid-cards">{cards_html}</div>'
        + action_drawer(f"Ajouter une Commune dans {departement['nom']}", add_commune_form)
        + import_drawer("Importer des communes (Excel / CSV)", "communes", f"/departements/{departement['id']}", default_commune_id=None)
    )
    body = breadcrumb + section_mere(
        f"Communes de : {departement['nom']}",
        f"Région : {e(departement['region'])} • Cliquez sur une commune pour gérer ses sous-comités, quartiers et lieux de vote.",
        contenu,
    )
    return render_layout(f"Département : {departement['nom']}", "communes", stats, body, msg=msg, err=err)


def render_commune_detail(
    commune: sqlite3.Row,
    sous_communes: list[sqlite3.Row],
    quartiers: list[sqlite3.Row],
    lieux_vote: list[sqlite3.Row],
    stats: dict[str, int],
    selected_sc_id: int | None = None,
    active_tab: str = "quartiers",
    msg: str = "",
    err: str = "",
) -> str:
    sc_options = '<option value="">-- Aucune (directement sous la commune) --</option>'
    for sc in sous_communes:
        sel = " selected" if selected_sc_id == sc["id"] else ""
        sc_options += f'<option value="{sc["id"]}"{sel}>{e(sc["nom"])}</option>'

    # --- 1. Sous-comités ---
    sc_rows = ""
    for sc in sous_communes:
        sc_rows += f"""
        <tr>
          <td><a href="/communes/{commune['id']}?sous_commune_id={sc['id']}#quartiers"><strong>{e(sc['nom'])}</strong></a></td>
          <td>{e(sc['description'] or '-')}</td>
          <td><span class="badge badge-blue">{sc['nb_quartiers']} quartier(s)</span></td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a class="btn btn-sm btn-secondary" href="/communes/{commune['id']}?sous_commune_id={sc['id']}#quartiers">Quartiers</a>
              <a class="btn btn-sm btn-secondary" href="/sous-communes/{sc['id']}/edit">Modifier</a>
              <form method="POST" action="/sous-communes/{sc['id']}/delete" onsubmit="return confirm('Supprimer cette sous-commune ?');" style="display:inline;">
                <input type="hidden" name="commune_id" value="{commune['id']}">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not sc_rows:
        sc_rows = '<tr><td colspan="4" class="muted">Aucun sous-comité enregistré pour le moment.</td></tr>'

    q_sc_checkboxes = "".join(
        f'<label class="checkbox-item"><input type="checkbox" name="quartier_ids" value="{q["id"]}"><span>{e(q["nom"])}</span></label>'
        for q in quartiers
    )

    add_sc_form = f"""
    <form method="POST" action="/communes/{commune['id']}/sous-communes/create">
      <div class="form-grid">
        <div class="form-field"><label>Nom du sous-comité *</label><input type="text" name="nom" placeholder="Ex: Zone Nord, Secteur Est..." required></div>
        <div class="form-field"><label>Description</label><input type="text" name="description" placeholder="Précisions géographiques"></div>
      </div>
      {f'<div class="form-field" style="margin-top:10px;"><label>Quartiers rattachés à ce sous-comité (optionnel)</label><div class="checkbox-group">{q_sc_checkboxes}</div></div>' if q_sc_checkboxes else ''}
      <div style="margin-top:10px;"><button type="submit" class="btn">Ajouter le sous-comité</button></div>
    </form>
    """

    fille_sc_html = f"""
    <div id="sous-communes">
      {table_toolbar("Filtrer les sous-comités...")}
      <div class="table-wrap"><table>
        <thead><tr><th>Sous-comité</th><th>Description</th><th>Quartiers rattachés</th><th>Action</th></tr></thead>
        <tbody>{sc_rows}</tbody>
      </table></div>
      {action_drawer("Ajouter un Sous-comité", add_sc_form)}
      {import_drawer("Importer des sous-comités (Excel / CSV)", "sous_communes", f"/communes/{commune['id']}#sous-communes", default_commune_id=commune['id'])}
    </div>
    """

    # --- 2. Quartiers ---
    filter_sc_html = ""
    if sous_communes:
        links = f'<a class="tab-link {"active" if selected_sc_id is None else ""}" href="/communes/{commune["id"]}#quartiers">Tous ({len(quartiers)})</a>'
        for sc in sous_communes:
            cls = "active" if selected_sc_id == sc["id"] else ""
            links += f' <a class="tab-link {cls}" href="/communes/{commune["id"]}?sous_commune_id={sc["id"]}#quartiers">{e(sc["nom"])}</a>'
        filter_sc_html = f'<div class="tabs">{links}</div>'

    q_rows = ""
    for q in quartiers:
        sc_badge = f'<span class="badge badge-gray">{e(q["sous_commune_nom"])}</span>' if q["sous_commune_nom"] else '<span class="muted">Direct</span>'
        q_rows += f"""
        <tr>
          <td><a href="/quartiers/{q['id']}"><strong>{e(q['nom'])}</strong></a></td>
          <td>{sc_badge}</td>
          <td><span class="badge badge-blue">{q['nb_responsables']} responsable(s)</span></td>
          <td><span class="badge badge-green">{q['nb_votants']} votant(s)</span> / {q['nb_militants']} total</td>
          <td>{q['nb_lieux_vote']} lieu(x)</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a class="btn btn-sm" href="/quartiers/{q['id']}">Ouvrir</a>
              <a class="btn btn-sm btn-secondary" href="/quartiers/{q['id']}/edit">Modifier</a>
              <form method="POST" action="/quartiers/{q['id']}/delete" onsubmit="return confirm('Supprimer ce quartier ?');" style="display:inline;">
                <input type="hidden" name="commune_id" value="{commune['id']}">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not q_rows:
        q_rows = '<tr><td colspan="6" class="muted">Aucun quartier trouvé.</td></tr>'

    lv_checkboxes = "".join(
        f'<label class="checkbox-item"><input type="checkbox" name="lieu_vote_ids" value="{lv["id"]}"><span>{e(lv["nom"])}</span></label>'
        for lv in lieux_vote
    )

    add_quartier_form = f"""
    <form method="POST" action="/communes/{commune['id']}/quartiers/create">
      <div class="form-grid">
        <div class="form-field"><label>Nom du quartier *</label><input type="text" name="nom" placeholder="Ex: Nyandioran, Darou Salam..." required></div>
        <div class="form-field"><label>Sous-comité (optionnel)</label><select name="sous_commune_id">{sc_options}</select></div>
        <div class="form-field"><label>Population estimée</label><input type="number" name="population_estimee" min="0" placeholder="Ex: 15000"></div>
      </div>
      {f'<div class="form-field" style="margin-top:10px;"><label>Lieux de vote associés (optionnel)</label><div class="checkbox-group">{lv_checkboxes}</div></div>' if lv_checkboxes else ''}
      <div style="margin-top:10px;"><button type="submit" class="btn">Ajouter le quartier</button></div>
    </form>
    """

    fille_quartiers_html = f"""
    <div id="quartiers">
      {filter_sc_html}
      {table_toolbar("Filtrer un quartier...", export_url=f"/export/quartiers.csv?commune_id={commune['id']}", export_label="Quartiers CSV")}
      <div class="table-wrap"><table>
        <thead><tr><th>Quartier</th><th>Sous-comité</th><th>Responsables</th><th>Militants</th><th>Lieux de vote</th><th>Action</th></tr></thead>
        <tbody>{q_rows}</tbody>
      </table></div>
      {action_drawer(f"Ajouter un Quartier dans {commune['nom']}", add_quartier_form)}
      {import_drawer("Importer des quartiers (Excel / CSV)", "quartiers", f"/communes/{commune['id']}#quartiers", default_commune_id=commune['id'])}
    </div>
    """

    # --- 3. Lieux de vote ---
    lv_rows = ""
    for lv in lieux_vote:
        lv_rows += f"""
        <tr>
          <td><a href="/lieux-de-vote/{lv['id']}"><strong>{e(lv['nom'])}</strong></a></td>
          <td>{e(lv['adresse'] or '-')}</td>
          <td>{lv['nombre_bureaux']}</td>
          <td><span class="badge badge-purple">{lv['nb_quartiers']} quartier(s)</span></td>
          <td>{lv['nb_militants']} militant(s)</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a class="btn btn-sm" href="/lieux-de-vote/{lv['id']}">Quartiers</a>
              <a class="btn btn-sm btn-secondary" href="/lieux-de-vote/{lv['id']}/edit">Modifier</a>
              <form method="POST" action="/lieux-de-vote/{lv['id']}/delete" onsubmit="return confirm('Supprimer ce lieu de vote ?');" style="display:inline;">
                <input type="hidden" name="commune_id" value="{commune['id']}">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not lv_rows:
        lv_rows = '<tr><td colspan="6" class="muted">Aucun lieu de vote enregistré.</td></tr>'

    q_checkboxes = "".join(
        f'<label class="checkbox-item"><input type="checkbox" name="quartier_ids" value="{q["id"]}"><span>{e(q["nom"])}</span></label>'
        for q in quartiers
    )

    add_lieu_form = f"""
    <form method="POST" action="/communes/{commune['id']}/lieux/create">
      <div class="form-grid">
        <div class="form-field"><label>Nom du lieu de vote *</label><input type="text" name="nom" placeholder="Ex: École Élémentaire..." required></div>
        <div class="form-field"><label>Adresse</label><input type="text" name="adresse" placeholder="Rue / Repère"></div>
        <div class="form-field"><label>Nombre de bureaux</label><input type="number" name="nombre_bureaux" value="1" min="1"></div>
      </div>
      {f'<div class="form-field" style="margin-top:10px;"><label>Quartiers qui votent dans ce lieu</label><div class="checkbox-group">{q_checkboxes}</div></div>' if q_checkboxes else ''}
      <div style="margin-top:10px;"><button type="submit" class="btn">Ajouter le lieu de vote</button></div>
    </form>
    """

    fille_lieux_html = f"""
    <div id="lieux-vote">
      {table_toolbar("Filtrer un lieu de vote...", export_url="/export/lieux-vote.csv", export_label="Lieux de vote CSV")}
      <div class="table-wrap"><table>
        <thead><tr><th>Lieu de vote</th><th>Adresse</th><th>Bureaux</th><th>Quartiers rattachés</th><th>Militants</th><th>Action</th></tr></thead>
        <tbody>{lv_rows}</tbody>
      </table></div>
      {action_drawer("Ajouter un Lieu de vote", add_lieu_form)}
      {import_drawer("Importer des lieux de vote (Excel / CSV)", "lieux_de_vote", f"/communes/{commune['id']}#lieux-vote", default_commune_id=commune['id'])}
    </div>
    """

    quick_nav = f"""
    <div class="tabs">
      <a class="tab-link {'active' if active_tab=='sous_communes' else ''}" href="#sous-communes">1. Sous-comités ({len(sous_communes)})</a>
      <a class="tab-link {'active' if active_tab=='quartiers' else ''}" href="#quartiers">2. Quartiers ({len(quartiers)})</a>
      <a class="tab-link {'active' if active_tab=='lieux' else ''}" href="#lieux-vote">3. Lieux de vote ({len(lieux_vote)})</a>
      <a class="btn btn-sm btn-secondary" href="/export/militants.csv?commune_id={commune['id']}">{ICONS['download']}<span>Exporter militants (CSV)</span></a>
      <a class="btn btn-sm btn-secondary" href="/export/militants.csv?commune_id={commune['id']}">{ICONS['download']}<span>Exporter militants (CSV)</span></a>
    </div>
    """

    sections = (
        quick_nav
        + section_fille("1", "Sous-comités", f"Subdivisions internes de {commune['nom']}", fille_sc_html)
        + section_fille("2", "Quartiers", "Cliquez sur un quartier (ex. Nyandioran) pour gérer ses responsables et militants", fille_quartiers_html)
        + section_fille("3", "Lieux de vote", "Cliquez sur un lieu de vote pour voir tous les quartiers qui y votent", fille_lieux_html)
    )

    breadcrumb = f"""
    <div class="breadcrumb">
      <a href="/">Communes</a> <span>›</span>
      <span><strong>{e(commune['nom'])}</strong></span>
    </div>
    """

    body = breadcrumb + section_mere(
        f"Commune : {commune['nom']}",
        f"Département : {e(commune['departement'])}",
        sections,
    )
    return render_layout(f"Commune : {commune['nom']}", "communes", stats, body, msg=msg, err=err)


def render_quartier_detail(
    quartier: sqlite3.Row,
    responsables: list[sqlite3.Row],
    militants: list[sqlite3.Row],
    lieux_rattaches: list[sqlite3.Row],
    lieux_commune: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    lv_links_html = "".join(
        f'<a class="badge badge-purple" style="text-decoration:none; margin-right:6px;" href="/lieux-de-vote/{lv["id"]}">{e(lv["nom"])}</a>'
        for lv in lieux_rattaches
    ) or '<span class="muted">Aucun lieu de vote encore rattaché</span>'

    lv_options = '<option value="">-- Non précisé --</option>' + "".join(
        f'<option value="{lv["id"]}">{e(lv["nom"])}</option>' for lv in lieux_commune
    )

    resp_rows = ""
    for r in responsables:
        coord_tag = ' <span class="badge badge-blue">Coordinateur</span>' if r["est_coordinateur"] else ""
        resp_rows += f"""
        <tr>
          <td><div class="person-cell">{avatar_person(r['prenom'], r['nom'])}<div><strong>{e(r['prenom'])} {e(r['nom'])}</strong>{coord_tag}</div></div></td>
          <td>{e(r['fonction'] or 'Responsable')}</td>
          <td>{e(r['telephone'] or '-')}</td>
          <td>{e(r['lieu_vote_nom'] or '-')}</td>
          <td>{badge_electoral(r['statut_electoral'])}</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a class="btn btn-sm btn-secondary" href="/militants/{r['id']}/edit">Modifier</a>
              <form method="POST" action="/militants/{r['id']}/delete" onsubmit="return confirm('Supprimer ce responsable ?');" style="display:inline;">
                <input type="hidden" name="quartier_id" value="{quartier['id']}">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not resp_rows:
        resp_rows = '<tr><td colspan="6" class="muted">Aucun responsable enregistré pour ce quartier.</td></tr>'

    mil_rows = ""
    for m in militants:
        role_tag = ' <span class="badge badge-blue">Responsable</span>' if m["est_responsable"] else ""
        promote_btn = ""
        if not m["est_responsable"]:
            promote_btn = f"""
            <form method="POST" action="/militants/{m['id']}/promouvoir" style="display:inline;">
              <input type="hidden" name="quartier_id" value="{quartier['id']}">
              <button type="submit" class="btn btn-sm btn-secondary">Nommer responsable</button>
            </form>"""
        mil_rows += f"""
        <tr>
          <td><div class="person-cell">{avatar_person(m['prenom'], m['nom'])}<div><strong>{e(m['prenom'])} {e(m['nom'])}</strong>{role_tag}</div></div></td>
          <td>{phone_link(m['telephone'])}</td>
          <td>{e(m['numero_cni'] or '-')}</td>
          <td>{e(m['lieu_vote_nom'] or '-')}</td>
          <td>{badge_electoral(m['statut_electoral'])}</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              {promote_btn}
              <a class="btn btn-sm btn-secondary" href="/militants/{m['id']}/edit">Modifier</a>
              <form method="POST" action="/militants/{m['id']}/delete" onsubmit="return confirm('Supprimer ce militant ?');" style="display:inline;">
                <input type="hidden" name="quartier_id" value="{quartier['id']}">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not mil_rows:
        mil_rows = '<tr><td colspan="6" class="muted">Aucun militant enregistré dans ce quartier.</td></tr>'

    fille_lieux = f'<div>Lieux de vote où votent les habitants de ce quartier : {lv_links_html}</div>'

    add_resp_form = f"""
    <form method="POST" action="/quartiers/{quartier['id']}/militants/create">
      <input type="hidden" name="est_responsable" value="1">
      <div class="form-grid">
        <div class="form-field"><label>Prénom *</label><input type="text" name="prenom" required></div>
        <div class="form-field"><label>Nom *</label><input type="text" name="nom" required></div>
        <div class="form-field"><label>Téléphone</label><input type="text" name="telephone" placeholder="77 ..."></div>
        <div class="form-field"><label>Fonction / Poste</label><input type="text" name="fonction" placeholder="Ex: Responsable jeunes..."></div>
        <div class="form-field"><label>Coordinateur ?</label><select name="est_coordinateur"><option value="0">Non</option><option value="1">Oui</option></select></div>
        <div class="form-field"><label>Lieu de vote</label><select name="lieu_vote_id">{lv_options}</select></div>
      </div>
      <div style="margin-top:10px;"><button type="submit" class="btn">Ajouter le responsable</button></div>
    </form>
    """

    fille_responsables = f"""
    {table_toolbar("Filtrer un responsable...")}
    <div class="table-wrap">
      <table>
        <thead><tr><th>Nom</th><th>Fonction</th><th>Téléphone</th><th>Lieu de vote</th><th>Statut</th><th>Actions</th></tr></thead>
        <tbody>{resp_rows}</tbody>
      </table>
    </div>
    {action_drawer("Ajouter un Responsable", add_resp_form)}
    """

    add_militant_form = f"""
    <form method="POST" action="/quartiers/{quartier['id']}/militants/create">
      <input type="hidden" name="est_responsable" value="0">
      <div class="form-grid">
        <div class="form-field"><label>Prénom *</label><input type="text" name="prenom" required></div>
        <div class="form-field"><label>Nom *</label><input type="text" name="nom" required></div>
        <div class="form-field"><label>Téléphone</label><input type="text" name="telephone" placeholder="77 ..."></div>
        <div class="form-field"><label>N° CNI</label><input type="text" name="numero_cni"></div>
        <div class="form-field">
          <label>Statut électoral</label>
          <select name="statut_electoral">
            <option value="votant_disponible">Votant disponible</option>
            <option value="non_votant">Carte non-votant (ajout auto au suivi)</option>
            <option value="a_transferer">À transférer d'une autre commune</option>
          </select>
        </div>
        <div class="form-field"><label>Lieu de vote</label><select name="lieu_vote_id">{lv_options}</select></div>
      </div>
      <div style="margin-top:10px;"><button type="submit" class="btn">Ajouter le militant</button></div>
    </form>
    """

    fille_militants = f"""
    {table_toolbar(
        "Filtrer un militant (nom, téléphone, CNI)...",
        export_url=f"/export/militants.csv?quartier_id={quartier['id']}",
        export_label="Exporter la liste (CSV)",
        extra_html=f'<a class="btn btn-sm btn-secondary" href="/documents">{ICONS["folder"]}<span>Importer CSV</span></a>',
    )}
    {table_toolbar(
        "Filtrer un militant (nom, téléphone, CNI)...",
        export_url=f"/export/militants.csv?quartier_id={quartier['id']}",
        export_label="Exporter la liste (CSV)",
        extra_html=f'<a class="btn btn-sm btn-secondary" href="/documents">{ICONS["folder"]}<span>Importer CSV</span></a>',
    )}
    <div class="table-wrap"><table>
      <thead><tr><th>Nom</th><th>Téléphone</th><th>N° CNI</th><th>Lieu de vote</th><th>Statut électoral</th><th>Action</th></tr></thead>
      <tbody>{mil_rows}</tbody>
    </table></div>
    {action_drawer(f"Ajouter un Militant dans {quartier['nom']}", add_militant_form)}
    {import_drawer(f"Importer une liste de militants dans {quartier['nom']} (Excel / CSV)", "militants", f"/quartiers/{quartier['id']}", default_quartier_id=quartier['id'])}
    """

    sc_info = f" • Sous-comité : <strong>{e(quartier['sous_commune_nom'])}</strong>" if quartier["sous_commune_nom"] else ""
    breadcrumb = f"""
    <div class="breadcrumb">
      <a href="/">Communes</a> <span>›</span>
      <a href="/communes/{quartier['commune_id']}#quartiers">{e(quartier['commune_nom'])}</a> <span>›</span>
      <span><strong>Quartier {e(quartier['nom'])}</strong></span>
    </div>
    """

    contenu_mere = (
        section_fille("1", "Lieux de vote rattachés", "Centres de vote associés à ce quartier", fille_lieux)
        + section_fille("2", f"Responsables ({len(responsables)})", "Équipe dirigeante et coordinateurs du quartier", fille_responsables)
        + section_fille("3", f"Militants ({len(militants)})", "Inclut automatiquement les cartes non-votantes transformées en Votant disponible", fille_militants)
    )

    body = breadcrumb + section_mere(
        f"Quartier : {quartier['nom']}",
        f"Commune : <strong>{e(quartier['commune_nom'])}</strong>{sc_info}",
        contenu_mere,
    )
    return render_layout(f"Quartier : {quartier['nom']}", "communes", stats, body, msg=msg, err=err)


def render_lieu_vote_detail(
    lieu: sqlite3.Row,
    quartiers_lies: list[sqlite3.Row],
    tous_quartiers_commune: list[sqlite3.Row],
    militants: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    lies_ids = {q["id"] for q in quartiers_lies}
    q_rows = ""
    for q in quartiers_lies:
        q_rows += f"""
        <tr>
          <td><a href="/quartiers/{q['id']}"><strong>{e(q['nom'])}</strong></a></td>
          <td>{e(q['sous_commune_nom'] or '-')}</td>
          <td><span class="badge badge-green">{q['nb_votants']} votant(s)</span></td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a class="btn btn-sm btn-secondary" href="/quartiers/{q['id']}">Voir quartier</a>
              <form method="POST" action="/lieux-de-vote/{lieu['id']}/unlink-quartier" style="display:inline;">
                <input type="hidden" name="quartier_id" value="{q['id']}">
                <button type="submit" class="btn btn-sm btn-danger">Retirer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not q_rows:
        q_rows = '<tr><td colspan="4" class="muted">Aucun quartier rattaché à ce lieu de vote.</td></tr>'

    dispo_options = "".join(
        f'<option value="{q["id"]}">{e(q["nom"])}</option>'
        for q in tous_quartiers_commune
        if q["id"] not in lies_ids
    )
    link_form = ""
    if dispo_options:
        link_form = action_drawer(
            "Rattacher un quartier qui vote ici",
            f"""
            <form method="POST" action="/lieux-de-vote/{lieu['id']}/link-quartier" style="display:flex; flex-wrap:wrap; gap:10px; align-items:end;">
              <div class="form-field" style="flex:1; min-width:220px;"><label>Choisir le quartier</label><select name="quartier_id" required>{dispo_options}</select></div>
              <button type="submit" class="btn">Rattacher le quartier</button>
            </form>""",
        )

    m_rows = "".join(
        f'<tr><td><div class="person-cell">{avatar_person(m["prenom"], m["nom"])}<strong>{e(m["prenom"])} {e(m["nom"])}</strong></div></td>'
        f'<td>{e(m["quartier_nom"])}</td><td>{e(m["telephone"] or "-")}</td><td>{badge_electoral(m["statut_electoral"])}</td></tr>'
        for m in militants
    ) or '<tr><td colspan="4" class="muted">Aucun militant affecté directement à ce lieu de vote.</td></tr>'

    fille_quartiers = f"""
    {table_toolbar("Filtrer les quartiers rattachés...")}
    <div class="table-wrap"><table>
      <thead><tr><th>Quartier</th><th>Sous-comité</th><th>Votants disponibles</th><th>Actions</th></tr></thead>
      <tbody>{q_rows}</tbody>
    </table></div>
    {link_form}
    """

    fille_militants = f"""
    {table_toolbar("Filtrer les militants du lieu de vote...")}
    <div class="table-wrap"><table>
      <thead><tr><th>Nom</th><th>Quartier</th><th>Téléphone</th><th>Statut</th></tr></thead>
      <tbody>{m_rows}</tbody>
    </table></div>
    """

    breadcrumb = f"""
    <div class="breadcrumb">
      <a href="/">Communes</a> <span>›</span>
      <a href="/communes/{lieu['commune_id']}#lieux-vote">{e(lieu['commune_nom'])}</a> <span>›</span>
      <span><strong>{e(lieu['nom'])}</strong></span>
    </div>
    """

    body = breadcrumb + section_mere(
        f"Lieu de vote : {lieu['nom']}",
        f"Adresse : {e(lieu['adresse'] or 'Non précisée')} • Nombre de bureaux : <strong>{lieu['nombre_bureaux']}</strong>",
        section_fille("1", f"Quartiers qui votent ici ({len(quartiers_lies)})", "Liste des quartiers rattachés à ce centre de vote", fille_quartiers)
        + section_fille("2", f"Militants affectés ({len(militants)})", "Militants enregistrés sur ce lieu de vote", fille_militants),
    )
    return render_layout(f"Lieu de vote : {lieu['nom']}", "communes", stats, body, msg=msg, err=err)
