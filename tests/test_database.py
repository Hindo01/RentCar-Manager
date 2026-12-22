"""Tests complets de la persistance SQLite (`database.py` + `Agence`).

Lancement : python tests/test_database.py
Utilise uniquement des fichiers temporaires pour ne jamais polluer `rentcar.db`.
"""

from datetime import date, timedelta
from pathlib import Path
import sqlite3
import sys
import tempfile

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from agence import Agence
from database import BaseDeDonnees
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


def test_creation_tables_et_cles_etrangeres():
    with tempfile.TemporaryDirectory() as tmp:
        chemin = Path(tmp) / "test.db"
        db = BaseDeDonnees(chemin)
        assert chemin.exists()
        assert db.est_vide() is True

        conn = sqlite3.connect(chemin)
        try:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            attendues = {
                "agence", "personnes", "clients", "employes", "voitures",
                "assurances", "options_location", "locations",
                "lignes_options", "factures", "retours",
            }
            assert attendues.issubset(tables), f"Tables manquantes : {attendues - tables}"

            # Vérifie que les contraintes de clés étrangères bloquent un insert invalide
            conn.execute("PRAGMA foreign_keys = ON")
            assert leve(
                sqlite3.IntegrityError,
                conn.execute,
                "INSERT INTO clients (id_personne, numero_permis, date_obtention_permis) VALUES (999, 'MA-X', '2023-01-01')",
            )
        finally:
            conn.close()


def test_crud_et_persistance_apres_redemarrage():
    with tempfile.TemporaryDirectory() as tmp:
        chemin = Path(tmp) / "rentcar_test.db"
        today = date.today()

        # --- Session 1 : création des données ---
        db1 = BaseDeDonnees(chemin)
        ag1 = Agence(1, "RentCar Test", "Tétouan", "0539000000", db=db1)

        v1 = Voiture("11111-a-1", "Dacia", "Sandero", 2023, 250.0, 5, TypeCarburant.ESSENCE, CategorieVoiture.ECONOMIQUE)
        v2 = Voiture("22222-b-1", "Renault", "Clio 5", 2024, 300.0, 5, TypeCarburant.DIESEL, CategorieVoiture.BERLINE)
        ag1.ajouter_voiture(v1)
        ag1.ajouter_voiture(v2)
        ag1.modifier_voiture("11111-A-1", prix_journalier=275.0)
        assert ag1.chercher_voiture("11111-a-1").prix_journalier == 275.0

        c = Client(1, "El Amrani", "Sara", "0612345678", "sara@example.com", "MA-2022-01", today - timedelta(days=500))
        e = Employe(2, "Tazi", "Omar", "0600112233", "omar@rentcar.ma", "EMP-001", "Agent")
        ag1.ajouter_client(c)
        ag1.ajouter_employe(e)

        ass = Assurance(1, "Standard", 40.0)
        opt = OptionLocation(1, "GPS", "journalier", 30.0)
        ag1.ajouter_assurance(ass)
        ag1.ajouter_option(opt)

        # Location 1 : facture + retour
        loc1 = ag1.creer_location(
            c, v1, e, today - timedelta(days=2), today,
            mode_paiement="Carte", assurance=ass, options=[(opt, 1)],
        )
        # (275 + 40 + 30) * 3 = 1035.0
        assert loc1.montant_total == 1035.0
        ag1.generer_facture(loc1.reference)
        ag1.enregistrer_retour(loc1.reference, today, "Impeccable", "Excellent")

        # Suppression de v1 refusée (présente dans l'historique)
        assert leve(RuntimeError, ag1.supprimer_voiture, v1.immatriculation)
        # Suppression de v2 autorisée (aucune location)
        ag1.supprimer_voiture(v2.immatriculation)
        assert ag1.chercher_voiture(v2.immatriculation) is None

        # Doublons refusés
        assert leve(RuntimeError, ag1.ajouter_voiture, Voiture("11111-A-1", "X", "Y", 2024, 200, 5, "ESSENCE", "SUV"))
        assert db1.est_vide() is False

        # --- Session 2 : simulation d'un redémarrage complet ---
        db2 = BaseDeDonnees(chemin)
        ag2 = Agence(1, db=db2)
        db2.charger_agence(ag2)

        assert len(ag2.lister_voitures()) == 1
        v1_re = ag2.chercher_voiture("11111-A-1")
        assert v1_re is not None
        assert v1_re.prix_journalier == 275.0
        assert v1_re.disponible is True

        assert len(ag2.lister_clients()) == 1
        assert len(ag2.lister_employes()) == 1
        assert len(ag2.lister_assurances()) == 1
        assert len(ag2.lister_options()) == 1
        assert len(ag2.lister_locations()) == 1
        assert len(ag2.lister_factures()) == 1
        assert len(ag2.lister_retours()) == 1

        loc_re = ag2.chercher_location("LOC-001")
        assert loc_re.statut == StatutLocation.TERMINEE
        assert loc_re.montant_total == 1035.0
        assert loc_re.facture.montant_total == 1035.0
        assert loc_re.retour.etat_vehicule == "Excellent"

        # Vérifie que les tarifs historiques figés sont conservés même après changement catalogue
        ag2.modifier_voiture("11111-A-1", prix_journalier=500.0)
        assert loc_re.calculer_montant_total() == 1035.0

        # Vérifie que le compteur continue correctement après redémarrage
        ass_re = ag2.chercher_assurance(1)
        loc2 = ag2.creer_location(
            ag2.chercher_client(1), v1_re, ag2.chercher_employe("EMP-001"),
            today, today + timedelta(days=1), assurance=ass_re,
        )
        assert loc2.reference == "LOC-002"
        # Chevauchement toujours bloqué après rechargement
        assert leve(
            RuntimeError, ag2.creer_location,
            ag2.chercher_client(1), v1_re, ag2.chercher_employe("EMP-001"),
            today, today, "Espèces", ass_re,
        )

        # Modification de loc2 et persistance complète après redémarrage
        ag2.modifier_location(
            loc2.reference,
            date_debut=today + timedelta(days=2),
            date_fin=today + timedelta(days=4),
            mode_paiement="Virement",
        )
        # Insertion d'une ancienne location sans assurance pour vérifier la rétrocompatibilité
        conn = sqlite3.connect(chemin)
        try:
            conn.execute(
                "INSERT INTO locations (reference, id_agence, id_client, immatriculation, "
                "matricule_employe, id_assurance, tarif_voiture_applique, tarif_assurance_applique, "
                "date_debut, date_fin, statut, montant_total, mode_paiement) "
                "VALUES ('LOC-900', 1, 1, '11111-A-1', 'EMP-001', NULL, 250.0, 0.0, ?, ?, 'ANNULEE', 500.0, 'Espèces')",
                ((today - timedelta(days=20)).isoformat(), (today - timedelta(days=19)).isoformat()),
            )
            conn.commit()
        finally:
            conn.close()

        db3 = BaseDeDonnees(chemin)
        ag3 = Agence(1, db=db3)
        db3.charger_agence(ag3)
        loc2_re = ag3.chercher_location("LOC-002")
        assert loc2_re.date_debut == today + timedelta(days=2)
        assert loc2_re.date_fin == today + timedelta(days=4)
        assert loc2_re.mode_paiement == "Virement"
        assert ag3.chercher_location("LOC-900").assurance is None
        assert ag3.chercher_location("LOC-900").statut == StatutLocation.ANNULEE


if __name__ == "__main__":
    test_creation_tables_et_cles_etrangeres()
    test_crud_et_persistance_apres_redemarrage()
    print("test_database.py : tous les tests passent !")
