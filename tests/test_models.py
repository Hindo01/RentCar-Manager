"""Tests unitaires des modèles métier (models.py) — 11 classes (10 ici) & 3 Enum.

Lancement : python tests/test_models.py
"""

from datetime import date, timedelta
from pathlib import Path
import sys

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

import models
from models import (
    Assurance,
    CategorieVoiture,
    Client,
    Employe,
    Facture,
    LigneOption,
    Location,
    OptionLocation,
    Personne,
    Retour,
    StatutLocation,
    TypeCarburant,
    Voiture,
)


def leve(type_erreur, action, *arguments):
    try:
        action(*arguments)
    except type_erreur:
        return True
    return False


def test_aucune_classe_interdite():
    assert not hasattr(models, "Vehicule")
    assert not hasattr(models, "ConflitError")


def test_trois_enumerations():
    assert [m.value for m in StatutLocation] == ["ACTIVE", "TERMINEE", "ANNULEE"]
    assert [m.value for m in TypeCarburant] == ["ESSENCE", "DIESEL", "HYBRIDE", "ELECTRIQUE"]
    assert [m.value for m in CategorieVoiture] == ["ECONOMIQUE", "BERLINE", "SUV", "LUXE", "UTILITAIRE"]


def test_heritage_personne_client_employe():
    p = Personne(1, "Alami", "Hassan", "0600000001", "hassan@example.com")
    assert p.afficher_role() == "Personne"
    assert p.nom_complet() == "Hassan Alami"

    dt_ok = date.today() - timedelta(days=500)
    c = Client(2, "El Amrani", "Sara", "0612345678", "sara@example.com", "ma-2022-01", dt_ok)
    assert isinstance(c, Personne)
    assert c.numero_permis == "MA-2022-01"
    assert c.afficher_role() == "Client"
    assert c.verifier_validite_permis() is True

    # Permis futur et permis expiré (> 10 ans)
    c_futur = Client(3, "Test", "Futur", "0600000002", "f@example.com", "MA-9999", date.today() + timedelta(days=5))
    assert c_futur.verifier_validite_permis() is False
    c_vieux = Client(4, "Test", "Vieux", "0600000003", "v@example.com", "MA-1990", date.today() - timedelta(days=4000))
    assert c_vieux.verifier_validite_permis() is False

    e = Employe(5, "Tazi", "Omar", "0600112233", "omar@rentcar.ma", "emp-001", "Agent")
    assert isinstance(e, Personne)
    assert e.matricule == "EMP-001"
    assert "Agent" in e.afficher_role()


def test_voiture_validations_et_encapsulation():
    v = Voiture("12345-a-1", "Dacia", "Sandero", 2023, 250, 5, "Essence", "Économique")
    assert v.immatriculation == "12345-A-1"
    assert v.type_carburant == TypeCarburant.ESSENCE
    assert v.categorie == CategorieVoiture.ECONOMIQUE
    assert v.disponible is True
    assert v.calculer_prix(3) == 750.0

    for bad in (-100, 0, True, float("nan"), float("inf"), float("-inf")):
        assert leve(ValueError, Voiture, "99-A-1", "X", "Y", 2024, bad, 5, "ESSENCE", "SUV")
        assert leve(ValueError, setattr, v, "prix_journalier", bad)

    assert leve(ValueError, Voiture, "99-A-1", "X", "Y", 1800, 200, 5, "ESSENCE", "SUV")
    assert leve(ValueError, Voiture, "99-A-1", "X", "Y", 2024, 200, 0, "ESSENCE", "SUV")
    assert leve(ValueError, Voiture, "99-A-1", "X", "Y", 2024, 200, 5, "GAZ", "SUV")
    assert leve(ValueError, Voiture, "99-A-1", "X", "Y", 2024, 200, 5, "ESSENCE", "MOTO")


def test_assurance_option_ligne_option():
    ass = Assurance(1, "Standard", 40)
    assert ass.prix_journalier == 40.0
    assert leve(ValueError, Assurance, 0, "Bad", 10)
    assert leve(ValueError, Assurance, 2, "Bad", -5)

    gps = OptionLocation(1, "GPS", "journalier", 30)
    cond = OptionLocation(2, "Conducteur +", "forfait", 150)
    assert leve(ValueError, OptionLocation, 3, "Bad", "mensuel", 10)

    l1 = LigneOption(gps, 1, 30, nb_jours=3)
    l2 = LigneOption(cond, 2, 150, nb_jours=3)
    assert l1.calculer_sous_total() == 90.0
    assert l2.calculer_sous_total() == 300.0
    assert leve(ValueError, LigneOption, gps, 0, 30, 3)


def test_location_tarifs_figes_facture_retour():
    c = Client(1, "El Amrani", "Sara", "0612345678", "sara@example.com", "MA-2022-01", date(2022, 1, 10))
    e = Employe(2, "Tazi", "Omar", "0600112233", "omar@rentcar.ma", "EMP-001", "Agent")
    v = Voiture("12345-A-1", "Dacia", "Sandero", 2023, 250.0, 5, TypeCarburant.ESSENCE, CategorieVoiture.ECONOMIQUE)
    ass = Assurance(1, "Standard", 40.0)
    gps = OptionLocation(1, "GPS", "journalier", 30.0)

    loc = Location(
        "loc-001", c, v, e, date(2026, 12, 10), date(2026, 12, 12),
        mode_paiement="Carte", assurance=ass,
    )
    loc.ajouter_option(gps, 1)
    assert loc.calculer_duree() == 3
    assert loc.calculer_montant_location() == 750.0
    assert loc.calculer_montant_assurance() == 120.0
    assert loc.calculer_montant_options() == 90.0
    assert loc.montant_total == 960.0

    # Historique financier préservé même si le catalogue change ensuite
    v.prix_journalier = 400.0
    ass.prix_journalier = 100.0
    gps.prix = 80.0
    assert loc.calculer_montant_total() == 960.0

    # Facture via @classmethod + default_factory
    f1 = Facture.depuis_location(loc)
    f2 = Facture("FAC-2", date.today(), 100, 0, 0, 100)
    assert f1.montant_total == 960.0
    assert len(f1.details_options) == 1
    assert f2.details_options == []

    # Retour valide
    ret = Retour(1, date(2026, 12, 12), "RAS", "Excellent", "LOC-001")
    assert ret.id_retour == 1

    # Transitions de statut protégées
    loc.terminer_location()
    assert loc.statut == StatutLocation.TERMINEE
    assert leve(RuntimeError, loc.terminer_location)
    assert leve(RuntimeError, loc.annuler_location)
    assert leve(RuntimeError, loc.confirmer_location)

    # Assurance obligatoire pour toute nouvelle location
    assert leve(ValueError, Location, "LOC-NO-ASS", c, v, e, date(2026, 12, 10), date(2026, 12, 12))

    # Permis invalide refusé
    c_bad = Client(3, "X", "Y", "0600000000", "x@y.com", "MA-2099", date(2099, 1, 1))
    assert leve(ValueError, Location, "LOC-002", c_bad, v, e, date(2026, 12, 10), date(2026, 12, 12), "Espèces", ass)


if __name__ == "__main__":
    test_aucune_classe_interdite()
    test_trois_enumerations()
    test_heritage_personne_client_employe()
    test_voiture_validations_et_encapsulation()
    test_assurance_option_ligne_option()
    test_location_tarifs_figes_facture_retour()
    print("test_models.py : tous les tests passent !")
