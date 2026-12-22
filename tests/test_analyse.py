"""Tests du module d'analyse (NumPy, Pandas, Matplotlib) et de la route Flask.

Lancement : python tests/test_analyse.py
"""

from datetime import date, timedelta
import hashlib
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

import agence as agence_module
import analyse
import app as api_module
import models
from agence import Agence
from models import (
    Assurance,
    CategorieVoiture,
    Client,
    Employe,
    StatutLocation,
    TypeCarburant,
    Voiture,
)


def creer_agence_analyse():
    ag = Agence(1, "AnalyseRent", "Tétouan", "0539000000")
    v1 = Voiture("111-A-1", "Dacia", "Sandero", 2023, 200.0, 5, TypeCarburant.ESSENCE, CategorieVoiture.ECONOMIQUE)
    v2 = Voiture("222-B-1", "Renault", "Clio", 2024, 300.0, 5, TypeCarburant.DIESEL, CategorieVoiture.BERLINE)
    v3 = Voiture("333-C-1", "Hyundai", "Tucson", 2025, 500.0, 5, TypeCarburant.HYBRIDE, CategorieVoiture.SUV)
    ag.ajouter_voiture(v1)
    ag.ajouter_voiture(v2)
    ag.ajouter_voiture(v3)

    c = Client(1, "Sara", "El Amrani", "0612345678", "sara@example.com", "MA-2022-01", date.today() - timedelta(days=500))
    e = Employe(2, "Omar", "Tazi", "0600112233", "omar@rentcar.ma", "EMP-001", "Agent")
    ass = Assurance(1, "Standard", 0.0)
    ag.ajouter_client(c)
    ag.ajouter_employe(e)
    ag.ajouter_assurance(ass)

    # 3 locations : 1 active, 1 terminée, 1 annulée
    l1 = ag.creer_location(c, v1, e, date(2027, 1, 1), date(2027, 1, 2), assurance=ass)   # 2j * 200 = 400 (TERMINEE)
    ag.enregistrer_retour(l1.reference, date(2027, 1, 2), "OK", "Bon état")

    ag.creer_location(c, v1, e, date(2027, 1, 5), date(2027, 1, 7), assurance=ass)        # 3j * 200 = 600 (ACTIVE)

    l3 = ag.creer_location(c, v3, e, date(2027, 1, 10), date(2027, 1, 11), assurance=ass) # 2j * 500 = 1000 (ANNULEE)
    ag.annuler_location(l3.reference)

    return ag


def test_numpy_calculs_et_lecture_seule():
    ag = creer_agence_analyse()
    avant_locs = [(l.reference, l.montant_total, l.statut) for l in ag.lister_locations()]
    avant_voitures = [(v.immatriculation, v.prix_journalier) for v in ag.lister_voitures()]

    stats_loc = analyse.calculer_statistiques_locations(ag.lister_locations())
    assert stats_loc["nombre_locations"] == 3
    assert stats_loc["montant_total"] == 2000.0   # 400 + 600 + 1000
    assert stats_loc["montant_moyen"] == 666.67
    assert stats_loc["montant_max"] == 1000.0
    assert stats_loc["montant_min"] == 400.0

    stats_v = analyse.calculer_statistiques_voitures(ag.lister_voitures())
    assert stats_v["nombre_voitures"] == 3
    assert stats_v["prix_moyen"] == 333.33        # (200 + 300 + 500) / 3
    assert stats_v["prix_max"] == 500.0
    assert stats_v["prix_min"] == 200.0

    # Aucun objet métier ne doit avoir été modifié
    apres_locs = [(l.reference, l.montant_total, l.statut) for l in ag.lister_locations()]
    apres_voitures = [(v.immatriculation, v.prix_journalier) for v in ag.lister_voitures()]
    assert avant_locs == apres_locs
    assert avant_voitures == apres_voitures


def test_pandas_dataframes_et_regroupements():
    ag = creer_agence_analyse()

    df_loc = analyse.creer_dataframe_locations(ag.lister_locations())
    assert df_loc.shape == (3, 6)
    assert len(df_loc.head(2)) == 2

    df_v = analyse.creer_dataframe_voitures(ag.lister_voitures())
    assert df_v.shape == (3, 6)

    rep_statuts = {x["statut"]: x["nombre"] for x in analyse.analyser_locations_par_statut(ag.lister_locations())}
    assert rep_statuts == {"ACTIVE": 1, "TERMINEE": 1, "ANNULEE": 1}

    rep_cat = {x["categorie"]: x["nombre"] for x in analyse.analyser_voitures_par_categorie(ag.lister_voitures())}
    assert rep_cat["ECONOMIQUE"] == 1
    assert rep_cat["BERLINE"] == 1
    assert rep_cat["SUV"] == 1
    assert rep_cat["LUXE"] == 0
    assert rep_cat["UTILITAIRE"] == 0

    par_voiture = {x["immatriculation"]: x["nombre_locations"] for x in analyse.analyser_locations_par_voiture(ag.lister_locations())}
    assert par_voiture["111-A-1"] == 2
    assert par_voiture["333-C-1"] == 1


def test_donnees_vides_et_generation_graphiques():
    ag_vide = Agence(2, "VideRent", "Tanger", "0539111111")
    with tempfile.TemporaryDirectory() as tmp:
        res_vide = analyse.executer_analyse_complete(ag_vide, dossier_sortie=tmp)
        assert res_vide["stats_locations"]["nombre_locations"] == 0
        assert res_vide["stats_locations"]["montant_total"] == 0.0
        assert res_vide["stats_locations"]["montant_moyen"] == 0.0
        assert res_vide["stats_voitures"]["nombre_voitures"] == 0
        assert res_vide["stats_voitures"]["prix_moyen"] == 0.0
        assert res_vide["graphiques"] == {"statuts": None, "categories": None, "voitures": None}

        ag = creer_agence_analyse()
        res = analyse.executer_analyse_complete(ag, dossier_sortie=tmp)
        for cle, nom_fichier in (
            ("statuts", "locations_par_statut.png"),
            ("categories", "voitures_par_categorie.png"),
            ("voitures", "locations_par_voiture.png"),
        ):
            assert res["graphiques"][cle] == f"graphiques/{nom_fichier}"
            chemin = Path(tmp) / nom_fichier
            assert chemin.exists() and chemin.stat().st_size > 0

        # Si l'agence redevient vide, les anciens PNG obsolètes doivent être supprimés
        res_apres_vide = analyse.executer_analyse_complete(ag_vide, dossier_sortie=tmp)
        assert res_apres_vide["graphiques"] == {"statuts": None, "categories": None, "voitures": None}
        for nom_fichier in (
            "locations_par_statut.png",
            "voitures_par_categorie.png",
            "locations_par_voiture.png",
        ):
            assert not (Path(tmp) / nom_fichier).exists(), f"Ancien PNG non supprimé : {nom_fichier}"


def _sha256(chemin):
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def test_actualisation_reelle_png_et_anti_cache():
    """Vérifie que chaque opération modifie réellement le contenu binaire des PNG."""
    with tempfile.TemporaryDirectory() as tmp:
        chemin_db = Path(tmp) / "refresh_test.db"
        dossier_png = Path(tmp) / "graphiques"
        dossier_png.mkdir(parents=True, exist_ok=True)

        ancienne_agence = api_module.agence
        ancienne_fn = api_module.actualiser_graphiques
        try:
            api_module.agence = api_module.initialiser_agence(
                chemin_db=chemin_db, utiliser_db=True
            )
            api_module.actualiser_graphiques = lambda: analyse.executer_analyse_complete(
                api_module.agence, dossier_sortie=dossier_png
            )
            cli = api_module.app.test_client()

            p_statuts = dossier_png / "locations_par_statut.png"
            p_cat = dossier_png / "voitures_par_categorie.png"
            p_voi = dossier_png / "locations_par_voiture.png"

            # 1. État initial + en-têtes anti-cache + versions ?v= distinctes sur /ui/analyse
            rep_dash = cli.get("/")
            assert "no-store" in rep_dash.headers.get("Cache-Control", "")
            assert "btn-refresh-analytics" in rep_dash.get_data(as_text=True)
            assert "plotly.min.js" in rep_dash.get_data(as_text=True)
            rep1 = cli.get("/ui/analyse")
            rep2 = cli.get("/ui/analyse")
            v1 = re.findall(r"locations_par_statut\.png\?v=(\d+)", rep1.get_data(as_text=True))
            v2 = re.findall(r"locations_par_statut\.png\?v=(\d+)", rep2.get_data(as_text=True))
            assert v1 and v2 and v1[0] != v2[0], "Les paramètres ?v= doivent changer à chaque chargement"

            h_stat_0 = _sha256(p_statuts)
            h_cat_0 = _sha256(p_cat)
            h_voi_0 = _sha256(p_voi)

            # 2. Ajout d'une voiture LUXE -> voitures_par_categorie.png change
            assert cli.post("/voitures", json={
                "immatriculation": "99999-L-1", "marque": "Audi", "modele": "A6",
                "annee": 2025, "prix_journalier": 700, "nombre_places": 5,
                "type_carburant": "HYBRIDE", "categorie": "LUXE",
            }).status_code == 201
            h_cat_1 = _sha256(p_cat)
            assert h_cat_1 != h_cat_0, "Ajout voiture n'a pas mis à jour voitures_par_categorie.png"

            # 3. Modification de catégorie (LUXE -> UTILITAIRE) -> PNG change encore
            assert cli.put("/voitures/99999-L-1", json={"categorie": "UTILITAIRE"}).status_code == 200
            h_cat_2 = _sha256(p_cat)
            assert h_cat_2 != h_cat_1, "Modification voiture n'a pas mis à jour voitures_par_categorie.png"

            # 4. Création d'une location -> statuts & locations_par_voiture changent
            rep_loc = cli.post("/locations", json={
                "id_client": 1, "immatriculation": "99999-L-1", "matricule_employe": "EMP-001",
                "date_debut": "2027-04-01", "date_fin": "2027-04-03", "id_assurance": 1,
            })
            assert rep_loc.status_code == 201
            ref_loc = rep_loc.get_json()["reference"]
            h_stat_1 = _sha256(p_statuts)
            h_voi_1 = _sha256(p_voi)
            assert h_stat_1 != h_stat_0, "Création location n'a pas mis à jour locations_par_statut.png"
            assert h_voi_1 != h_voi_0, "Création location n'a pas mis à jour locations_par_voiture.png"

            # 5. Enregistrement d'un retour -> locations_par_statut.png change
            assert cli.post(f"/locations/{ref_loc}/retour", json={
                "date_retour": "2027-04-03", "etat_vehicule": "Excellent", "observations": "RAS",
            }).status_code == 201
            h_stat_2 = _sha256(p_statuts)
            assert h_stat_2 != h_stat_1, "Retour n'a pas mis à jour locations_par_statut.png"

            # 6. Création puis annulation d'une location -> locations_par_statut.png change
            rep_loc2 = cli.post("/locations", json={
                "id_client": 2, "immatriculation": "12345-A-1", "matricule_employe": "EMP-001",
                "date_debut": "2027-05-01", "date_fin": "2027-05-02", "id_assurance": 1,
            })
            assert rep_loc2.status_code == 201
            ref_loc2 = rep_loc2.get_json()["reference"]
            h_stat_3 = _sha256(p_statuts)
            assert h_stat_3 != h_stat_2
            assert cli.post(f"/locations/{ref_loc2}/annuler").status_code == 200
            h_stat_4 = _sha256(p_statuts)
            assert h_stat_4 != h_stat_3, "Annulation n'a pas mis à jour locations_par_statut.png"

            # 7. Modification externe directe dans SQLite -> rechargée par GET /analyse
            conn = sqlite3.connect(chemin_db)
            try:
                conn.execute(
                    "INSERT INTO voitures (immatriculation, id_agence, marque, modele, annee, "
                    "prix_journalier, disponible, nombre_places, type_carburant, categorie) "
                    "VALUES ('88888-S-1', 1, 'Tesla', 'Model 3', 2025, 650.0, 1, 5, 'ELECTRIQUE', 'LUXE')"
                )
                conn.commit()
            finally:
                conn.close()

            rep_an = cli.get("/analyse")
            assert rep_an.status_code == 200
            assert "no-store" in rep_an.headers.get("Cache-Control", "")
            donnees = rep_an.get_json()
            assert donnees["stats_voitures"]["nombre_voitures"] == 6
            h_cat_3 = _sha256(p_cat)
            assert h_cat_3 != h_cat_2, "Modification directe SQLite non reflétée dans le PNG"
        finally:
            api_module.agence = ancienne_agence
            api_module.actualiser_graphiques = ancienne_fn


def test_routes_flask_analyse_et_images():
    with tempfile.TemporaryDirectory() as tmp:
        api_module.agence = api_module.initialiser_agence(
            chemin_db=Path(tmp) / "analyse_test.db", utiliser_db=True
        )
        cli = api_module.app.test_client()

        # Dashboard intègre les 3 graphiques interactifs Plotly.js localement (sans CDN)
        rep_dash = cli.get("/")
        assert rep_dash.status_code == 200
        html_dash = rep_dash.get_data(as_text=True)
        assert "Analyses et visualisations interactives" in html_dash
        assert "plotly.min.js" in html_dash
        assert "cdn.plot.ly" not in html_dash
        assert "chart-statuts" in html_dash
        assert "chart-categories" in html_dash
        assert "chart-voitures" in html_dash

        rep_html = cli.get("/ui/analyse")
        assert rep_html.status_code == 200
        html = rep_html.get_data(as_text=True)
        assert "locations_par_statut.png" in html
        assert "voitures_par_categorie.png" in html
        assert "locations_par_voiture.png" in html

        # Les 3 images PNG doivent être servies correctement par Flask sans cache
        for img in ("locations_par_statut.png", "voitures_par_categorie.png", "locations_par_voiture.png"):
            with cli.get(f"/static/graphiques/{img}") as r:
                assert r.status_code == 200
                assert r.content_type == "image/png"
                assert "no-store" in r.headers.get("Cache-Control", "")

        rep_json = cli.get("/analyse")
        assert rep_json.status_code == 200
        donnees = rep_json.get_json()
        assert donnees["stats_locations"]["nombre_locations"] == 2
        assert donnees["stats_voitures"]["nombre_voitures"] == 4
        assert "graphiques_interactifs" in donnees
        assert donnees["graphiques_interactifs"]["statuts"]["total"] == 2
        assert donnees["graphiques_interactifs"]["categories"]["total"] == 4
        assert donnees["graphiques_interactifs"]["voitures"]["total"] == 2


def test_architecture_uml_intacte():
    for nom_classe in (
        "Personne", "Client", "Employe", "Voiture", "Assurance",
        "OptionLocation", "LigneOption", "Location", "Facture", "Retour",
    ):
        assert hasattr(models, nom_classe), f"Classe manquante : {nom_classe}"
    assert hasattr(agence_module, "Agence")
    for nom_enum in ("StatutLocation", "TypeCarburant", "CategorieVoiture"):
        assert hasattr(models, nom_enum), f"Enum manquante : {nom_enum}"
    assert not hasattr(models, "Vehicule")


if __name__ == "__main__":
    test_numpy_calculs_et_lecture_seule()
    test_pandas_dataframes_et_regroupements()
    test_donnees_vides_et_generation_graphiques()
    test_actualisation_reelle_png_et_anti_cache()
    test_routes_flask_analyse_et_images()
    test_architecture_uml_intacte()
    print("test_analyse.py : tous les tests passent !")
