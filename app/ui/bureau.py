"""Vues Bureau & Partenaires : Audiences, Alliances et Recherche Globale."""

from __future__ import annotations

import sqlite3

from .layout import (
    action_drawer,
    avatar_person,
    badge_alliance,
    badge_electoral,
    e,
    import_drawer,
    phone_link,
    render_layout,
    section_fille,
    section_mere,
    table_toolbar,
)


def render_audiences_page(
    audiences: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    rows = ""
    for a in audiences:
        rows += f"""
        <tr>
          <td>{e(a['date_audience'])}</td>
          <td><a href="/audiences/{a['id']}"><strong>{e(a['objet'])}</strong></a></td>
          <td>{e(a['lieu'])}</td>
          <td><span class="badge badge-blue"><span class="badge-dot"></span>{a['nb_participants']} participant(s)</span></td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a class="btn btn-sm" href="/audiences/{a['id']}">Participants</a>
              <a class="btn btn-sm btn-secondary" href="/audiences/{a['id']}/edit">Modifier</a>
              <form method="POST" action="/audiences/{a['id']}/delete" onsubmit="return confirm('Supprimer cette audience ?');" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="5" class="muted">Aucune audience enregistrée.</td></tr>'

    add_form = """
    <form method="POST" action="/audiences/create">
      <div class="form-grid">
        <div class="form-field"><label>Objet de l'audience *</label><input type="text" name="objet" placeholder="Ex: Rencontre coordinateurs Nyandioran..." required></div>
        <div class="form-field"><label>Date et heure</label><input type="datetime-local" name="date_audience"></div>
        <div class="form-field"><label>Lieu</label><input type="text" name="lieu" value="Bureau You Immo"></div>
      </div>
      <div class="form-grid" style="margin-top:10px;">
        <div class="form-field"><label>Compte-rendu</label><textarea name="compte_rendu" rows="2"></textarea></div>
        <div class="form-field"><label>Décisions &amp; actions à suivre</label><textarea name="decisions_actions" rows="2"></textarea></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Enregistrer l'audience</button></div>
    </form>
    """

    list_html = f"""
    {table_toolbar("Filtrer une audience...", export_url="/export/audiences.csv", export_label="Exporter CSV")}
    {table_toolbar("Filtrer une audience...", export_url="/export/audiences.csv", export_label="Exporter CSV")}
    <div class="table-wrap"><table>
      <thead><tr><th>Date</th><th>Objet</th><th>Lieu</th><th>Participants</th><th>Action</th></tr></thead>
      <tbody>{rows}</tbody>
    </table></div>
    """

    body = section_mere(
        "Audiences au Bureau",
        "Enregistrez les audiences de You Immo et associez coordinateurs, responsables, militants et alliances.",
        action_drawer("Enregistrer une nouvelle Audience", add_form)
        + import_drawer("Importer des audiences (Excel / CSV)", "audiences", "/audiences")
        + section_fille("1", "Historique des Audiences", "Cliquez sur une audience pour voir ou ajouter ses participants", list_html),
    )
    return render_layout("Audiences au Bureau", "audiences", stats, body, msg=msg, err=err)


def render_audience_detail(
    audience: sqlite3.Row,
    participants: list[sqlite3.Row],
    militants: list[sqlite3.Row],
    alliances: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    p_rows = ""
    suivant_trouve = False
    for idx, p in enumerate(participants, start=1):
        if p["militant_id"]:
            identite = f"{p['militant_prenom']} {p['militant_nom']}"
            adresse = p["militant_quartier"] or "-"
            tel = p["militant_tel"]
        elif p["alliance_id"]:
            identite = f"{p['alliance_org']} ({p['alliance_leader']})"
            adresse = "Alliance"
            tel = p["alliance_tel"]
        else:
            identite = f"{p['prenom_libre'] or ''} {p['nom_libre'] or ''}".strip() or "-"
            adresse = p["adresse_libre"] or "-"
            tel = p["telephone_libre"]

        est_passe = bool(p["est_passe"]) if "est_passe" in p.keys() else False
        if est_passe:
            statut_badge = '<span class="badge badge-green"><span class="badge-dot"></span>Passé</span>'
            btn_label = "Décocher"
            btn_cls = "btn btn-sm btn-secondary"
            row_style = 'style="opacity:0.7;"'
        else:
            if not suivant_trouve:
                suivant_trouve = True
                statut_badge = '<span class="badge badge-purple"><span class="badge-dot"></span>Suivant</span>'
                row_style = 'style="background:#FFF0ED;"'
            else:
                statut_badge = '<span class="badge badge-amber"><span class="badge-dot"></span>En attente</span>'
                row_style = ""
            btn_label = "✓ Cocher (Passé)"
            btn_cls = "btn btn-sm"

        p_rows += f"""
        <tr {row_style}>
          <td><strong>N° {idx}</strong></td>
          <td><strong>{e(identite)}</strong></td>
          <td>{e(adresse)}</td>
          <td>{phone_link(tel)}</td>
          <td>
            <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
              {statut_badge}
              <form method="POST" action="/audiences/{audience['id']}/participants/{p['id']}/toggle-passe" style="display:inline;">
                <button type="submit" class="{btn_cls}">{btn_label}</button>
              </form>
              <a class="btn btn-sm btn-secondary" href="/audiences/{audience['id']}/participants/{p['id']}/edit">Modifier</a>
              <form method="POST" action="/audiences/{audience['id']}/participants/{p['id']}/delete" onsubmit="return confirm('Supprimer ce participant ?');" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not p_rows:
        p_rows = '<tr><td colspan="5" class="muted">Aucun participant enregistré pour cette audience.</td></tr>'

    add_participant_form = f"""
    <form method="POST" action="/audiences/{audience['id']}/participants/add">
      <input type="hidden" name="type_participant" value="autre">
      <div class="form-grid">
        <div class="form-field"><label>Prénom *</label><input type="text" name="prenom_libre" placeholder="Prénom" required></div>
        <div class="form-field"><label>Nom *</label><input type="text" name="nom_libre" placeholder="Nom" required></div>
        <div class="form-field"><label>Adresse</label><input type="text" name="adresse_libre" placeholder="Quartier / Adresse"></div>
        <div class="form-field"><label>Téléphone</label><input type="text" name="telephone_libre" placeholder="77 ..."></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Ajouter à la liste</button></div>
    </form>
    """

    list_participants = f"""
    {table_toolbar("Filtrer un participant...")}
    <div class="table-wrap"><table>
      <thead><tr><th>N°</th><th>Prénom &amp; Nom</th><th>Adresse</th><th>Téléphone</th><th>Passage</th></tr></thead>
      <tbody>{p_rows}</tbody>
    </table></div>
    """

    breadcrumb = f"""
    <div class="breadcrumb">
      <a href="/audiences">Audiences</a> <span>›</span>
      <span><strong>{e(audience['objet'])}</strong></span>
    </div>
    """

    details_card = f"""
    <div class="card">
      <div><strong>Date :</strong> {e(audience['date_audience'])} • <strong>Lieu :</strong> {e(audience['lieu'])}</div>
      <div style="margin-top:8px;"><strong>Compte-rendu :</strong> {e(audience['compte_rendu'] or 'Non renseigné')}</div>
      <div style="margin-top:6px;"><strong>Décisions :</strong> {e(audience['decisions_actions'] or 'Non renseigné')}</div>
    </div>
    """

    body = breadcrumb + section_mere(
        f"Audience : {audience['objet']}",
        "Compte-rendu de l'audience et liste des participants reçus",
        details_card
        + action_drawer("Ajouter un participant à cette audience", add_participant_form, open_by_default=True)
        + section_fille("1", f"Participants reçus ({len(participants)})", "Coordinateurs, responsables, militants ou alliances présents", list_participants),
    )
    return render_layout(f"Audience : {audience['objet']}", "audiences", stats, body, msg=msg, err=err)


def render_alliances_page(
    alliances: list[sqlite3.Row],
    communes: list[sqlite3.Row],
    quartiers: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    c_options = '<option value="">-- Toutes / Non précisée --</option>' + "".join(
        f'<option value="{c["id"]}">{e(c["nom"])}</option>' for c in communes
    )
    q_options = '<option value="">-- Non précisé --</option>' + "".join(
        f'<option value="{q["id"]}">{e(q["commune_nom"])} — {e(q["nom"])}</option>' for q in quartiers
    )

    rows = ""
    for al in alliances:
        rows += f"""
        <tr>
          <td><strong>{e(al['nom_organisation'])}</strong></td>
          <td><div class="person-cell">{avatar_person(al['leader_nom'], '')}<span>{e(al['leader_nom'])}</span></div></td>
          <td>{phone_link(al['telephone'])}</td>
          <td>{e(al['commune_nom'] or '-')}{(' / ' + e(al['quartier_nom'])) if al['quartier_nom'] else ''}</td>
          <td>{e(al['poids_electoral_estime'] or '-')}</td>
          <td>{badge_alliance(al['statut'])}</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
              <form method="POST" action="/alliances/{al['id']}/statut" style="display:flex; gap:4px;">
                <select name="statut" style="padding:5px 8px; border-radius:8px; border:1px solid var(--border);">
                  <option value="en_discussion" {'selected' if al['statut']=='en_discussion' else ''}>En discussion</option>
                  <option value="confirmee" {'selected' if al['statut']=='confirmee' else ''}>Confirmée</option>
                  <option value="inactive" {'selected' if al['statut']=='inactive' else ''}>Inactive</option>
                </select>
                <button type="submit" class="btn btn-sm btn-secondary">OK</button>
              </form>
              <a class="btn btn-sm btn-secondary" href="/alliances/{al['id']}/edit">Modifier</a>
              <form method="POST" action="/alliances/{al['id']}/delete" onsubmit="return confirm('Supprimer cette alliance ?');" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="7" class="muted">Aucune alliance enregistrée.</td></tr>'

    add_form = f"""
    <form method="POST" action="/alliances/create">
      <div class="form-grid">
        <div class="form-field"><label>Nom du parti / mouvement *</label><input type="text" name="nom_organisation" required></div>
        <div class="form-field"><label>Leader / Représentant *</label><input type="text" name="leader_nom" required></div>
        <div class="form-field"><label>Téléphone</label><input type="text" name="telephone" placeholder="77 ..."></div>
        <div class="form-field"><label>Commune d'influence</label><select name="commune_id">{c_options}</select></div>
        <div class="form-field"><label>Quartier principal</label><select name="quartier_id">{q_options}</select></div>
        <div class="form-field"><label>Poids électoral estimé</label><input type="number" name="poids_electoral_estime" min="0" placeholder="Ex: 300"></div>
        <div class="form-field">
          <label>Statut</label>
          <select name="statut">
            <option value="en_discussion">En discussion</option>
            <option value="confirmee">Confirmée</option>
            <option value="inactive">Inactive</option>
          </select>
        </div>
        <div class="form-field"><label>Notes / Accords</label><input type="text" name="notes"></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Enregistrer l'alliance</button></div>
    </form>
    """

    list_html = f"""
    {table_toolbar("Filtrer une alliance ou un leader...", export_url="/export/alliances.csv", export_label="Exporter CSV")}
    {table_toolbar("Filtrer une alliance ou un leader...", export_url="/export/alliances.csv", export_label="Exporter CSV")}
    <div class="table-wrap"><table>
      <thead><tr><th>Organisation</th><th>Leader</th><th>Téléphone</th><th>Zone</th><th>Poids estimé</th><th>Statut</th><th>Changer statut</th></tr></thead>
      <tbody>{rows}</tbody>
    </table></div>
    """

    body = section_mere(
        "Alliances Politiques",
        "Mouvements, partis et leaders locaux souhaitant faire alliance avec You Immo pour 2027.",
        action_drawer("Ajouter une Alliance", add_form)
        + import_drawer("Importer des alliances (Excel / CSV)", "alliances", "/alliances")
        + section_fille("1", "Liste des Alliances", "Suivi des accords et du poids électoral estimé", list_html),
    )
    return render_layout("Alliances Politiques", "alliances", stats, body, msg=msg, err=err)


def render_search_page(
    query: str,
    results: dict[str, list[sqlite3.Row]] | None,
    stats: dict[str, int],
) -> str:
    if not query or results is None:
        body = section_mere(
            "Recherche Globale",
            "Saisissez un prénom, nom, téléphone, numéro CNI, quartier ou lieu de vote dans la barre de recherche ci-dessus.",
            "",
        )
        return render_layout("Recherche Globale", "recherche", stats, body)

    m_rows = "".join(
        f'<tr><td><a href="/quartiers/{m["quartier_id"]}"><strong>{e(m["prenom"])} {e(m["nom"])}</strong></a></td>'
        f'<td>{e(m["commune_nom"])} — {e(m["quartier_nom"])}</td><td>{e(m["telephone"] or "-")}</td>'
        f'<td>{badge_electoral(m["statut_electoral"])}</td></tr>'
        for m in results["militants"]
    ) or '<tr><td colspan="4" class="muted">Aucun résultat.</td></tr>'

    q_rows = "".join(
        f'<tr><td><a href="/quartiers/{q["id"]}"><strong>{e(q["nom"])}</strong></a></td>'
        f'<td>{e(q["commune_nom"])}</td><td>{e(q["sous_commune_nom"] or "-")}</td></tr>'
        for q in results["quartiers"]
    ) or '<tr><td colspan="3" class="muted">Aucun résultat.</td></tr>'

    l_rows = "".join(
        f'<tr><td><a href="/lieux-de-vote/{l["id"]}"><strong>{e(l["nom"])}</strong></a></td>'
        f'<td>{e(l["commune_nom"])}</td><td>{e(l["adresse"] or "-")}</td></tr>'
        for l in results["lieux"]
    ) or '<tr><td colspan="3" class="muted">Aucun résultat.</td></tr>'

    a_rows = "".join(
        f'<tr><td><strong>{e(a["nom_organisation"])}</strong></td><td>{e(a["leader_nom"])}</td>'
        f'<td>{badge_alliance(a["statut"])}</td></tr>'
        for a in results["alliances"]
    ) or '<tr><td colspan="3" class="muted">Aucun résultat.</td></tr>'

    body = section_mere(
        f"Résultats pour « {query} »",
        "Recherche transversale dans toutes les sections de la base",
        section_fille("1", f"Militants & Responsables ({len(results['militants'])})", "Correspondances par nom, téléphone ou CNI",
                      f"<div class=\"table-wrap\"><table><thead><tr><th>Nom</th><th>Quartier</th><th>Téléphone</th><th>Statut</th></tr></thead><tbody>{m_rows}</tbody></table></div>")
        + section_fille("2", f"Quartiers ({len(results['quartiers'])})", "Quartiers correspondants",
                        f"<div class=\"table-wrap\"><table><thead><tr><th>Quartier</th><th>Commune</th><th>Sous-commune</th></tr></thead><tbody>{q_rows}</tbody></table></div>")
        + section_fille("3", f"Lieux de vote ({len(results['lieux'])})", "Centres de vote correspondants",
                        f"<div class=\"table-wrap\"><table><thead><tr><th>Lieu de vote</th><th>Commune</th><th>Adresse</th></tr></thead><tbody>{l_rows}</tbody></table></div>")
        + section_fille("4", f"Alliances ({len(results['alliances'])})", "Partenaires correspondants",
                        f"<div class=\"table-wrap\"><table><thead><tr><th>Organisation</th><th>Leader</th><th>Statut</th></tr></thead><tbody>{a_rows}</tbody></table></div>"),
    )
    return render_layout(f"Recherche : {query}", "recherche", stats, body)


def render_users_page(
    users: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    role_badges = {
        "admin": ("Administrateur", "badge-purple"),
        "coordinateur": ("Coordinateur", "badge-blue"),
        "agent": ("Agent de saisie", "badge-gray"),
    }
    rows = ""
    for u in users:
        r_label, r_css = role_badges.get(u["role"], (u["role"], "badge-gray"))
        statut_badge = (
            '<span class="badge badge-green"><span class="badge-dot"></span>Actif</span>'
            if u["actif"]
            else '<span class="badge badge-red"><span class="badge-dot"></span>Désactivé</span>'
        )
        rows += f"""
        <tr>
          <td><div class="person-cell">{avatar_person(u['nom_complet'], '')}<div><strong>{e(u['nom_complet'])}</strong><br><span class="muted">@{e(u['username'])}</span></div></div></td>
          <td><span class="badge {r_css}">{e(r_label)}</span></td>
          <td>{statut_badge}</td>
          <td>{e(u['created_at'])}</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <form method="POST" action="/utilisateurs/{u['id']}/toggle" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-secondary">{'Désactiver' if u['actif'] else 'Activer'}</button>
              </form>
              <form method="POST" action="/utilisateurs/{u['id']}/delete" onsubmit="return confirm('Supprimer ce compte ?');" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""

    add_form = """
    <form method="POST" action="/utilisateurs/create">
      <div class="form-grid">
        <div class="form-field"><label>Identifiant (connexion) *</label><input type="text" name="username" placeholder="Ex: moussa.diop" required></div>
        <div class="form-field"><label>Nom complet *</label><input type="text" name="nom_complet" placeholder="Ex: Moussa Diop" required></div>
        <div class="form-field">
          <label>Rôle *</label>
          <select name="role">
            <option value="coordinateur">Coordinateur</option>
            <option value="agent">Agent de saisie</option>
            <option value="admin">Administrateur</option>
          </select>
        </div>
        <div class="form-field"><label>Mot de passe *</label><input type="password" name="password" placeholder="••••••••" required></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Créer le compte</button></div>
    </form>
    """

    list_html = f"""
    {table_toolbar("Filtrer un utilisateur...")}
    <div class="table-wrap"><table>
      <thead><tr><th>Utilisateur</th><th>Rôle</th><th>Statut</th><th>Créé le</th><th>Actions</th></tr></thead>
      <tbody>{rows}</tbody>
    </table></div>
    """

    body = section_mere(
        "Comptes Utilisateurs",
        "Créez des accès pour vos coordinateurs et agents de saisie.",
        action_drawer("Ajouter un nouveau compte", add_form, open_by_default=True)
        + import_drawer("Importer des comptes utilisateurs (Excel / CSV)", "utilisateurs", "/utilisateurs")
        + section_fille("1", f"Comptes enregistrés ({len(users)})", "Gérez les accès et les rôles de l'équipe", list_html),
    )
    return render_layout("Comptes Utilisateurs", "utilisateurs", stats, body, msg=msg, err=err)


POSTES_PARTI_ARC = [
    "Président(e) / Coordonnateur(trice) Communal(e)",
    "Vice-Président(e) / Adjoint(e)",
    "Secrétaire Général(e)",
    "Secrétaire Général(e) Adjoint(e)",
    "Trésorier(ère) Général(e)",
    "Responsable des Femmes",
    "Responsable des Jeunes",
    "Responsable des Cadres",
    "Responsable de la Mobilisation",
    "Responsable de la Communication",
    "Délégué(e) de Quartier",
    "Militant(e)",
    "Invité(e) / Sympathisant(e)",
]

OFFICIAL_POSTES_ARC = {
    p.lower() for p in POSTES_PARTI_ARC if p not in {"Militant(e)", "Invité(e) / Sympathisant(e)"}
}


def render_ags_page(
    ags: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    rows = ""
    for ag in ags:
        rows += f"""
        <tr>
          <td>{e(ag['date_ag'])}</td>
          <td><a href="/ag/{ag['id']}"><strong>{e(ag['titre'])}</strong></a></td>
          <td>{e(ag['lieu'])}</td>
          <td><span class="badge badge-green"><span class="badge-dot"></span>{ag['nb_presents']} présent(s)</span> / {ag['nb_inscrits']} inscrit(s)</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a class="btn btn-sm" href="/ag/{ag['id']}">Émargement &amp; Postes</a>
              <form method="POST" action="/ag/{ag['id']}/delete" onsubmit="return confirm('Supprimer cette Assemblée Générale ?');" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="5" class="muted">Aucune Assemblée Générale enregistrée.</td></tr>'

    add_form = """
    <form method="POST" action="/ag/create">
      <div class="form-grid">
        <div class="form-field"><label>Titre de l'Assemblée Générale *</label><input type="text" name="titre" placeholder="Ex: Assemblée Générale ARC Keur Massar" required></div>
        <div class="form-field"><label>Date et heure</label><input type="datetime-local" name="date_ag"></div>
        <div class="form-field"><label>Lieu</label><input type="text" name="lieu" value="Keur Massar"></div>
        <div class="form-field"><label>Ordre du jour</label><input type="text" name="ordre_du_jour" placeholder="Ex: Investiture, installation des bureaux..."></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Créer l'Assemblée Générale</button></div>
    </form>
    """

    list_html = f"""
    {table_toolbar("Filtrer une Assemblée Générale...")}
    <div class="table-wrap"><table>
      <thead><tr><th>Date</th><th>Titre</th><th>Lieu</th><th>Participation</th><th>Actions</th></tr></thead>
      <tbody>{rows}</tbody>
    </table></div>
    """

    body = section_mere(
        "Assemblée Générale — Parti ARC (Keur Massar)",
        "Organisez les Assemblées Générales du parti ARC, répartissez les postes et gérez l'émargement.",
        action_drawer("Créer une Assemblée Générale", add_form)
        + section_fille("1", "Liste des Assemblées Générales", "Cliquez sur une AG pour gérer les participants, leurs postes et les présences", list_html),
    )
    return render_layout("Assemblée Générale ARC", "ag", stats, body, msg=msg, err=err)


def render_ag_detail(
    ag: sqlite3.Row,
    participants: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    presents = [p for p in participants if p["est_present"]]
    nb_presents = len(presents)
    presents_avec_poste = [p for p in presents if p["dans_ensemble"]]
    datalist_opts = "".join(f'<option value="{e(p)}">' for p in POSTES_PARTI_ARC)

    p_rows = ""
    for idx, p in enumerate(participants, start=1):
        if p["est_present"]:
            badge = '<span class="badge badge-green"><span class="badge-dot"></span>Présent</span>'
            btn_lbl = "Marquer absent"
            btn_cls = "btn btn-sm btn-secondary"
        else:
            badge = '<span class="badge badge-amber"><span class="badge-dot"></span>Attendu</span>'
            btn_lbl = "✓ Présent"
            btn_cls = "btn btn-sm"

        if p["dans_ensemble"]:
            ens_lbl = "Dans l'ensemble ✓"
            ens_cls = "btn btn-sm btn-secondary"
        else:
            ens_lbl = "+ Ensemble"
            ens_cls = "btn btn-sm"

        p_rows += f"""
        <tr>
          <td><strong>N° {idx}</strong></td>
          <td><div class="person-cell">{avatar_person(p['prenom'], p['nom'])}<strong>{e(p['prenom'])} {e(p['nom'])}</strong></div></td>
          <td><span class="badge badge-blue">{e(p['poste'])}</span></td>
          <td>{e(p['commune_quartier'] or '-')}</td>
          <td>{phone_link(p['telephone'])}</td>
          <td>
            <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
              {badge}
              <form method="POST" action="/ag/{ag['id']}/participants/{p['id']}/toggle" style="display:inline;">
                <button type="submit" class="{btn_cls}">{btn_lbl}</button>
              </form>
              <form method="POST" action="/ag/{ag['id']}/participants/{p['id']}/ensemble" style="display:inline;">
                <button type="submit" class="{ens_cls}">{ens_lbl}</button>
              </form>
              <form method="POST" action="/ag/{ag['id']}/participants/{p['id']}/delete" onsubmit="return confirm('Retirer ce participant ?');" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-danger">Supprimer</button>
              </form>
            </div>
          </td>
        </tr>"""
    if not p_rows:
        p_rows = '<tr><td colspan="6" class="muted">Aucun participant inscrit à cette Assemblée Générale.</td></tr>'

    poste_rows = ""
    for idx, p in enumerate(presents_avec_poste, start=1):
        poste_rows += f"""
        <tr>
          <td><strong>N° {idx}</strong></td>
          <td><div class="person-cell">{avatar_person(p['prenom'], p['nom'])}<strong>{e(p['prenom'])} {e(p['nom'])}</strong></div></td>
          <td><span class="badge badge-blue">{e(p['poste'])}</span></td>
          <td>{e(p['commune_quartier'] or '-')}</td>
          <td>{phone_link(p['telephone'])}</td>
        </tr>"""
    if not poste_rows:
        poste_rows = '<tr><td colspan="5" class="muted">Aucun présent n\'occupe de poste pour le moment.</td></tr>'

    add_form = f"""
    <form method="POST" action="/ag/{ag['id']}/participants/add">
      <div class="form-grid">
        <div class="form-field"><label>Prénom *</label><input type="text" name="prenom" required></div>
        <div class="form-field"><label>Nom *</label><input type="text" name="nom" required></div>
        <div class="form-field">
          <label>Poste / Fonction (laisser vide = Militant(e))</label>
          <input type="text" name="poste" list="postes-arc" placeholder="Militant(e) par défaut">
          <datalist id="postes-arc">{datalist_opts}</datalist>
        </div>
        <div class="form-field"><label>Commune / Quartier</label><input type="text" name="commune_quartier" placeholder="Ex: Keur Massar Nord — Nyandioran"></div>
        <div class="form-field"><label>Téléphone</label><input type="text" name="telephone" placeholder="77 ..."></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Ajouter à l'Assemblée Générale</button></div>
    </form>
    """

    import_form = f"""
    <form method="POST" action="/ag/{ag['id']}/participants/import" enctype="multipart/form-data">
      <div class="form-grid">
        <div class="form-field">
          <label>Fichier liste (CSV ou Excel .xlsx) *</label>
          <input type="file" name="fichier" accept=".csv,.xlsx" required>
        </div>
      </div>
      <div class="muted" style="margin-top:8px; font-size:0.85rem;">
        Colonnes attendues : <code>prenom</code>, <code>nom</code> (obligatoires), et optionnellement <code>poste</code>, <code>commune_quartier</code>, <code>telephone</code>, <code>present</code> (Oui/Non).
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Importer la liste</button></div>
    </form>
    """

    list_html = f"""
    {table_toolbar("Filtrer par nom ou quartier...", export_url=f"/export/ag/{ag['id']}.csv", export_label="Exporter liste (CSV)")}
    <div class="table-wrap"><table>
      <thead><tr><th>N°</th><th>Prénom &amp; Nom</th><th>Poste</th><th>Commune / Quartier</th><th>Téléphone</th><th>Émargement &amp; Ensemble</th></tr></thead>
      <tbody>{p_rows}</tbody>
    </table></div>
    """

    postes_html = f"""
    {table_toolbar("Filtrer par nom, poste ou quartier...")}
    <div class="table-wrap"><table>
      <thead><tr><th>N°</th><th>Prénom &amp; Nom</th><th>Poste</th><th>Commune / Quartier</th><th>Téléphone</th></tr></thead>
      <tbody>{poste_rows}</tbody>
    </table></div>
    """

    breadcrumb = f'<div class="breadcrumb"><a href="/ag">Assemblées Générales</a> <span>›</span> <span><strong>{e(ag["titre"])}</strong></span></div>'
    info_card = f"""
    <div class="card">
      <div><strong>Date :</strong> {e(ag['date_ag'])} • <strong>Lieu :</strong> {e(ag['lieu'])} • <strong>Présents :</strong> <span class="badge badge-green">{nb_presents} / {len(participants)}</span> • <strong>Postes occupés (présents) :</strong> <span class="badge badge-blue">{len(presents_avec_poste)}</span></div>
      <div style="margin-top:6px;"><strong>Ordre du jour :</strong> {e(ag['ordre_du_jour'] or 'Non précisé')}</div>
    </div>
    """

    body = breadcrumb + section_mere(
        ag["titre"],
        "Liste numérotée des présents, émargement en direct et postes occupés dans l'assemblée",
        info_card
        + action_drawer("Ajouter un participant avec son poste", add_form, open_by_default=True)
        + action_drawer("Importer une liste (CSV / Excel)", import_form)
        + section_fille("1", f"Présents & Émargement ({nb_presents} / {len(participants)})", "Cochez les personnes présentes le jour de l'Assemblée Générale", list_html)
        + section_fille("2", f"Postes occupés parmi les présents ({len(presents_avec_poste)})", "Personnes présentes qui occupent un poste dans l'assemblée", postes_html),
    )
    return render_layout(ag["titre"], "ag", stats, body, msg=msg, err=err)


def render_ag_postes_page(
    rows: list[sqlite3.Row],
    stats: dict[str, int],
    msg: str = "",
    err: str = "",
) -> str:
    poste_holders = [r for r in rows if r["dans_ensemble"]]

    t_rows = ""
    for idx, r in enumerate(poste_holders, start=1):
        pres_badge = (
            '<span class="badge badge-green"><span class="badge-dot"></span>Présent</span>'
            if r["est_present"]
            else '<span class="badge badge-amber"><span class="badge-dot"></span>Attendu</span>'
        )
        t_rows += f"""
        <tr>
          <td><strong>N° {idx}</strong></td>
          <td><div class="person-cell">{avatar_person(r['prenom'], r['nom'])}<strong>{e(r['prenom'])} {e(r['nom'])}</strong></div></td>
          <td><span class="badge badge-blue">{e(r['poste'])}</span></td>
          <td><a href="/ag/{r['ag_id']}">{e(r['ag_titre'])}</a></td>
          <td>{e(r['commune_quartier'] or '-')}</td>
          <td>{phone_link(r['telephone'])}</td>
          <td>{pres_badge}</td>
        </tr>"""
    if not t_rows:
        t_rows = '<tr><td colspan="7" class="muted">Aucun poste enregistré dans les Assemblées Générales.</td></tr>'

    table_html = f"""
    {table_toolbar("Filtrer par nom, poste, AG ou quartier...")}
    <div class="table-wrap"><table>
      <thead><tr><th>N°</th><th>Prénom &amp; Nom</th><th>Poste</th><th>Assemblée Générale</th><th>Commune / Quartier</th><th>Téléphone</th><th>Présence</th></tr></thead>
      <tbody>{t_rows}</tbody>
    </table></div>
    """

    body = section_mere(
        "Postes de l'ensemble de l'ARC",
        "Vue globale de toutes les personnes occupant un poste dans les Assemblées Générales de l'ARC",
        section_fille("1", f"Ensemble des postes ({len(poste_holders)})", "Liste consolidée des responsables et titulaires de postes", table_html),
    )
    return render_layout("Postes de l'ensemble de l'ARC", "ag_postes", stats, body, msg=msg, err=err)
