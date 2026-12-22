"""Tests complets de l'API REST Flask et des 9 pages web du dashboard.

Lancement : python tests/test_api.py
"""

from datetime import date, timedelta
from pathlib import Path
import sys

import tempfile

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

import app as api_module


_TMP_DIRS = []


def client_http():
    tmp = tempfile.TemporaryDirectory()
    _TMP_DIRS.append(tmp)
    chemin_db = Path(tmp.name) / "api_test.db"
    api_module.agence = api_module.initialiser_agence(chemin_db=chemin_db, utiliser_db=True)
    return api_module.app.test_client()


def test_pages_html_et_enums():
    cli = client_http()
    for url in (
        "/", "/ui/voitures", "/ui/clients", "/ui/employes",
        "/ui/locations", "/ui/assurances-options", "/ui/retours",
        "/ui/factures", "/ui/historique", "/static/style.css", "/static/app.js",
    ):
        assert cli.get(url).status_code == 200, f"Échec GET {url}"

    # Vérifications UI demandées (ordre dashboard + Plotly.js local sans CDN)
    html_dash = cli.get("/").get_data(as_text=True)
    assert "/ui/analyse" not in html_dash  # onglet Analyse retiré du menu latéral
    assert "plotly.min.js" in html_dash
    assert "cdn.plot.ly" not in html_dash
    assert "locations_par_statut.png" not in html_dash
    assert "chart-statuts" in html_dash
    assert "chart-categories" in html_dash
    assert "chart-voitures" in html_dash
    assert "données réinitialisées" not in html_dash
    assert "Stockage en mémoire" not in html_dash

    # Ordre strict des 4 sections du dashboard
    pos_kpi = html_dash.index("Statistiques et indicateurs clés")
    pos_charts = html_dash.index("Analyses et visualisations interactives")
    pos_locs = html_dash.index("Dernières locations")
    pos_fleet = html_dash.index("État du parc automobile")
    assert pos_kpi < pos_charts < pos_locs < pos_fleet

    html_voitures = cli.get("/ui/voitures").get_data(as_text=True)
    assert "Ajoutez, modifiez, recherchez et filtrez" not in html_voitures
    assert "page-subtitle" not in html_voitures

    assert cli.get("/static/plotly.min.js").status_code == 200

    enums = cli.get("/enums").get_json()
    assert enums["StatutLocation"] == ["ACTIVE", "TERMINEE", "ANNULEE"]
    assert "UTILITAIRE" in enums["CategorieVoiture"]
    assert "ELECTRIQUE" in enums["TypeCarburant"]


def test_stats_initiales():
    cli = client_http()
    s = cli.get("/stats").get_json()
    assert s["total_voitures"] == 4
    assert s["voitures_disponibles"] == 3
    assert s["voitures_louees"] == 1
    assert s["total_clients"] == 2
    assert s["total_employes"] == 2
    assert s["locations_actives"] == 1
    assert s["locations_terminees"] == 1
    assert s["total_factures"] == 2
    assert s["total_retours"] == 1


def test_voitures_clients_employes_crud_et_erreurs():
    cli = client_http()

    # Voiture : ajout, conflit, modification, filtre
    payload_v = {
        "immatriculation": "77889-e-1",
        "marque": "Toyota",
        "modele": "Corolla",
        "annee": 2024,
        "prix_journalier": 350,
        "nombre_places": 5,
        "type_carburant": "HYBRIDE",
        "categorie": "BERLINE",
    }
    assert cli.post("/voitures", json=payload_v).status_code == 201
    assert cli.post("/voitures", json=payload_v).status_code == 409
    assert cli.put("/voitures/77889-E-1", json={"prix_journalier": 380}).status_code == 200
    assert cli.get("/voitures/77889-e-1").get_json()["prix_journalier"] == 380.0
    assert cli.post("/voitures", json=dict(payload_v, immatriculation="1-X-1", prix_journalier=-10)).status_code == 400
    # Suppression d'une voiture non louée -> 200, voiture dans l'historique -> 409
    assert cli.delete("/voitures/77889-E-1").status_code == 200
    assert cli.delete("/voitures/44556-D-1").status_code == 409
    assert cli.delete("/voitures/INCONNUE").status_code == 404

    # Client : ajout, historique, ID invalide -> 400
    assert cli.get("/clients/abc").status_code == 400
    assert cli.get("/clients/999").status_code == 404
    rep_c = cli.post("/clients", json={
        "nom": "Idrissi", "prenom": "Amina", "telephone": "0611223344",
        "email": "amina@example.com", "numero_permis": "MA-2023-5555",
        "date_obtention_permis": (date.today() - timedelta(days=400)).isoformat(),
    })
    assert rep_c.status_code == 201
    id_c = rep_c.get_json()["id"]
    assert cli.put(f"/clients/{id_c}", json={"telephone": "0699001122"}).status_code == 200

    # Employé : ajout, conflit matricule, modification
    payload_e = {
        "nom": "Alaoui", "prenom": "Karim", "telephone": "0655443322",
        "email": "karim@rentcar.ma", "matricule": "EMP-003", "poste": "Agent d'accueil",
    }
    assert cli.post("/employes", json=payload_e).status_code == 201
    assert cli.post("/employes", json=payload_e).status_code == 409
    assert cli.put("/employes/emp-003", json={"poste": "Superviseur"}).status_code == 200
    assert cli.get("/employes/EMP-999").status_code == 404


def test_assurances_options_et_erreurs_types_locations():
    cli = client_http()

    # Assurance & Option CRUD
    ra = cli.post("/assurances", json={"nom": "Zen", "prix_journalier": 60})
    assert ra.status_code == 201
    ida = ra.get_json()["id_assurance"]
    assert cli.put(f"/assurances/{ida}", json={"prix_journalier": 65}).status_code == 200

    ro = cli.post("/options", json={"nom": "Wi-Fi", "mode_tarification": "journalier", "prix": 20})
    assert ro.status_code == 201
    ido = ro.get_json()["id_option"]
    assert cli.put(f"/options/{ido}", json={"prix": 25}).status_code == 200

    # Aucun type JSON invalide ne doit provoquer HTTP 500 sur POST /locations
    d1, d2 = "2027-02-01", "2027-02-03"
    for bad_id in ("1", ["1"], {"id": 1}, None, True):
        assert cli.post("/locations", json={
            "id_client": bad_id, "immatriculation": "12345-A-1",
            "matricule_employe": "EMP-001", "date_debut": d1, "date_fin": d2,
        }).status_code == 400
    for bad_str in (123, ["12345-A-1"], {"p": 1}, "", None):
        assert cli.post("/locations", json={
            "id_client": 1, "immatriculation": bad_str,
            "matricule_employe": "EMP-001", "date_debut": d1, "date_fin": d2,
        }).status_code == 400
        assert cli.post("/locations", json={
            "id_client": 1, "immatriculation": "12345-A-1",
            "matricule_employe": bad_str, "date_debut": d1, "date_fin": d2,
        }).status_code == 400

    # Assurance obligatoire sur POST /locations
    assert cli.post("/locations", json={
        "id_client": 1, "immatriculation": "12345-A-1",
        "matricule_employe": "EMP-001", "date_debut": d1, "date_fin": d2,
    }).status_code == 400
    assert cli.post("/locations", json={
        "id_client": 1, "immatriculation": "12345-A-1",
        "matricule_employe": "EMP-001", "date_debut": d1, "date_fin": d2,
        "id_assurance": "",
    }).status_code == 400

    # Permis invalide (date future) -> 400
    rep_permis = cli.post("/clients", json={
        "nom": "Test", "prenom": "Expire", "telephone": "0600000099",
        "email": "expire@example.com", "numero_permis": "MA-2099-0001",
        "date_obtention_permis": (date.today() + timedelta(days=30)).isoformat(),
    })
    assert rep_permis.status_code == 201
    id_expire = rep_permis.get_json()["id"]
    assert cli.post("/locations", json={
        "id_client": id_expire, "immatriculation": "12345-A-1",
        "matricule_employe": "EMP-001", "date_debut": d1, "date_fin": d2,
        "id_assurance": 1,
    }).status_code == 400

    # Ressources inexistantes -> 404
    assert cli.post("/locations", json={
        "id_client": 1, "immatriculation": "12345-A-1",
        "matricule_employe": "EMP-999", "date_debut": d1, "date_fin": d2,
        "id_assurance": 1,
    }).status_code == 404
    assert cli.post("/locations", json={
        "id_client": 1, "immatriculation": "12345-A-1",
        "matricule_employe": "EMP-001", "date_debut": d1, "date_fin": d2,
        "id_assurance": 1,
        "options": [{"id_option": 999, "quantite": 1}],
    }).status_code == 404


def test_scenario_demonstration_complet():
    """Rejoue le scénario complet de soutenance de bout en bout."""
    cli = client_http()

    # Créer une location complète (voiture libre + assurance + GPS)
    rep = cli.post("/locations", json={
        "id_client": 1,
        "immatriculation": "12345-A-1",
        "matricule_employe": "EMP-001",
        "date_debut": "2027-03-10",
        "date_fin": "2027-03-12",
        "mode_paiement": "Carte",
        "id_assurance": 1,
        "options": [{"id_option": 1, "quantite": 1}],
    })
    assert rep.status_code == 201
    loc = rep.get_json()
    ref = loc["reference"]
    assert loc["duree"] == 3
    assert loc["montant_total"] == 960.0  # (250 + 40 + 30) * 3

    # Statut dynamique Réservée visible sur /voitures
    v_res = cli.get("/voitures/12345-A-1").get_json()
    assert v_res["statut"] == "Réservée"
    assert len(cli.get("/voitures?statut=Réservée").get_json()) == 1

    # Modification autorisée avant facturation (PUT /locations/<ref>)
    rep_mod = cli.put(f"/locations/{ref}", json={
        "date_fin": "2027-03-13",
        "id_assurance": 1,
        "mode_paiement": "Virement",
    })
    assert rep_mod.status_code == 200
    assert rep_mod.get_json()["duree"] == 4
    assert rep_mod.get_json()["montant_total"] == (250 + 40 + 30) * 4

    # Conflit de chevauchement -> 409
    assert cli.post("/locations", json={
        "id_client": 2, "immatriculation": "12345-A-1",
        "matricule_employe": "EMP-001", "date_debut": "2027-03-11", "date_fin": "2027-03-14",
        "id_assurance": 1,
    }).status_code == 409

    # Générer la facture unique (201 puis 409) + page A4 imprimable
    assert cli.post(f"/locations/{ref}/facture").status_code == 201
    assert cli.post(f"/locations/{ref}/facture").status_code == 409
    fact_json = cli.get(f"/factures/{ref}").get_json()
    assert fact_json["montant_total"] == (250 + 40 + 30) * 4
    assert fact_json["agence"]["nom"] == "RentCar Manager"

    # Modification refusée après facturation -> 409
    assert cli.put(f"/locations/{ref}", json={"mode_paiement": "Carte"}).status_code == 409

    # Vue facture A4 imprimable
    rep_print = cli.get(f"/ui/factures/{ref}")
    assert rep_print.status_code == 200
    html_print = rep_print.get_data(as_text=True)
    assert "Merci pour votre confiance" in html_print
    assert "Imprimer la facture" in html_print
    assert "Sara El Amrani" in html_print

    # Enregistrer le retour unique (201 puis 409)
    rr = cli.post(f"/locations/{ref}/retour", json={
        "date_retour": "2027-03-13",
        "etat_vehicule": "Bon état",
        "observations": "RAS",
    })
    assert rr.status_code == 201
    assert cli.post(f"/locations/{ref}/retour", json={}).status_code == 409
    assert cli.get(f"/locations/{ref}").get_json()["statut"] == "TERMINEE"
    assert cli.get(f"/retours/{ref}").status_code == 200

    # Suppressions protégées (409) vs libres (200) vs introuvables (404)
    assert cli.delete("/clients/1").status_code == 409
    assert cli.delete("/employes/EMP-001").status_code == 409
    assert cli.delete("/assurances/1").status_code == 409
    assert cli.delete("/options/1").status_code == 409
    assert cli.delete("/clients/999").status_code == 404
    assert cli.delete("/employes/EMP-999").status_code == 404
    assert cli.delete("/assurances/999").status_code == 404
    assert cli.delete("/options/999").status_code == 404

    id_c_libre = cli.post("/clients", json={
        "nom": "Temp", "prenom": "Client", "telephone": "0600123456",
        "email": "temp@example.com", "numero_permis": "MA-2025-8888",
        "date_obtention_permis": (date.today() - timedelta(days=100)).isoformat(),
    }).get_json()["id"]
    assert cli.delete(f"/clients/{id_c_libre}").status_code == 200
    assert cli.post("/employes", json={
        "nom": "Temp", "prenom": "Emp", "telephone": "0600123457",
        "email": "tempemp@rentcar.ma", "matricule": "EMP-099", "poste": "Agent",
    }).status_code == 201
    assert cli.delete("/employes/EMP-099").status_code == 200
    id_a_libre = cli.post("/assurances", json={"nom": "TempAss", "prix_journalier": 20}).get_json()["id_assurance"]
    assert cli.delete(f"/assurances/{id_a_libre}").status_code == 200
    id_o_libre = cli.post("/options", json={"nom": "TempOpt", "mode_tarification": "forfait", "prix": 40}).get_json()["id_option"]
    assert cli.delete(f"/options/{id_o_libre}").status_code == 200


if __name__ == "__main__":
    test_pages_html_et_enums()
    test_stats_initiales()
    test_voitures_clients_employes_crud_et_erreurs()
    test_assurances_options_et_erreurs_types_locations()
    test_scenario_demonstration_complet()
    print("test_api.py : tous les tests passent !")
