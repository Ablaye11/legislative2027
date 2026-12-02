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
          <td><a class="btn btn-sm" href="/audiences/{a['id']}">Gérer participants</a></td>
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
    for p in participants:
        if p["militant_id"]:
            identite = f"{p['militant_prenom']} {p['militant_nom']}"
            detail = f"Quartier : {p['militant_quartier'] or '-'} • Tél : {p['militant_tel'] or '-'}"
        elif p["alliance_id"]:
            identite = f"{p['alliance_org']} ({p['alliance_leader']})"
            detail = f"Alliance • Tél : {p['alliance_tel'] or '-'}"
        else:
            identite = p["nom_libre"] or "-"
            detail = f"Tél : {p['telephone_libre'] or '-'}"

        p_rows += f"""
        <tr>
          <td><span class="badge badge-blue"><span class="badge-dot"></span>{e(p['type_participant'].capitalize())}</span></td>
          <td><strong>{e(identite)}</strong></td>
          <td>{e(detail)}</td>
          <td>{e(p['role_ou_remarque'] or '-')}</td>
        </tr>"""
    if not p_rows:
        p_rows = '<tr><td colspan="4" class="muted">Aucun participant enregistré pour cette audience.</td></tr>'

    m_options = '<option value="">-- Sélectionner un coordinateur / responsable / militant --</option>'
    for m in militants:
        role_hint = "Coordinateur" if m["est_coordinateur"] else ("Responsable" if m["est_responsable"] else "Militant")
        m_options += f'<option value="{m["id"]}">{e(m["prenom"])} {e(m["nom"])} ({role_hint} - {e(m["quartier_nom"])})</option>'

    a_options = '<option value="">-- Sélectionner une alliance --</option>' + "".join(
        f'<option value="{al["id"]}">{e(al["nom_organisation"])} ({e(al["leader_nom"])})</option>'
        for al in alliances
    )

    add_participant_form = f"""
    <form method="POST" action="/audiences/{audience['id']}/participants/add">
      <div class="form-grid">
        <div class="form-field">
          <label>Type de participant *</label>
          <select name="type_participant" required>
            <option value="coordinateur">Coordinateur</option>
            <option value="responsable">Responsable</option>
            <option value="militant">Militant</option>
            <option value="alliance">Alliance</option>
            <option value="autre">Autre invité</option>
          </select>
        </div>
        <div class="form-field"><label>Membre existant</label><select name="militant_id">{m_options}</select></div>
        <div class="form-field"><label>OU Alliance existante</label><select name="alliance_id">{a_options}</select></div>
        <div class="form-field"><label>OU Nom libre</label><input type="text" name="nom_libre" placeholder="Nom complet"></div>
        <div class="form-field"><label>Téléphone (si nom libre)</label><input type="text" name="telephone_libre" placeholder="77 ..."></div>
        <div class="form-field"><label>Rôle / Remarque</label><input type="text" name="role_ou_remarque" placeholder="Ex: Porte-parole"></div>
      </div>
      <div style="margin-top:12px;"><button type="submit" class="btn">Ajouter à l'audience</button></div>
    </form>
    """

    list_participants = f"""
    {table_toolbar("Filtrer un participant...")}
    <div class="table-wrap"><table>
      <thead><tr><th>Catégorie</th><th>Personne / Organisation</th><th>Coordonnées</th><th>Rôle / Remarque</th></tr></thead>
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
            <form method="POST" action="/alliances/{al['id']}/statut" style="display:flex; gap:6px;">
              <select name="statut" style="padding:5px 8px; border-radius:8px; border:1px solid var(--border);">
                <option value="en_discussion" {'selected' if al['statut']=='en_discussion' else ''}>En discussion</option>
                <option value="confirmee" {'selected' if al['statut']=='confirmee' else ''}>Confirmée</option>
                <option value="inactive" {'selected' if al['statut']=='inactive' else ''}>Inactive</option>
              </select>
              <button type="submit" class="btn btn-sm btn-secondary">OK</button>
            </form>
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
