"""Tests automatisés complets pour la structure Mère / Fille de You Immo 2027."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app import RouterApp, io_utils
from database import db_session, repositories as repo


class TestYouImmoCampaign(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_campagne.db"
        self.uploads_dir = Path(self.tmpdir.name) / "uploads"
        self.router = RouterApp(db_path=self.db_path, uploads_dir=self.uploads_dir, require_auth=False)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_communes_sous_communes_et_quartiers_mere_fille(self) -> None:
        status, _, body = self.router.handle("GET", "/")
        self.assertEqual(status, 200)
        html_text = body.decode("utf-8")
        self.assertNotIn("SECTION MÈRE", html_text)
        self.assertNotIn("SECTION FILLE", html_text)
        self.assertIn("Keur Massar", html_text)

        # Cliquer sur le département Keur Massar affiche ses communes
        status, _, body = self.router.handle("GET", "/departements/1")
        self.assertEqual(status, 200)
        dept_html = body.decode("utf-8")
        self.assertIn("Keur Massar Nord", dept_html)
        self.assertIn("Yeumbeul Nord", dept_html)
        self.assertIn("Boune", dept_html)

        # Ajouter une nouvelle commune dans Keur Massar
        status, _, _ = self.router.handle(
            "POST", "/communes/create", {"nom": ["Malika"], "departement_id": ["1"]}
        )
        self.assertEqual(status, 303)
        status, _, body = self.router.handle("GET", "/departements/1")
        self.assertIn("Malika", body.decode("utf-8"))

        # Vérifier la page détail Commune -> Sous-communes, Quartiers et Lieux de vote
        with db_session(self.db_path) as conn:
            malika = conn.execute("SELECT id FROM communes WHERE nom = 'Malika'").fetchone()
            sc_id = repo.create_sous_commune(conn, malika["id"], "Malika Plage", "Zone côtière")
            q_id = repo.create_quartier(conn, malika["id"], "Malika Village", sous_commune_id=sc_id)
            quartier = repo.get_quartier(conn, q_id)
            self.assertEqual(quartier["sous_commune_nom"], "Malika Plage")
            malika_id = malika["id"]

        status, _, body = self.router.handle("GET", f"/communes/{malika_id}")
        self.assertEqual(status, 200)
        detail_html = body.decode("utf-8")
        self.assertIn("1. Sous-comités", detail_html)
        self.assertIn("2. Quartiers", detail_html)
        self.assertIn("3. Lieux de vote", detail_html)
        self.assertIn("Malika Plage", detail_html)
        self.assertIn("Malika Village", detail_html)

    def test_quartier_responsables_et_militants(self) -> None:
        with db_session(self.db_path) as conn:
            ny = conn.execute("SELECT id FROM quartiers WHERE nom = 'Nyandioran'").fetchone()
            ny_id = ny["id"]

        status, _, _ = self.router.handle(
            "POST",
            f"/quartiers/{ny_id}/militants/create",
            {
                "prenom": ["Awa"],
                "nom": ["Mbaye"],
                "telephone": ["771112233"],
                "est_responsable": ["1"],
                "fonction": ["Responsable communication"],
            },
        )
        self.assertEqual(status, 303)

        status, _, body = self.router.handle("GET", f"/quartiers/{ny_id}")
        self.assertEqual(status, 200)
        html_text = body.decode("utf-8")
        self.assertIn("Awa Mbaye", html_text)
        self.assertIn("Responsable communication", html_text)

    def test_lieu_de_vote_affiche_quartiers(self) -> None:
        with db_session(self.db_path) as conn:
            lv = conn.execute(
                "SELECT id FROM lieux_de_vote WHERE nom = 'École Élémentaire Nyandioran'"
            ).fetchone()
            lv_id = lv["id"]

        status, _, body = self.router.handle("GET", f"/lieux-de-vote/{lv_id}")
        self.assertEqual(status, 200)
        html_text = body.decode("utf-8")
        self.assertIn("Nyandioran", html_text)
        self.assertIn("Darou Salam", html_text)

    def test_synchronisation_non_votant_vers_militant_et_quartier(self) -> None:
        with db_session(self.db_path) as conn:
            ny = conn.execute("SELECT id, commune_id FROM quartiers WHERE nom = 'Nyandioran'").fetchone()
            lv = conn.execute(
                "SELECT id FROM lieux_de_vote WHERE commune_id = ? LIMIT 1", (ny["commune_id"],)
            ).fetchone()
            ny_id = ny["id"]
            lv_id = lv["id"]

        status, _, _ = self.router.handle(
            "POST",
            "/non-votants/create",
            {
                "prenom": ["Modou"],
                "nom": ["Thiam"],
                "telephone": ["770009988"],
                "numero_cni": ["1999123456789"],
                "quartier_id": [str(ny_id)],
                "observations": ["En attente d'inscription"],
            },
        )
        self.assertEqual(status, 303)

        with db_session(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT snv.id AS suivi_id, m.id AS militant_id, m.statut_electoral
                FROM suivi_non_votants snv
                JOIN militants m ON m.id = snv.militant_id
                WHERE m.numero_cni = '1999123456789'
                """
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["statut_electoral"], "non_votant")
            suivi_id = row["suivi_id"]
            militant_id = row["militant_id"]

        status, _, _ = self.router.handle(
            "POST",
            f"/non-votants/{suivi_id}/transformer",
            {"lieu_vote_id": [str(lv_id)]},
        )
        self.assertEqual(status, 303)

        with db_session(self.db_path) as conn:
            mil = conn.execute("SELECT * FROM militants WHERE id = ?", (militant_id,)).fetchone()
            self.assertEqual(mil["statut_electoral"], "votant_disponible")
            self.assertEqual(mil["quartier_id"], ny_id)
            self.assertEqual(mil["lieu_vote_id"], lv_id)

            vue_row = conn.execute(
                "SELECT * FROM vue_militants_votants WHERE id = ?", (militant_id,)
            ).fetchone()
            self.assertIsNotNone(vue_row)
            self.assertEqual(vue_row["quartier_nom"], "Nyandioran")

        status, _, body = self.router.handle("GET", f"/quartiers/{ny_id}")
        self.assertIn("Modou Thiam", body.decode("utf-8"))
        self.assertIn("Votant disponible", body.decode("utf-8"))

    def test_transfert_electoral_synchronisation(self) -> None:
        with db_session(self.db_path) as conn:
            ny = conn.execute("SELECT id, commune_id FROM quartiers WHERE nom = 'Nyandioran'").fetchone()
            lv = conn.execute(
                "SELECT id FROM lieux_de_vote WHERE commune_id = ? LIMIT 1", (ny["commune_id"],)
            ).fetchone()
            tid = conn.execute("SELECT id FROM transferts_electoraux LIMIT 1").fetchone()["id"]
            lv_id = lv["id"]

        status, _, _ = self.router.handle(
            "POST",
            f"/transferts/{tid}/statut",
            {"statut": ["valide"], "lieu_vote_cible_id": [str(lv_id)]},
        )
        self.assertEqual(status, 303)

        with db_session(self.db_path) as conn:
            tr = conn.execute(
                """
                SELECT t.statut, m.statut_electoral, m.lieu_vote_id
                FROM transferts_electoraux t
                JOIN militants m ON m.id = t.militant_id
                WHERE t.id = ?
                """,
                (tid,),
            ).fetchone()
            self.assertEqual(tr["statut"], "valide")
            self.assertEqual(tr["statut_electoral"], "votant_disponible")
            self.assertEqual(tr["lieu_vote_id"], lv_id)

    def test_audiences_et_alliances(self) -> None:
        status, _, _ = self.router.handle(
            "POST",
            "/alliances/create",
            {
                "nom_organisation": ["Collectif Jeunesse KMN"],
                "leader_nom": ["Samba Ndiaye"],
                "telephone": ["775001122"],
                "statut": ["confirmee"],
            },
        )
        self.assertEqual(status, 303)

        status, headers, _ = self.router.handle(
            "POST",
            "/audiences/create",
            {"objet": ["Audience Collectif Jeunesse"], "lieu": ["Bureau You Immo"]},
        )
        self.assertEqual(status, 303)
        aud_location = dict(headers)["Location"].split("?")[0]
        aud_id = int(aud_location.split("/")[-1])

        with db_session(self.db_path) as conn:
            al_id = conn.execute(
                "SELECT id FROM alliances WHERE nom_organisation = 'Collectif Jeunesse KMN'"
            ).fetchone()["id"]

        status, _, _ = self.router.handle(
            "POST",
            f"/audiences/{aud_id}/participants/add",
            {
                "type_participant": ["alliance"],
                "alliance_id": [str(al_id)],
                "role_ou_remarque": ["Signature protocole"],
            },
        )
        self.assertEqual(status, 303)

        status, _, body = self.router.handle("GET", f"/audiences/{aud_id}")
        self.assertEqual(status, 200)
        self.assertIn("Collectif Jeunesse KMN", body.decode("utf-8"))

    def test_responsive_mobile_et_tablette(self) -> None:
        status, _, body = self.router.handle("GET", "/")
        self.assertEqual(status, 200)
        html_text = body.decode("utf-8")
        self.assertIn("mobile-header", html_text)
        self.assertIn("@media (max-width: 1100px)", html_text)
        self.assertIn("@media (max-width: 640px)", html_text)
        self.assertIn("@media print", html_text)
        self.assertIn("analytics-banner", html_text)

        status, _, body_commune = self.router.handle("GET", "/communes/1")
        self.assertEqual(status, 200)
        commune_html = body_commune.decode("utf-8")
        self.assertIn("table-wrap", commune_html)
        self.assertIn("filterTable", commune_html)

    def test_import_export_csv_et_documents(self) -> None:
        # 1. Accès à la page Documents & Exports
        status, _, body = self.router.handle("GET", "/documents")
        self.assertEqual(status, 200)
        self.assertIn("Documents, Imports", body.decode("utf-8"))

        # 2. Import CSV de militants (avec séparateur ';')
        csv_content = (
            "prenom;nom;telephone;numero_cni;commune;quartier;responsable;fonction\n"
            "Binta;Camara;774445566;2888199100999;Keur Massar Nord;Nyandioran;Oui;Responsable mobilisation\n"
            "Lamine;Toure;778889900;1888199300888;Keur Massar Nord;Nyandioran;Non;\n"
        ).encode("utf-8")

        status, headers, _ = self.router.handle(
            "POST",
            "/import/csv",
            form={"import_type": ["militants"]},
            files={"fichier_csv": {"filename": "liste_test.csv", "content_type": "text/csv", "data": csv_content}},
        )
        self.assertEqual(status, 303)
        self.assertIn("2+ligne", dict(headers)["Location"])

        # 3. Export CSV militants & sauvegarde DB
        status, headers, csv_out = self.router.handle("GET", "/export/militants.csv")
        self.assertEqual(status, 200)
        csv_text = csv_out.decode("utf-8-sig")
        self.assertIn("Binta;Camara", csv_text)
        self.assertIn("Lamine;Toure", csv_text)

        for ep in (
            "/export/quartiers.csv",
            "/export/lieux-vote.csv",
            "/export/non-votants.csv",
            "/export/transferts.csv",
            "/export/alliances.csv",
            "/export/audiences.csv",
            "/export/sauvegarde.db",
            "/documents/modele/militants",
        ):
            st, _, raw = self.router.handle("GET", ep)
            self.assertEqual(st, 200, f"Échec sur {ep}")
            self.assertGreater(len(raw), 10)

        # 4. Upload, téléchargement et suppression d'un document PDF simulé
        boundary = "----TestBoundary777"
        multipart_body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="titre"\r\n\r\n'
            "PV Réunion Nyandioran\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="categorie"\r\n\r\n'
            "audience\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="fichier_doc"; filename="pv_nyandioran.pdf"\r\n'
            "Content-Type: application/pdf\r\n\r\n"
            "%PDF-1.4 TEST CONTENT\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        form_parsed, files_parsed = io_utils.parse_multipart_form(
            f"multipart/form-data; boundary={boundary}", multipart_body
        )
        status, _, _ = self.router.handle("POST", "/documents/upload", form=form_parsed, files=files_parsed)
        self.assertEqual(status, 303)

        with db_session(self.db_path) as conn:
            doc = conn.execute("SELECT id FROM documents WHERE titre = 'PV Réunion Nyandioran'").fetchone()
            self.assertIsNotNone(doc)
            doc_id = doc["id"]

        status, headers, downloaded = self.router.handle("GET", f"/documents/{doc_id}/download")
        self.assertEqual(status, 200)
        self.assertEqual(downloaded, b"%PDF-1.4 TEST CONTENT")

        status, _, _ = self.router.handle("POST", f"/documents/{doc_id}/delete")
        self.assertEqual(status, 303)
        with db_session(self.db_path) as conn:
            self.assertIsNone(repo.get_document(conn, doc_id))

    def test_authentification_et_session(self) -> None:
        auth_router = RouterApp(db_path=self.db_path, uploads_dir=self.uploads_dir, require_auth=True)
        # Sans cookie -> redirection vers /login
        st, hdrs, _ = auth_router.handle("GET", "/")
        self.assertEqual(st, 303)
        self.assertEqual(dict(hdrs)["Location"], "/login")

        # Connexion avec identifiants par défaut
        st, hdrs, _ = auth_router.handle("POST", "/login", form={"username": ["admin"], "password": ["youimmo2027"]})
        self.assertEqual(st, 303)
        cookie_hdr = dict(hdrs)["Set-Cookie"].split(";")[0]

        # Accès autorisé avec cookie
        st, _, body = auth_router.handle("GET", "/", cookie_header=cookie_hdr)
        self.assertEqual(st, 200)
        self.assertIn("Keur Massar Nord", body.decode("utf-8"))

    def test_import_excel_xlsx_et_suppression(self) -> None:
        import io
        import zipfile

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(
                "xl/sharedStrings.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                "<si><t>prenom</t></si><si><t>nom</t></si><si><t>commune</t></si><si><t>quartier</t></si>"
                "<si><t>Oumar</t></si><si><t>Sy</t></si><si><t>Keur Massar Nord</t></si><si><t>Nyandioran</t></si>"
                "</sst>",
            )
            zf.writestr(
                "xl/worksheets/sheet1.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c><c r="D1" t="s"><v>3</v></c></row>'
                '<row r="2"><c r="A2" t="s"><v>4</v></c><c r="B2" t="s"><v>5</v></c><c r="C2" t="s"><v>6</v></c><c r="D2" t="s"><v>7</v></c></row>'
                "</sheetData></worksheet>",
            )

        st, hdrs, _ = self.router.handle(
            "POST",
            "/import/liste",
            form={"import_type": ["militants"], "redirect_to": ["/documents"]},
            files={"fichier_csv": {"filename": "test.xlsx", "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "data": buf.getvalue()}},
        )
        self.assertEqual(st, 303)
        self.assertIn("1+ligne", dict(hdrs)["Location"])

        with db_session(self.db_path) as conn:
            m = conn.execute("SELECT id FROM militants WHERE prenom = 'Oumar' AND nom = 'Sy'").fetchone()
            self.assertIsNotNone(m)
            mid = m["id"]

        st, _, _ = self.router.handle("POST", f"/militants/{mid}/delete", form={"quartier_id": ["1"]})
        self.assertEqual(st, 303)
        with db_session(self.db_path) as conn:
            self.assertIsNone(conn.execute("SELECT id FROM militants WHERE id = ?", (mid,)).fetchone())

    def test_wsgi_pythonanywhere(self) -> None:
        from app.server import make_wsgi_app

        wsgi_app = make_wsgi_app(RouterApp(db_path=self.db_path, uploads_dir=self.uploads_dir, require_auth=True))
        captured: dict[str, object] = {}

        def start_response(status: str, headers: list[tuple[str, str]]) -> None:
            captured["status"] = status
            captured["headers"] = dict(headers)

        body = b"".join(wsgi_app({"REQUEST_METHOD": "GET", "PATH_INFO": "/login", "QUERY_STRING": ""}, start_response))
        self.assertTrue(str(captured["status"]).startswith("200"))
        self.assertIn("You Immo 2027", body.decode("utf-8"))

    def test_multi_utilisateurs(self) -> None:
        st, _, body = self.router.handle("GET", "/utilisateurs")
        self.assertEqual(st, 200)
        self.assertIn("Comptes Utilisateurs", body.decode("utf-8"))

        st, _, _ = self.router.handle(
            "POST",
            "/utilisateurs/create",
            form={"username": ["moussa.diop"], "nom_complet": ["Moussa Diop"], "role": ["coordinateur"], "password": ["pass1234"]},
        )
        self.assertEqual(st, 303)

        auth_router = RouterApp(db_path=self.db_path, uploads_dir=self.uploads_dir, require_auth=True)
        st, hdrs, _ = auth_router.handle("POST", "/login", form={"username": ["moussa.diop"], "password": ["pass1234"]})
        self.assertEqual(st, 303)
        cookie_hdr = dict(hdrs)["Set-Cookie"].split(";")[0]
        st, _, _ = auth_router.handle("GET", "/", cookie_header=cookie_hdr)
        self.assertEqual(st, 200)

    def test_audience_liste_numerotee_et_cocher_passe(self) -> None:
        st, _, _ = self.router.handle(
            "POST",
            "/audiences/1/participants/add",
            form={
                "type_participant": ["militant"],
                "prenom_libre": ["Aissatou"],
                "nom_libre": ["Diallo"],
                "adresse_libre": ["Nyandioran Lot 45"],
                "telephone_libre": ["771234567"],
            },
        )
        self.assertEqual(st, 303)

        st, _, body = self.router.handle("GET", "/audiences/1")
        self.assertEqual(st, 200)
        html_text = body.decode("utf-8")
        self.assertIn("N° 1", html_text)
        self.assertIn("Aissatou Diallo", html_text)
        self.assertIn("Nyandioran Lot 45", html_text)
        self.assertIn("Suivant", html_text)

        with db_session(self.db_path) as conn:
            p = conn.execute("SELECT id, est_passe FROM audience_participants WHERE nom_libre = 'Diallo'").fetchone()
            self.assertEqual(p["est_passe"], 0)
            pid = p["id"]

        st, _, _ = self.router.handle("POST", f"/audiences/1/participants/{pid}/toggle-passe")
        self.assertEqual(st, 303)
        with db_session(self.db_path) as conn:
            p2 = conn.execute("SELECT est_passe FROM audience_participants WHERE id = ?", (pid,)).fetchone()
            self.assertEqual(p2["est_passe"], 1)

    def test_modification_et_suppression_partout(self) -> None:
        # Modifier commune
        st, _, _ = self.router.handle("POST", "/communes/2/edit", form={"nom": ["Keur Massar Sud Modifié"], "departement": ["Keur Massar"], "est_cible_principale": ["0"]})
        self.assertEqual(st, 303)
        st, _, body = self.router.handle("GET", "/departements/1")
        self.assertIn("Keur Massar Sud Modifié", body.decode("utf-8"))

        # Modifier quartier
        st, _, _ = self.router.handle("POST", "/quartiers/1/edit", form={"nom": ["Nyandioran Centre"], "population_estimee": ["20000"]})
        self.assertEqual(st, 303)
        st, _, body = self.router.handle("GET", "/quartiers/1")
        self.assertIn("Nyandioran Centre", body.decode("utf-8"))

        # Modifier militant/responsable
        st, _, _ = self.router.handle("POST", "/militants/1/edit", form={"prenom": ["Moussa"], "nom": ["Diop"], "telephone": ["770001122"], "est_responsable": ["1"], "fonction": ["Chef de zone"], "statut_electoral": ["votant_disponible"]})
        self.assertEqual(st, 303)
        st, _, body = self.router.handle("GET", "/quartiers/1")
        self.assertIn("Chef de zone", body.decode("utf-8"))

        # Modifier alliance
        st, _, _ = self.router.handle("POST", "/alliances/1/edit", form={"nom_organisation": ["Vision KMN 2027"], "leader_nom": ["Ousmane Sow"], "statut": ["confirmee"]})
        self.assertEqual(st, 303)
        st, _, body = self.router.handle("GET", "/alliances")
        self.assertIn("Vision KMN 2027", body.decode("utf-8"))

    def test_assemblee_generale_arc(self) -> None:
        st, hdrs, _ = self.router.handle(
            "POST",
            "/ag/create",
            form={"titre": ["AG ARC Keur Massar"], "lieu": ["Keur Massar"], "ordre_du_jour": ["Investiture"]},
        )
        self.assertEqual(st, 303)
        ag_id = int(dict(hdrs)["Location"].split("?")[0].split("/")[-1])

        st, _, _ = self.router.handle(
            "POST",
            f"/ag/{ag_id}/participants/add",
            form={"prenom": ["Ibrahima"], "nom": ["Ndiaye"], "poste": ["Secrétaire Général(e)"], "commune_quartier": ["Nyandioran"], "telephone": ["771112233"]},
        )
        self.assertEqual(st, 303)

        st, _, body = self.router.handle("GET", f"/ag/{ag_id}")
        self.assertEqual(st, 200)
        self.assertIn("Secrétaire Général(e)", body.decode("utf-8"))
        self.assertIn("Ibrahima Ndiaye", body.decode("utf-8"))

        st, _, csv_bytes = self.router.handle("GET", f"/export/ag/{ag_id}.csv")
        self.assertEqual(st, 200)
        self.assertIn("Secrétaire Général(e)", csv_bytes.decode("utf-8-sig"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

