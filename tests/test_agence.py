"""Tests des règles métier de la classe Agence (agence.py).

Lancement : python tests/test_agence.py
"""

from datetime import date, timedelta
from pathlib import Path
import sys

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from agence import Agence
from models import (
    Assurance,
    CategorieVoiture,
    Client,
    Employe,
    OptionLocation,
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


def creer_agence_test():
    ag = Agence(1, "TestRent", "Tétouan", "0539000000")
    v = Voiture("12345-A-1", "Dacia", "Sandero", 2023, 250.0, 5, TypeCarburant.ESSENCE, CategorieVoiture.ECONOMIQUE)
    c = Client(1, "El Amrani", "Sara", "0612345678", "sara@example.com", "MA-2022-01", date.today() - timedelta(days=500))
    e = Employe(2, "Tazi", "Omar", "0600112233", "omar@rentcar.ma", "EMP-001", "Agent")
    ass = Assurance(1, "Standard", 40.0)
    opt = OptionLocation(1, "GPS", "journalier", 30.0)
    ag.ajouter_voiture(v)
    ag.ajouter_client(c)
    ag.ajouter_employe(e)
    ag.ajouter_assurance(ass)
    ag.ajouter_option(opt)
    return ag, c, v, e, ass, opt


def test_unicite_et_modifications():
    ag, c, v, e, ass, opt = creer_agence_test()

    # Doublons refusés
    assert leve(RuntimeError, ag.ajouter_voiture, Voiture("12345-a-1", "Renault", "Clio", 2024, 300, 5, "DIESEL", "BERLINE"))
    assert leve(RuntimeError, ag.ajouter_client, Client(10, "Autre", "A", "0600000000", "a@b.com", "MA-2022-01", date(2022, 1, 1)))
    assert leve(RuntimeError, ag.ajouter_employe, Employe(11, "Autre", "B", "0600000000", "b@b.com", "emp-001", "Agent"))

    # Modifications autorisées
    ag.modifier_voiture("12345-a-1", prix_journalier=275.0, categorie="BERLINE")
    assert ag.chercher_voiture("12345-A-1").prix_journalier == 275.0
    ag.modifier_client(c.id, telephone="0699999999")
    assert ag.chercher_client(c.id).telephone == "0699999999"
    ag.modifier_employe(e.matricule, poste="Responsable")
    assert ag.chercher_employe("EMP-001").poste == "Responsable"
    ag.modifier_assurance(ass.id_assurance, prix_journalier=50.0)
    ag.modifier_option(opt.id_option, prix=35.0)
    assert ag.chercher_assurance(ass.id_assurance).prix_journalier == 50.0
    assert ag.chercher_option(opt.id_option).prix == 35.0


def test_chevauchements_permis_et_inconnus():
    ag, c, v, e, _, _ = creer_agence_test()
    d1, d2 = date(2026, 12, 20), date(2026, 12, 22)
    ag.creer_location(c, v, e, d1, d2)
    ag.creer_location(c, v, e, date(2026, 12, 23), date(2026, 12, 25))

    # Chevauchements refusés
    assert leve(RuntimeError, ag.creer_location, c, v, e, date(2026, 12, 21), date(2026, 12, 24))
    assert leve(RuntimeError, ag.creer_location, c, v, e, date(2026, 12, 22), date(2026, 12, 23))

    # Dates inversées refusées
    assert leve(ValueError, ag.creer_location, c, v, e, date(2026, 12, 30), date(2026, 12, 25))

    # Permis invalide refusé
    c_bad = Client(9, "Bad", "Permis", "0600000000", "bad@example.com", "MA-2099", date.today() + timedelta(days=30))
    ag.ajouter_client(c_bad)
    assert leve(ValueError, ag.creer_location, c_bad, v, e, date(2027, 1, 1), date(2027, 1, 3))

    # Employé inconnu refusé
    e_ext = Employe(99, "Ext", "E", "0600000000", "ext@example.com", "EMP-999", "Agent")
    assert leve(LookupError, ag.creer_location, c, v, e_ext, date(2027, 1, 1), date(2027, 1, 3))


def test_facture_retour_annulation_et_stats():
    ag, c, v, e, ass, opt = creer_agence_test()
    today = date.today()

    loc = ag.creer_location(
        c, v, e, today, today + timedelta(days=2),
        mode_paiement="Carte", assurance=ass, options=[(opt, 1)],
    )
    assert v.disponible is False
    assert loc.montant_total == 960.0

    # Facture unique (doublon refusé)
    fact = ag.generer_facture(loc.reference)
    assert fact.montant_total == 960.0
    assert leve(RuntimeError, ag.generer_facture, loc.reference)

    # Retour unique (libère la voiture + termine la location + conserve historique)
    ret = ag.enregistrer_retour(loc.reference, today, "Impeccable", "Excellent")
    assert ret.id_retour == 1
    assert loc.statut == StatutLocation.TERMINEE
    assert v.disponible is True
    assert leve(RuntimeError, ag.enregistrer_retour, loc.reference, today, "Bis", "Bon état")

    # Nouvelle location possible puis annulable
    loc2 = ag.creer_location(c, v, e, today, today + timedelta(days=1))
    ag.annuler_location(loc2.reference)
    assert loc2.statut == StatutLocation.ANNULEE
    assert v.disponible is True

    # Historique & statistiques réelles
    assert len(ag.historique_client(c.id)) == 2
    stats = ag.statistiques()
    assert stats["total_voitures"] == 1
    assert stats["voitures_disponibles"] == 1
    assert stats["total_employes"] == 1
    assert stats["total_factures"] == 1
    assert stats["total_retours"] == 1
    assert stats["locations_terminees"] == 1
    assert stats["locations_annulees"] == 1
    assert stats["revenus_calcules"] == 960.0  # exclut la location annulée


if __name__ == "__main__":
    test_unicite_et_modifications()
    test_chevauchements_permis_et_inconnus()
    test_facture_retour_annulation_et_stats()
    print("test_agence.py : tous les tests passent !")
