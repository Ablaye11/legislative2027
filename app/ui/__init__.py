"""Vues HTML structurées en Sections Mères et Sections Filles."""

from .bureau import (
    render_ag_detail,
    render_ag_postes_page,
    render_ags_page,
    render_alliances_page,
    render_audience_detail,
    render_audiences_page,
    render_search_page,
    render_users_page,
)
from .documents import render_documents_page
from .militants import render_non_votants_page, render_transferts_page
from .territorial import (
    render_commune_detail,
    render_communes_home,
    render_departement_detail,
    render_lieu_vote_detail,
    render_quartier_detail,
)

__all__ = [
    "render_communes_home",
    "render_departement_detail",
    "render_commune_detail",
    "render_quartier_detail",
    "render_lieu_vote_detail",
    "render_non_votants_page",
    "render_transferts_page",
    "render_audiences_page",
    "render_audience_detail",
    "render_alliances_page",
    "render_search_page",
    "render_documents_page",
    "render_users_page",
    "render_ags_page",
    "render_ag_detail",
    "render_ag_postes_page",
]

