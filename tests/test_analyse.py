"""Tests du module d'analyse (NumPy, Pandas, Matplotlib) et de la route Flask.

Lancement : python tests/test_analyse.py
"""

from datetime import date, timedelta
from pathlib import Path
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
    ag.ajouter_client(c)
    ag.ajouter_employe(e)

    # 3 locations : 1 active, 1 terminée, 1 annulée
    l1 = ag.creer_location(c, v1, e, date(2027, 1, 1), date(2027, 1, 2))   # 2j * 200 = 400 (TERMINEE)
    ag.enregistrer_retour(l1.reference, date(2027, 1, 2), "OK", "Bon état")

    ag.creer_location(c, v1, e, date(2027, 1, 5), date(2027, 1, 7))        # 3j * 200 = 600 (ACTIVE)

    l3 = ag.creer_location(c, v3, e, date(2027, 1, 10), date(2027, 1, 11)) # 2j * 500 = 1000 (ANNULEE)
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


def test_routes_flask_analyse_et_images():
    api_module.agence = api_module.initialiser_agence()
    cli = api_module.app.test_client()

    rep_html = cli.get("/ui/analyse")
    assert rep_html.status_code == 200
    html = rep_html.get_data(as_text=True)
    assert "locations_par_statut.png" in html
    assert "voitures_par_categorie.png" in html
    assert "locations_par_voiture.png" in html

    # Les 3 images PNG doivent être servies correctement par Flask
    for img in ("locations_par_statut.png", "voitures_par_categorie.png", "locations_par_voiture.png"):
        r = cli.get(f"/static/graphiques/{img}")
        assert r.status_code == 200
        assert r.content_type == "image/png"

    rep_json = cli.get("/analyse")
    assert rep_json.status_code == 200
    donnees = rep_json.get_json()
    assert donnees["stats_locations"]["nombre_locations"] == 2
    assert donnees["stats_voitures"]["nombre_voitures"] == 4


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
    test_routes_flask_analyse_et_images()
    test_architecture_uml_intacte()
    print("test_analyse.py : tous les tests passent !")
