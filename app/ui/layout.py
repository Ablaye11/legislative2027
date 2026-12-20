"""Système de design professionnel et composants UI avancés (sans dépendance externe)."""

from __future__ import annotations

import html
from typing import Any

STATUT_ELECTORAL_LABELS = {
    "votant_disponible": ("Votant disponible", "badge-green"),
    "non_votant": ("CNI Non-votant", "badge-red"),
    "en_cours_inscription": ("Inscription en cours", "badge-amber"),
    "a_transferer": ("À transférer", "badge-purple"),
    "transfert_en_cours": ("Transfert en cours", "badge-blue"),
}

STATUT_TRANSFERT_LABELS = {
    "a_faire": ("À faire", "badge-purple"),
    "dossier_depose": ("Dossier déposé", "badge-blue"),
    "valide": ("Validé (Synchronisé)", "badge-green"),
    "rejete": ("Rejeté", "badge-red"),
}

STATUT_ALLIANCE_LABELS = {
    "en_discussion": ("En discussion", "badge-amber"),
    "confirmee": ("Confirmée", "badge-green"),
    "inactive": ("Inactive", "badge-gray"),
}

ICONS = {
    "shield": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    "map": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6"/><line x1="8" y1="2" x2="8" y2="18"/><line x1="16" y1="6" x2="16" y2="22"/></svg>',
    "search": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
    "calendar": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>',
    "handshake": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "card": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>',
    "swap": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>',
    "folder": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>',
    "print": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/></svg>',
    "download": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>',
    "plus": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
    "check": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
}


def e(val: Any) -> str:
    """Échappe proprement toute valeur affichée en HTML."""
    if val is None:
        return ""
    return html.escape(str(val), quote=True)


def badge_electoral(statut: str) -> str:
    label, css = STATUT_ELECTORAL_LABELS.get(statut, (statut, "badge-gray"))
    return f'<span class="badge {css}"><span class="badge-dot"></span>{e(label)}</span>'


def badge_transfert(statut: str) -> str:
    label, css = STATUT_TRANSFERT_LABELS.get(statut, (statut, "badge-gray"))
    return f'<span class="badge {css}"><span class="badge-dot"></span>{e(label)}</span>'


def badge_alliance(statut: str) -> str:
    label, css = STATUT_ALLIANCE_LABELS.get(statut, (statut, "badge-gray"))
    return f'<span class="badge {css}"><span class="badge-dot"></span>{e(label)}</span>'


def avatar_person(prenom: str, nom: str) -> str:
    p = (prenom or "").strip()[:1].upper()
    n = (nom or "").strip()[:1].upper()
    initials = (p + n) or "?"
    return f'<span class="avatar-chip">{e(initials)}</span>'


def phone_link(tel: str | None) -> str:
    """Rend un numéro de téléphone cliquable (appel direct sur mobile)."""
    val = (tel or "").strip()
    if not val:
        return "-"
    clean = "".join(ch for ch in val if ch.isdigit() or ch == "+")
    if not clean:
        return e(val)
    return f'<a href="tel:{e(clean)}" style="text-decoration:none; font-weight:600;">{e(val)}</a>'


def section_mere(titre: str, sous_titre: str, contenu_html: str) -> str:
    """Encadre visuellement un bloc principal."""
    return f"""
    <section class="section-mere">
      <div class="section-mere-head">
        <div>
          <h3 class="section-title">{e(titre)}</h3>
          <div class="muted">{sous_titre}</div>
        </div>
      </div>
      <div class="section-mere-body">
        {contenu_html}
      </div>
    </section>"""


def section_fille(numero: str, titre: str, sous_titre: str, contenu_html: str) -> str:
    """Encadre visuellement une sous-section ordonnée."""
    return f"""
    <section class="section-fille">
      <div class="section-fille-head">
        <div class="fille-prefix">{e(numero)}</div>
        <div style="flex:1;">
          <h4 class="section-fille-title">{e(titre)}</h4>
          <div class="muted" style="margin-top:2px;">{e(sous_titre)}</div>
        </div>
      </div>
      <div class="section-fille-body">
        {contenu_html}
      </div>
    </section>"""


def action_drawer(label: str, form_html: str, open_by_default: bool = False) -> str:
    """Panneau d'ajout repliable pour garder les écrans épurés et rapides."""
    open_attr = " open" if open_by_default else ""
    return f"""
    <details class="action-drawer"{open_attr}>
      <summary class="action-drawer-summary">
        <span class="action-drawer-icon">{ICONS['plus']}</span>
        <span>{e(label)}</span>
      </summary>
      <div class="action-drawer-body">
        {form_html}
      </div>
    </details>"""


def import_drawer(
    label: str,
    import_type: str,
    redirect_to: str,
    default_commune_id: int | None = None,
    default_quartier_id: int | None = None,
) -> str:
    """Panneau d'import direct CSV / Excel (.xlsx) intégrable sur n'importe quelle page."""
    c_input = f'<input type="hidden" name="default_commune_id" value="{default_commune_id}">' if default_commune_id else ""
    q_input = f'<input type="hidden" name="default_quartier_id" value="{default_quartier_id}">' if default_quartier_id else ""
    form_html = f"""
    <form method="POST" action="/import/liste" enctype="multipart/form-data">
      <input type="hidden" name="import_type" value="{e(import_type)}">
      <input type="hidden" name="redirect_to" value="{e(redirect_to)}">
      {c_input}
      {q_input}
      <div style="display:flex; flex-wrap:wrap; gap:10px; align-items:end;">
        <div class="form-field" style="flex:1; min-width:220px;">
          <label>Fichier Excel (.xlsx) ou CSV (.csv) *</label>
          <input type="file" name="fichier_csv" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" required>
        </div>
        <button type="submit" class="btn">{ICONS['upload'] if 'upload' in ICONS else ICONS['plus']}<span>Importer maintenant</span></button>
        <a class="btn btn-sm btn-secondary" href="/documents/modele/{e(import_type)}">{ICONS['download']}<span>Modèle CSV</span></a>
      </div>
    </form>
    """
    return action_drawer(label, form_html)


def table_toolbar(
    placeholder: str = "Filtrer cette liste instantanément...",
    export_url: str = "",
    export_label: str = "Exporter CSV",
    extra_html: str = "",
) -> str:
    """Barre d'outils professionnelle au-dessus des tableaux (filtre instantané + export + impression)."""
    export_btn = (
        f'<a class="btn btn-sm btn-secondary" href="{e(export_url)}">{ICONS["download"]}<span>{e(export_label)}</span></a>'
        if export_url
        else ""
    )
    return f"""
    <div class="table-toolbar">
      <div class="table-filter-box">
        {ICONS['search']}
        <input type="search" class="table-filter-input" placeholder="{e(placeholder)}" oninput="filterTable(this)">
      </div>
      <div class="table-toolbar-actions">
        {extra_html}
        {export_btn}
        <button type="button" class="btn btn-sm btn-secondary no-print" onclick="window.print()">{ICONS['print']}<span>Imprimer</span></button>
      </div>
    </div>"""


CSS_STYLES = """
:root {
  --bg: #FAF6EE;
  --surface: #FFFDF9;
  --surface-subtle: #F5EFE4;
  --sidebar-top: #0B172A;
  --sidebar-bottom: #142847;
  --sidebar-hover: rgba(250, 246, 238, 0.09);
  --primary: #E85D4A;
  --primary-dark: #D14836;
  --primary-soft: #FFF0ED;
  --indigo: #142847;
  --indigo-soft: #EFECE6;
  --amber: #D97706;
  --text: #0F1E36;
  --text-secondary: #2B3B54;
  --muted: #647084;
  --border: #E6DDD0;
  --border-strong: #D4C8B6;
  --danger: #C93B2B;
  --shadow-sm: 0 1px 2px rgba(15, 30, 54, 0.05);
  --shadow-md: 0 4px 16px rgba(15, 30, 54, 0.07), 0 1px 3px rgba(15, 30, 54, 0.04);
  --radius: 14px;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  display: flex;
  min-height: 100vh;
  overflow-x: hidden;
  -webkit-font-smoothing: antialiased;
}
a { color: var(--indigo); }
.mobile-header, .sidebar-backdrop, .mobile-bottom-nav, .sidebar-close { display: none; }

/* Barre latérale exécutive */
.sidebar {
  width: 280px;
  background: linear-gradient(180deg, var(--sidebar-top) 0%, var(--sidebar-bottom) 100%);
  color: #fff;
  padding: 20px 14px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  border-right: 1px solid rgba(255,255,255,0.06);
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
}
.brand {
  padding: 6px 10px 18px;
  border-bottom: 1px solid rgba(255,255,255,0.1);
  margin-bottom: 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.brand-row { display: flex; align-items: center; gap: 10px; }
.brand-logo {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: linear-gradient(135deg, #FF7A66 0%, #E85D4A 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  box-shadow: 0 4px 12px rgba(232, 93, 74, 0.4);
  flex-shrink: 0;
}
.brand h1 { font-size: 16px; font-weight: 700; margin: 0 0 2px; letter-spacing: -0.2px; }
.brand span { font-size: 11.5px; color: #94a3b8; display: block; }
.nav-group-label {
  font-size: 10.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.9px;
  color: #64748b;
  padding: 14px 12px 5px;
}
.nav-link {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  color: #cbd5e1;
  text-decoration: none;
  font-size: 13.5px;
  font-weight: 500;
  transition: all 0.15s ease;
  border-left: 3px solid transparent;
}
.nav-link-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
.nav-link-left svg { opacity: 0.78; flex-shrink: 0; }
.nav-link:hover { background: var(--sidebar-hover); color: #fff; }
.nav-link.active {
  background: rgba(232, 93, 74, 0.18);
  color: #FAF6EE;
  font-weight: 600;
  border-left-color: #E85D4A;
}
.nav-link.active svg { opacity: 1; color: #FF8A7A; }
.nav-pill {
  background: rgba(250, 246, 238, 0.14);
  color: #FAF6EE;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.nav-link.active .nav-pill { background: #E85D4A; color: #FFFFFF; }

/* Zone principale */
.main {
  flex: 1;
  padding: 24px 32px 48px;
  max-width: 1400px;
  width: 100%;
  min-width: 0;
}
.topbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 20px;
  background: var(--surface);
  padding: 14px 20px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
}
.topbar-title { margin: 0; font-size: 20px; font-weight: 700; letter-spacing: -0.3px; color: var(--text); }
.topbar-sub { font-size: 12.5px; color: var(--muted); margin-top: 2px; }
.search-form { display: flex; gap: 8px; align-items: center; }
.search-input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}
.search-input-wrap svg {
  position: absolute;
  left: 11px;
  color: var(--muted);
  pointer-events: none;
}
.search-form input {
  padding: 9px 12px 9px 34px;
  border: 1px solid var(--border);
  border-radius: 10px;
  width: 280px;
  background: var(--surface-subtle);
  font-size: 13.5px;
  transition: border-color 0.15s, box-shadow 0.15s, background 0.15s;
}
.search-form input:focus {
  outline: none;
  background: #fff;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(5, 150, 105, 0.15);
}

/* KPIs exécutifs */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 20px;
}
.kpi-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px 16px;
  box-shadow: var(--shadow-sm);
  position: relative;
  overflow: hidden;
  transition: transform 0.15s, box-shadow 0.15s;
}
.kpi-card:hover { transform: translateY(-1px); box-shadow: var(--shadow-md); }
.kpi-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.kpi-label { font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: 0.5px; }
.kpi-icon {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--indigo-soft);
  color: var(--indigo);
  flex-shrink: 0;
}
.kpi-icon.green { background: var(--primary-soft); color: var(--primary); }
.kpi-icon.amber { background: #fef3c7; color: #b45309; }
.kpi-icon.red { background: #fee2e2; color: #b91c1c; }
.kpi-val {
  font-size: 24px;
  font-weight: 800;
  margin-top: 6px;
  color: var(--text);
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.5px;
}
.kpi-foot { font-size: 11.5px; color: var(--muted); margin-top: 4px; }

/* Barre analytique de progression */
.analytics-banner {
  background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px 20px;
  margin-bottom: 20px;
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
}
.analytics-progress { flex: 1; min-width: 260px; }
.progress-track {
  height: 10px;
  border-radius: 999px;
  background: #e2e8f0;
  overflow: hidden;
  display: flex;
  margin: 8px 0;
}
.progress-seg-green { background: #059669; }
.progress-seg-red { background: #ef4444; }
.progress-seg-purple { background: #8b5cf6; }
.progress-legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--text-secondary); }
.legend-item { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 9px; height: 9px; border-radius: 999px; display: inline-block; }

/* Sections structurées */
.section-mere {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 22px;
  margin-bottom: 22px;
  box-shadow: var(--shadow-md);
}
.section-mere-head {
  margin-bottom: 16px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 12px;
}
.section-title { margin: 0 0 4px; font-size: 18px; font-weight: 700; color: var(--text); letter-spacing: -0.2px; }
.section-fille {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-left: 4px solid var(--primary);
  border-radius: 12px;
  padding: 18px;
  margin: 16px 0;
}
.section-fille-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 14px;
}
.fille-prefix {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: var(--primary);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.section-fille-title { margin: 0; font-size: 15.5px; font-weight: 700; color: var(--text); }

/* Cartes & grilles */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px;
  margin-bottom: 14px;
  box-shadow: var(--shadow-sm);
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}
.card-header h3, .card-header h4 { margin: 0; font-size: 15px; font-weight: 700; }
.grid-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(275px, 1fr));
  gap: 14px;
}
.commune-card {
  display: block;
  text-decoration: none;
  color: inherit;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 18px;
  transition: transform 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
  box-shadow: var(--shadow-sm);
}
.commune-card:hover {
  transform: translateY(-2px);
  border-color: var(--primary);
  box-shadow: var(--shadow-md);
}
.commune-card.target {
  border-left: 5px solid var(--primary);
  background: linear-gradient(135deg, #FFFDF9 0%, #FFF3F0 100%);
}
.commune-title { font-size: 17px; font-weight: 700; margin: 0 0 4px; color: var(--text); }
.commune-meta {
  font-size: 12.5px;
  color: var(--text-secondary);
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px 12px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px dashed var(--border);
}

/* Panneaux d'ajout repliables */
.action-drawer {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
  margin-top: 14px;
  overflow: hidden;
  box-shadow: var(--shadow-sm);
}
.action-drawer-summary {
  list-style: none;
  cursor: pointer;
  padding: 12px 16px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--primary-dark);
  background: var(--primary-soft);
  display: flex;
  align-items: center;
  gap: 8px;
  user-select: none;
  transition: background 0.15s;
}
.action-drawer-summary::-webkit-details-marker { display: none; }
.action-drawer-summary:hover { background: #FFE2DD; }
.action-drawer-icon {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--primary);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.action-drawer-body { padding: 16px; border-top: 1px solid var(--border); }

/* Barre d'outils tableau */
.table-toolbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.table-filter-box {
  position: relative;
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 210px;
  max-width: 340px;
}
.table-filter-box svg {
  position: absolute;
  left: 10px;
  color: var(--muted);
  pointer-events: none;
}
.table-filter-input {
  width: 100%;
  padding: 7px 10px 7px 32px;
  border: 1px solid var(--border);
  border-radius: 8px;
  font-size: 13px;
  background: #fff;
}
.table-filter-input:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(5, 150, 105, 0.12);
}
.table-toolbar-actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }

/* Fil d'Ariane & Alertes */
.breadcrumb {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 13px;
  color: var(--muted);
  margin-bottom: 14px;
  background: #fff;
  padding: 10px 16px;
  border-radius: 10px;
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
}
.breadcrumb a { color: var(--indigo); text-decoration: none; font-weight: 600; }
.breadcrumb a:hover { text-decoration: underline; }
.alert {
  padding: 12px 16px;
  border-radius: 10px;
  margin-bottom: 16px;
  font-size: 13.5px;
  font-weight: 500;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  box-shadow: var(--shadow-sm);
}
.alert-ok { background: #ecfdf5; color: #065f46; border: 1px solid #a7f3d0; }
.alert-err { background: #fef2f2; color: #991b1b; border: 1px solid #fecaca; }

/* Tableaux */
.table-wrap {
  width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: #fff;
}
table { width: 100%; border-collapse: collapse; font-size: 13.5px; background: #fff; }
th, td { text-align: left; padding: 11px 14px; border-bottom: 1px solid var(--border); vertical-align: middle; }
th {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  color: var(--muted);
  background: #f8fafc;
  white-space: nowrap;
}
tr:last-child td { border-bottom: none; }
tbody tr:hover td { background: #f8fafc; }
.person-cell { display: flex; align-items: center; gap: 10px; }
.avatar-chip {
  width: 32px;
  height: 32px;
  border-radius: 999px;
  background: #e0e7ff;
  color: #1e40af;
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

/* Badges & Boutons */
.badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}
.badge-dot { width: 6px; height: 6px; border-radius: 999px; background: currentColor; }
.badge-green { background: #dcfce7; color: #166534; }
.badge-red { background: #fee2e2; color: #991b1b; }
.badge-amber { background: #fef3c7; color: #92400e; }
.badge-blue { background: #dbeafe; color: #1e40af; }
.badge-purple { background: #f3e8ff; color: #6b21a8; }
.badge-gray { background: #f1f5f9; color: #475569; }

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 9px 15px;
  border-radius: 9px;
  border: 1px solid transparent;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  text-decoration: none;
  background: var(--primary);
  color: #fff;
  transition: all 0.15s ease;
  white-space: nowrap;
}
.btn:hover { background: var(--primary-dark); transform: translateY(-0.5px); }
.btn-secondary { background: #fff; color: var(--text-secondary); border-color: var(--border-strong); }
.btn-secondary:hover { background: #f8fafc; border-color: #94a3b8; }
.btn-danger { background: var(--danger); color: #fff; }
.btn-danger:hover { background: #b91c1c; }
.btn-sm { padding: 6px 11px; font-size: 12px; border-radius: 8px; }

/* Formulaires */
.form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 12px;
}
.form-field label {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 5px;
}
.form-field input, .form-field select, .form-field textarea {
  width: 100%;
  padding: 9px 11px;
  border: 1px solid var(--border-strong);
  border-radius: 9px;
  font-size: 13.5px;
  font-family: inherit;
  background: #fff;
  color: var(--text);
  transition: border-color 0.15s, box-shadow 0.15s;
}
.form-field input:focus, .form-field select:focus, .form-field textarea:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(5, 150, 105, 0.15);
}
.checkbox-group { display: flex; flex-wrap: wrap; gap: 10px; padding: 6px 0; }
.checkbox-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  background: #f8fafc;
  padding: 6px 11px;
  border-radius: 8px;
  border: 1px solid var(--border);
  cursor: pointer;
}
.tabs { display: flex; gap: 8px; margin-bottom: 14px; flex-wrap: wrap; align-items: center; }
.tab-link {
  padding: 7px 13px;
  border-radius: 9px;
  text-decoration: none;
  font-size: 13px;
  font-weight: 600;
  background: #e2e8f0;
  color: var(--text-secondary);
  transition: all 0.15s;
}
.tab-link:hover { background: #cbd5e1; }
.tab-link.active { background: var(--sidebar-bottom); color: #fff; }
.muted { color: var(--muted); font-size: 13px; }
.two-col { display: grid; grid-template-columns: 1.2fr 1fr; gap: 16px; }

/* Tablette (<= 1100px) & Mobile (<= 640px) */
@media (max-width: 1100px) {
  body { flex-direction: column; }
  .mobile-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    position: sticky;
    top: 0;
    z-index: 40;
    background: var(--sidebar-top);
    color: #fff;
    padding: 12px 16px;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.22);
  }
  .mobile-brand { display: flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 700; color: #fff; text-decoration: none; }
  .menu-toggle {
    background: rgba(255,255,255,0.12);
    color: #fff;
    border: 1px solid rgba(255,255,255,0.2);
    border-radius: 9px;
    padding: 8px 14px;
    font-size: 13.5px;
    font-weight: 600;
    cursor: pointer;
    min-height: 40px;
  }
  .sidebar {
    position: fixed;
    top: 0;
    left: 0;
    bottom: 0;
    height: 100vh;
    width: 290px;
    max-width: 85vw;
    z-index: 60;
    transform: translateX(-105%);
    transition: transform 0.22s ease;
    box-shadow: 4px 0 24px rgba(15, 23, 42, 0.4);
  }
  body.nav-open .sidebar { transform: translateX(0); }
  .sidebar-backdrop {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.55);
    backdrop-filter: blur(2px);
    z-index: 50;
  }
  body.nav-open .sidebar-backdrop { display: block; }
  .sidebar-close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: rgba(255,255,255,0.14);
    color: #fff;
    border: none;
    border-radius: 8px;
    width: 34px;
    height: 34px;
    font-size: 18px;
    cursor: pointer;
  }
  .main { padding: 18px 18px 36px; max-width: 100%; }
  .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .two-col { grid-template-columns: 1fr; }
  .form-field input, .form-field select, .form-field textarea, .search-form input {
    font-size: 16px;
    min-height: 42px;
  }
  .btn { min-height: 40px; }
  .btn-sm { min-height: 34px; }
}

@media (max-width: 640px) {
  .main { padding: 12px 12px 86px; }
  .topbar { padding: 12px 14px; flex-direction: column; align-items: stretch; gap: 10px; }
  .search-form { width: 100%; }
  .search-input-wrap { flex: 1; }
  .search-form input { width: 100%; }
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 14px; }
  .kpi-card { padding: 11px 12px; }
  .kpi-val { font-size: 20px; }
  .section-mere { padding: 14px 12px; margin-bottom: 16px; }
  .section-fille { margin: 12px 0; padding: 12px; }
  .grid-cards { grid-template-columns: 1fr; }
  .form-grid { grid-template-columns: 1fr; }
  .tabs { flex-wrap: nowrap; overflow-x: auto; -webkit-overflow-scrolling: touch; padding-bottom: 4px; }
  .tab-link, .tabs .btn { white-space: nowrap; flex-shrink: 0; }
  .table-filter-box { max-width: 100%; width: 100%; }
  table { min-width: 560px; }
  .mobile-bottom-nav {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 45;
    background: rgba(255, 255, 255, 0.96);
    backdrop-filter: blur(10px);
    border-top: 1px solid var(--border);
    box-shadow: 0 -4px 14px rgba(15, 23, 42, 0.08);
    padding-bottom: env(safe-area-inset-bottom, 0px);
  }
  .mobile-bottom-nav a {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
    padding: 7px 2px;
    min-height: 58px;
    text-decoration: none;
    font-size: 10.5px;
    font-weight: 600;
    color: var(--muted);
    text-align: center;
  }
  .mobile-bottom-nav a.active { color: var(--primary); background: var(--primary-soft); }
}

/* Impression / Export PDF propre */
@media print {
  .sidebar, .mobile-header, .mobile-bottom-nav, .search-form,
  .table-toolbar, .action-drawer, .no-print, form { display: none !important; }
  body { background: #fff; }
  .main { padding: 0; max-width: 100%; }
  .section-mere, .section-fille, .card, .kpi-card { box-shadow: none; border-color: #cbd5e1; break-inside: avoid; }
}
"""

JS_SCRIPT = """
<script>
function filterTable(input) {
  var q = input.value.toLowerCase().trim();
  var container = input.closest('.section-fille-body, .section-mere-body, .card') || document;
  var rows = container.querySelectorAll('tbody tr');
  rows.forEach(function(tr) {
    var txt = tr.textContent.toLowerCase();
    tr.style.display = txt.indexOf(q) !== -1 ? '' : 'none';
  });
}

document.addEventListener('submit', function(ev) {
  var form = ev.target;
  if (!form || form.method.toUpperCase() !== 'POST') return;
  if (form.enctype === 'multipart/form-data' || form.action.indexOf('/login') !== -1) return;
  ev.preventDefault();
  var btn = form.querySelector('button[type="submit"]');
  if (btn) { btn.disabled = true; btn.style.opacity = '0.6'; }
  var scrollY = window.scrollY;
  var body = new URLSearchParams(new FormData(form));
  if (ev.submitter && ev.submitter.name) {
    body.append(ev.submitter.name, ev.submitter.value);
  }
  fetch(form.action, {
    method: 'POST',
    body: body,
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
  }).then(function(res) { return res.text(); }).then(function(html) {
    var doc = new DOMParser().parseFromString(html, 'text/html');
    var newMain = doc.querySelector('main.main');
    var curMain = document.querySelector('main.main');
    if (newMain && curMain) {
      curMain.innerHTML = newMain.innerHTML;
      window.scrollTo(0, scrollY);
    } else {
      window.location.reload();
    }
  }).catch(function() { form.submit(); });
});
</script>
"""


def render_layout(
    title: str,
    active_menu: str,
    stats: dict[str, int],
    body_html: str,
    msg: str = "",
    err: str = "",
) -> str:
    def nav_cls(key: str) -> str:
        return "nav-link active" if active_menu == key else "nav-link"

    alert_html = ""
    if msg:
        alert_html += f'<div class="alert alert-ok"><span>{ICONS["check"]} {e(msg)}</span></div>'
    if err:
        alert_html += f'<div class="alert alert-err"><span>{e(err)}</span></div>'

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{e(title)} — You Immo 2027</title>
  <style>{CSS_STYLES}</style>
</head>
<body>
  <header class="mobile-header">
    <a class="mobile-brand" href="/">{ICONS['shield']} <span>You Immo 2027</span></a>
    <button type="button" class="menu-toggle" onclick="document.body.classList.toggle('nav-open')" aria-label="Ouvrir le menu">☰ Menu</button>
  </header>
  <div class="sidebar-backdrop" onclick="document.body.classList.remove('nav-open')"></div>

  <aside class="sidebar">
    <div class="brand">
      <div class="brand-row">
        <div class="brand-logo">{ICONS['shield']}</div>
        <div>
          <h1>You Immo 2027</h1>
          <span>Mairie Keur Massar Nord</span>
        </div>
      </div>
      <button type="button" class="sidebar-close" onclick="document.body.classList.remove('nav-open')" aria-label="Fermer le menu">×</button>
    </div>

    <div class="nav-group-label">Territoire</div>
    <a class="{nav_cls('communes')}" href="/">
      <span class="nav-link-left">{ICONS['map']}<span>Départements &amp; Communes</span></span>
      <span class="nav-pill">{stats.get('total_departements', 1)} / {stats['total_communes']}</span>
    </a>

    <div class="nav-group-label">Bureau &amp; Partenaires</div>
    <a class="{nav_cls('audiences')}" href="/audiences">
      <span class="nav-link-left">{ICONS['calendar']}<span>Audiences Bureau</span></span>
      <span class="nav-pill">{stats['total_audiences']}</span>
    </a>
    <a class="{nav_cls('ag')}" href="/ag">
      <span class="nav-link-left">{ICONS['shield']}<span>Assemblée Générale</span></span>
    </a>
    <a class="{nav_cls('ag_postes')}" href="/ag/postes" style="padding-left:28px; font-size:0.88em;">
      <span class="nav-link-left"><span>↳ Postes de l'ensemble de l'ARC</span></span>
    </a>
    <a class="{nav_cls('alliances')}" href="/alliances">
      <span class="nav-link-left">{ICONS['handshake']}<span>Alliances</span></span>
      <span class="nav-pill">{stats['total_alliances']}</span>
    </a>

    <div class="nav-group-label">Opérations Électorales</div>
    <a class="{nav_cls('non_votants')}" href="/non-votants">
      <span class="nav-link-left">{ICONS['card']}<span>Cartes Non-Votants</span></span>
      <span class="nav-pill">{stats['total_non_votants']}</span>
    </a>
    <a class="{nav_cls('transferts')}" href="/transferts">
      <span class="nav-link-left">{ICONS['swap']}<span>Changements Lieu</span></span>
      <span class="nav-pill">{stats['total_transferts_en_cours']}</span>
    </a>

    <div class="nav-group-label">Fichiers</div>
    <a class="{nav_cls('documents')}" href="/documents">
      <span class="nav-link-left">{ICONS['folder']}<span>Documents</span></span>
      <span class="nav-pill">{stats.get('total_documents', 0)}</span>
    </a>
    <a class="{nav_cls('utilisateurs')}" href="/utilisateurs">
      <span class="nav-link-left">{ICONS['handshake']}<span>Utilisateurs</span></span>
    </a>
    <a class="nav-link" href="/logout" style="margin-top:auto; color:#fca5a5;">
      <span class="nav-link-left"><span>Déconnexion</span></span>
    </a>
  </aside>

  <main class="main">
    <div class="topbar">
      <div>
        <h2 class="topbar-title">{e(title)}</h2>
        <div class="topbar-sub">Plateforme de pilotage électoral • Élections Municipales 2027</div>
      </div>
      <form class="search-form" method="GET" action="/recherche">
        <div class="search-input-wrap">
          {ICONS['search']}
          <input type="text" name="q" placeholder="Rechercher militant, quartier, CNI..." required>
        </div>
        <button type="submit" class="btn btn-secondary">Rechercher</button>
      </form>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">Communes</span><span class="kpi-icon">{ICONS['map']}</span></div>
        <div class="kpi-val">{stats['total_communes']}</div>
        <div class="kpi-foot">{stats['total_sous_communes']} sous-comité(s)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">Quartiers</span><span class="kpi-icon">{ICONS['map']}</span></div>
        <div class="kpi-val">{stats['total_quartiers']}</div>
        <div class="kpi-foot">{stats['total_lieux_vote']} lieu(x) de vote</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">Responsables</span><span class="kpi-icon">{ICONS['handshake']}</span></div>
        <div class="kpi-val">{stats['total_responsables']}</div>
        <div class="kpi-foot">Sur {stats['total_militants']} membres</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">Votants prêts</span><span class="kpi-icon green">{ICONS['check']}</span></div>
        <div class="kpi-val" style="color:var(--primary);">{stats['total_votants']}</div>
        <div class="kpi-foot">Statut votant disponible</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">Non-votants</span><span class="kpi-icon red">{ICONS['card']}</span></div>
        <div class="kpi-val" style="color:#b91c1c;">{stats['total_non_votants']}</div>
        <div class="kpi-foot">À transformer</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">Transferts</span><span class="kpi-icon amber">{ICONS['swap']}</span></div>
        <div class="kpi-val" style="color:#b45309;">{stats['total_transferts_en_cours']}</div>
        <div class="kpi-foot">{stats['total_audiences']} audience(s)</div>
      </div>
    </div>

    {alert_html}
    {body_html}
  </main>
  {JS_SCRIPT}
</body>
</html>"""


def render_login_page(err: str = "") -> str:
    """Écran de connexion sécurisé pour l'équipe You Immo 2027."""
    err_html = f'<div class="alert alert-err" style="margin-bottom:14px;">{e(err)}</div>' if err else ""
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Connexion — You Immo 2027</title>
  <style>{CSS_STYLES}</style>
</head>
<body style="display:flex; align-items:center; justify-content:center; padding:20px; background:linear-gradient(135deg, #091526 0%, #0f2544 100%);">
  <div class="card" style="width:100%; max-width:400px; padding:28px; border-radius:16px;">
    <div style="display:flex; align-items:center; gap:12px; margin-bottom:18px;">
      <div class="brand-logo">{ICONS['shield']}</div>
      <div>
        <h1 style="margin:0; font-size:19px;">You Immo 2027</h1>
        <span class="muted">Espace sécurisé • Keur Massar Nord</span>
      </div>
    </div>
    {err_html}
    <form method="POST" action="/login">
      <div class="form-field" style="margin-bottom:12px;">
        <label>Identifiant</label>
        <input type="text" name="username" placeholder="admin" required autofocus>
      </div>
      <div class="form-field" style="margin-bottom:16px;">
        <label>Mot de passe</label>
        <input type="password" name="password" placeholder="••••••••" required>
      </div>
      <button type="submit" class="btn" style="width:100%;">Se connecter</button>
    </form>
  </div>
</body>
</html>"""


def render_edit_form(
    title: str,
    active_menu: str,
    action_url: str,
    cancel_url: str,
    fields_html: str,
    stats: dict[str, int],
) -> str:
    """Page universelle de modification d'une fiche."""
    form_html = f"""
    <form method="POST" action="{e(action_url)}">
      <div class="form-grid">
        {fields_html}
      </div>
      <div style="margin-top:16px; display:flex; gap:10px; flex-wrap:wrap;">
        <button type="submit" class="btn">Enregistrer les modifications</button>
        <a class="btn btn-secondary" href="{e(cancel_url)}">Annuler</a>
      </div>
    </form>
    """
    body = section_mere(title, "Modifiez les informations ci-dessous puis enregistrez.", form_html)
    return render_layout(title, active_menu, stats, body)
