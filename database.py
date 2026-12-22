"""Module de persistance SQLite pour RentCar Manager (`sqlite3` standard).

Rôle :
- Créer automatiquement le fichier `rentcar.db` et ses tables relationnelles.
- Sauvegarder chaque modification des objets métier (agences, personnes,
  clients, employés, voitures, assurances, options, locations, lignes d'options,
  factures et retours).
- Recharger les objets Python complets dans `Agence` au redémarrage de Flask.

Sécurité et fiabilité :
- `PRAGMA foreign_keys = ON` active les contraintes de clés étrangères.
- Toutes les requêtes utilisent des paramètres (`?`) pour éviter les injections SQL.
- Les erreurs `sqlite3.Error` sont capturées et remontées proprement.
"""

from contextlib import contextmanager
from datetime import date
from pathlib import Path
import sqlite3

from models import (
    Assurance,
    CategorieVoiture,
    Client,
    Employe,
    Facture,
    LigneOption,
    Location,
    OptionLocation,
    Retour,
    StatutLocation,
    TypeCarburant,
    Voiture,
)

# Emplacement par défaut du fichier de base de données à la racine du projet
CHEMIN_DB_DEFAUT = Path(__file__).resolve().parent / "rentcar.db"


class BaseDeDonnees:
    """Gère toutes les opérations SQLite de RentCar Manager."""

    def __init__(self, chemin=CHEMIN_DB_DEFAUT):
        self.chemin = Path(chemin)
        self.initialiser_tables()

    @contextmanager
    def _connecter(self):
        """Ouvre une connexion SQLite avec clés étrangères et fermeture garantie.

        Note : `with sqlite3.connect(...)` valide ou annule la transaction mais
        ne ferme pas la connexion ; `finally: connexion.close()` évite tout
        verrouillage de fichier sous Windows.
        """
        connexion = sqlite3.connect(self.chemin)
        connexion.row_factory = sqlite3.Row
        connexion.execute("PRAGMA foreign_keys = ON")
        try:
            with connexion:
                yield connexion
        finally:
            connexion.close()

    def initialiser_tables(self):
        """Crée l'ensemble des tables relationnelles si elles n'existent pas."""
        schema_sql = """
        CREATE TABLE IF NOT EXISTS agence (
            id_agence INTEGER PRIMARY KEY,
            nom TEXT NOT NULL,
            adresse TEXT NOT NULL,
            telephone TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS personnes (
            id INTEGER PRIMARY KEY,
            type_personne TEXT NOT NULL CHECK (type_personne IN ('CLIENT', 'EMPLOYE')),
            nom TEXT NOT NULL,
            prenom TEXT NOT NULL,
            telephone TEXT NOT NULL,
            email TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS clients (
            id_personne INTEGER PRIMARY KEY,
            numero_permis TEXT NOT NULL UNIQUE,
            date_obtention_permis TEXT NOT NULL,
            FOREIGN KEY (id_personne) REFERENCES personnes(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS employes (
            id_personne INTEGER PRIMARY KEY,
            matricule TEXT NOT NULL UNIQUE,
            poste TEXT NOT NULL,
            FOREIGN KEY (id_personne) REFERENCES personnes(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS voitures (
            immatriculation TEXT PRIMARY KEY,
            id_agence INTEGER NOT NULL,
            marque TEXT NOT NULL,
            modele TEXT NOT NULL,
            annee INTEGER NOT NULL,
            prix_journalier REAL NOT NULL CHECK (prix_journalier > 0),
            disponible INTEGER NOT NULL CHECK (disponible IN (0, 1)),
            nombre_places INTEGER NOT NULL CHECK (nombre_places > 0),
            type_carburant TEXT NOT NULL,
            categorie TEXT NOT NULL,
            FOREIGN KEY (id_agence) REFERENCES agence(id_agence)
        );

        CREATE TABLE IF NOT EXISTS assurances (
            id_assurance INTEGER PRIMARY KEY,
            id_agence INTEGER NOT NULL,
            nom TEXT NOT NULL,
            prix_journalier REAL NOT NULL CHECK (prix_journalier >= 0),
            FOREIGN KEY (id_agence) REFERENCES agence(id_agence)
        );

        CREATE TABLE IF NOT EXISTS options_location (
            id_option INTEGER PRIMARY KEY,
            id_agence INTEGER NOT NULL,
            nom TEXT NOT NULL,
            mode_tarification TEXT NOT NULL CHECK (mode_tarification IN ('journalier', 'forfait')),
            prix REAL NOT NULL CHECK (prix >= 0),
            FOREIGN KEY (id_agence) REFERENCES agence(id_agence)
        );

        CREATE TABLE IF NOT EXISTS locations (
            reference TEXT PRIMARY KEY,
            id_agence INTEGER NOT NULL,
            id_client INTEGER NOT NULL,
            immatriculation TEXT NOT NULL,
            matricule_employe TEXT NOT NULL,
            id_assurance INTEGER,
            tarif_voiture_applique REAL NOT NULL,
            tarif_assurance_applique REAL NOT NULL,
            date_debut TEXT NOT NULL,
            date_fin TEXT NOT NULL,
            statut TEXT NOT NULL CHECK (statut IN ('ACTIVE', 'TERMINEE', 'ANNULEE')),
            montant_total REAL NOT NULL,
            mode_paiement TEXT NOT NULL,
            FOREIGN KEY (id_agence) REFERENCES agence(id_agence),
            FOREIGN KEY (id_client) REFERENCES clients(id_personne),
            FOREIGN KEY (immatriculation) REFERENCES voitures(immatriculation),
            FOREIGN KEY (matricule_employe) REFERENCES employes(matricule),
            FOREIGN KEY (id_assurance) REFERENCES assurances(id_assurance)
        );

        CREATE TABLE IF NOT EXISTS lignes_options (
            id_ligne INTEGER PRIMARY KEY AUTOINCREMENT,
            reference_location TEXT NOT NULL,
            id_option INTEGER NOT NULL,
            quantite INTEGER NOT NULL CHECK (quantite > 0),
            prix_unitaire REAL NOT NULL CHECK (prix_unitaire >= 0),
            nb_jours INTEGER NOT NULL CHECK (nb_jours > 0),
            FOREIGN KEY (reference_location) REFERENCES locations(reference) ON DELETE CASCADE,
            FOREIGN KEY (id_option) REFERENCES options_location(id_option)
        );

        CREATE TABLE IF NOT EXISTS factures (
            numero TEXT PRIMARY KEY,
            reference_location TEXT NOT NULL UNIQUE,
            date_emission TEXT NOT NULL,
            montant_location REAL NOT NULL,
            montant_assurance REAL NOT NULL,
            montant_options REAL NOT NULL,
            montant_total REAL NOT NULL,
            FOREIGN KEY (reference_location) REFERENCES locations(reference) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS retours (
            id_retour INTEGER PRIMARY KEY,
            reference_location TEXT NOT NULL UNIQUE,
            date_retour TEXT NOT NULL,
            observations TEXT NOT NULL,
            etat_vehicule TEXT NOT NULL,
            FOREIGN KEY (reference_location) REFERENCES locations(reference) ON DELETE CASCADE
        );
        """
        try:
            with self._connecter() as conn:
                conn.executescript(schema_sql)
        except sqlite3.Error as erreur:
            raise RuntimeError(f"Erreur d'initialisation SQLite : {erreur}") from erreur

    def est_vide(self):
        """Retourne True si aucune donnée métier n'est encore enregistrée."""
        with self._connecter() as conn:
            for table in ("voitures", "personnes", "locations"):
                nb = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if nb > 0:
                    return False
        return True

    def _executer(self, requete, parametres=()):
        """Exécute une requête paramétrée avec gestion propre des erreurs SQLite."""
        try:
            with self._connecter() as conn:
                conn.execute(requete, parametres)
        except sqlite3.IntegrityError as erreur:
            raise RuntimeError(f"Conflit de contrainte SQLite : {erreur}") from erreur
        except sqlite3.Error as erreur:
            raise RuntimeError(f"Erreur base de données SQLite : {erreur}") from erreur

    # =================================================================
    # AGENCE
    # =================================================================

    def sauvegarder_agence(self, agence):
        self._executer(
            """
            INSERT INTO agence (id_agence, nom, adresse, telephone)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id_agence) DO UPDATE SET
                nom = excluded.nom,
                adresse = excluded.adresse,
                telephone = excluded.telephone
            """,
            (agence.id_agence, agence.nom, agence.adresse, agence.telephone),
        )

    # =================================================================
    # VOITURES
    # =================================================================

    def sauvegarder_voiture(self, id_agence, voiture):
        self._executer(
            """
            INSERT INTO voitures (
                immatriculation, id_agence, marque, modele, annee,
                prix_journalier, disponible, nombre_places, type_carburant, categorie
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(immatriculation) DO UPDATE SET
                marque = excluded.marque,
                modele = excluded.modele,
                annee = excluded.annee,
                prix_journalier = excluded.prix_journalier,
                disponible = excluded.disponible,
                nombre_places = excluded.nombre_places,
                type_carburant = excluded.type_carburant,
                categorie = excluded.categorie
            """,
            (
                voiture.immatriculation,
                id_agence,
                voiture.marque,
                voiture.modele,
                voiture.annee,
                voiture.prix_journalier,
                1 if voiture.disponible else 0,
                voiture.nombre_places,
                voiture.type_carburant.value,
                voiture.categorie.value,
            ),
        )

    def supprimer_voiture(self, immatriculation):
        self._executer(
            "DELETE FROM voitures WHERE immatriculation = ?",
            (immatriculation,),
        )

    # =================================================================
    # CLIENTS & EMPLOYÉS (héritage Personne)
    # =================================================================

    def sauvegarder_client(self, client):
        try:
            with self._connecter() as conn:
                conn.execute(
                    """
                    INSERT INTO personnes (id, type_personne, nom, prenom, telephone, email)
                    VALUES (?, 'CLIENT', ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        nom = excluded.nom,
                        prenom = excluded.prenom,
                        telephone = excluded.telephone,
                        email = excluded.email
                    """,
                    (client.id, client.nom, client.prenom, client.telephone, client.email),
                )
                conn.execute(
                    """
                    INSERT INTO clients (id_personne, numero_permis, date_obtention_permis)
                    VALUES (?, ?, ?)
                    ON CONFLICT(id_personne) DO UPDATE SET
                        numero_permis = excluded.numero_permis,
                        date_obtention_permis = excluded.date_obtention_permis
                    """,
                    (client.id, client.numero_permis, client.date_obtention_permis.isoformat()),
                )
        except sqlite3.IntegrityError as erreur:
            raise RuntimeError(f"Conflit client SQLite : {erreur}") from erreur
        except sqlite3.Error as erreur:
            raise RuntimeError(f"Erreur SQLite client : {erreur}") from erreur

    def sauvegarder_employe(self, employe):
        try:
            with self._connecter() as conn:
                conn.execute(
                    """
                    INSERT INTO personnes (id, type_personne, nom, prenom, telephone, email)
                    VALUES (?, 'EMPLOYE', ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        nom = excluded.nom,
                        prenom = excluded.prenom,
                        telephone = excluded.telephone,
                        email = excluded.email
                    """,
                    (employe.id, employe.nom, employe.prenom, employe.telephone, employe.email),
                )
                conn.execute(
                    """
                    INSERT INTO employes (id_personne, matricule, poste)
                    VALUES (?, ?, ?)
                    ON CONFLICT(id_personne) DO UPDATE SET
                        matricule = excluded.matricule,
                        poste = excluded.poste
                    """,
                    (employe.id, employe.matricule, employe.poste),
                )
        except sqlite3.IntegrityError as erreur:
            raise RuntimeError(f"Conflit employé SQLite : {erreur}") from erreur
        except sqlite3.Error as erreur:
            raise RuntimeError(f"Erreur SQLite employé : {erreur}") from erreur

    def supprimer_client(self, id_client):
        self._executer(
            "DELETE FROM personnes WHERE id = ? AND type_personne = 'CLIENT'",
            (id_client,),
        )

    def supprimer_employe(self, id_personne):
        self._executer(
            "DELETE FROM personnes WHERE id = ? AND type_personne = 'EMPLOYE'",
            (id_personne,),
        )

    # =================================================================
    # ASSURANCES & OPTIONS
    # =================================================================

    def sauvegarder_assurance(self, id_agence, assurance):
        self._executer(
            """
            INSERT INTO assurances (id_assurance, id_agence, nom, prix_journalier)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id_assurance) DO UPDATE SET
                nom = excluded.nom,
                prix_journalier = excluded.prix_journalier
            """,
            (assurance.id_assurance, id_agence, assurance.nom, assurance.prix_journalier),
        )

    def supprimer_assurance(self, id_assurance):
        self._executer(
            "DELETE FROM assurances WHERE id_assurance = ?",
            (id_assurance,),
        )

    def sauvegarder_option(self, id_agence, option):
        self._executer(
            """
            INSERT INTO options_location (id_option, id_agence, nom, mode_tarification, prix)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id_option) DO UPDATE SET
                nom = excluded.nom,
                mode_tarification = excluded.mode_tarification,
                prix = excluded.prix
            """,
            (option.id_option, id_agence, option.nom, option.mode_tarification, option.prix),
        )

    def supprimer_option(self, id_option):
        self._executer(
            "DELETE FROM options_location WHERE id_option = ?",
            (id_option,),
        )

    # =================================================================
    # LOCATIONS, LIGNES D'OPTIONS, FACTURES & RETOURS
    # =================================================================

    def sauvegarder_location(self, id_agence, location):
        try:
            with self._connecter() as conn:
                conn.execute(
                    """
                    INSERT INTO locations (
                        reference, id_agence, id_client, immatriculation,
                        matricule_employe, id_assurance, tarif_voiture_applique,
                        tarif_assurance_applique, date_debut, date_fin,
                        statut, montant_total, mode_paiement
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(reference) DO UPDATE SET
                        id_client = excluded.id_client,
                        immatriculation = excluded.immatriculation,
                        matricule_employe = excluded.matricule_employe,
                        id_assurance = excluded.id_assurance,
                        tarif_voiture_applique = excluded.tarif_voiture_applique,
                        tarif_assurance_applique = excluded.tarif_assurance_applique,
                        date_debut = excluded.date_debut,
                        date_fin = excluded.date_fin,
                        statut = excluded.statut,
                        montant_total = excluded.montant_total,
                        mode_paiement = excluded.mode_paiement
                    """,
                    (
                        location.reference,
                        id_agence,
                        location.client.id,
                        location.voiture.immatriculation,
                        location.employe.matricule,
                        location.assurance.id_assurance if location.assurance else None,
                        location.tarif_voiture_applique,
                        location.tarif_assurance_applique,
                        location.date_debut.isoformat(),
                        location.date_fin.isoformat(),
                        location.statut.value,
                        location.montant_total,
                        location.mode_paiement,
                    ),
                )
                # Synchronise les lignes d'options propres à cette location
                conn.execute(
                    "DELETE FROM lignes_options WHERE reference_location = ?",
                    (location.reference,),
                )
                for ligne in location.lignes_options:
                    conn.execute(
                        """
                        INSERT INTO lignes_options (
                            reference_location, id_option, quantite, prix_unitaire, nb_jours
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            location.reference,
                            ligne.option.id_option,
                            ligne.quantite,
                            ligne.prix_unitaire,
                            ligne.nb_jours,
                        ),
                    )
        except sqlite3.IntegrityError as erreur:
            raise RuntimeError(f"Conflit location SQLite : {erreur}") from erreur
        except sqlite3.Error as erreur:
            raise RuntimeError(f"Erreur SQLite location : {erreur}") from erreur

    def sauvegarder_facture(self, facture):
        self._executer(
            """
            INSERT INTO factures (
                numero, reference_location, date_emission,
                montant_location, montant_assurance, montant_options, montant_total
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                facture.numero,
                facture.reference_location,
                facture.date_emission.isoformat(),
                facture.montant_location,
                facture.montant_assurance,
                facture.montant_options,
                facture.montant_total,
            ),
        )

    def sauvegarder_retour(self, retour):
        self._executer(
            """
            INSERT INTO retours (
                id_retour, reference_location, date_retour, observations, etat_vehicule
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                retour.id_retour,
                retour.reference_location,
                retour.date_retour.isoformat(),
                retour.observations,
                retour.etat_vehicule,
            ),
        )

    # =================================================================
    # RECHARGEMENT COMPLET VERS LES OBJETS MÉTIER `Agence`
    # =================================================================

    def charger_agence(self, agence):
        """Reconstruit toutes les collections de `agence` depuis SQLite."""
        with self._connecter() as conn:
            ligne_ag = conn.execute(
                "SELECT id_agence, nom, adresse, telephone FROM agence WHERE id_agence = ?",
                (agence.id_agence,),
            ).fetchone()
            if ligne_ag:
                agence.nom = ligne_ag["nom"]
                agence.adresse = ligne_ag["adresse"]
                agence.telephone = ligne_ag["telephone"]

            # 1. Voitures
            agence._voitures.clear()
            for r in conn.execute("SELECT * FROM voitures"):
                v = Voiture(
                    immatriculation=r["immatriculation"],
                    marque=r["marque"],
                    modele=r["modele"],
                    annee=r["annee"],
                    prix_journalier=r["prix_journalier"],
                    nombre_places=r["nombre_places"],
                    type_carburant=TypeCarburant(r["type_carburant"]),
                    categorie=CategorieVoiture(r["categorie"]),
                    disponible=bool(r["disponible"]),
                )
                agence._voitures[v.immatriculation] = v

            # 2. Clients & Employés
            agence._clients.clear()
            max_id_personne = 0
            for r in conn.execute(
                """
                SELECT p.id, p.nom, p.prenom, p.telephone, p.email,
                       c.numero_permis, c.date_obtention_permis
                FROM personnes p
                JOIN clients c ON c.id_personne = p.id
                ORDER BY p.id
                """
            ):
                c = Client(
                    id=r["id"],
                    nom=r["nom"],
                    prenom=r["prenom"],
                    telephone=r["telephone"],
                    email=r["email"],
                    numero_permis=r["numero_permis"],
                    date_obtention_permis=date.fromisoformat(r["date_obtention_permis"]),
                )
                agence._clients[c.id] = c
                max_id_personne = max(max_id_personne, c.id)

            agence._employes.clear()
            for r in conn.execute(
                """
                SELECT p.id, p.nom, p.prenom, p.telephone, p.email,
                       e.matricule, e.poste
                FROM personnes p
                JOIN employes e ON e.id_personne = p.id
                ORDER BY p.id
                """
            ):
                e = Employe(
                    id=r["id"],
                    nom=r["nom"],
                    prenom=r["prenom"],
                    telephone=r["telephone"],
                    email=r["email"],
                    matricule=r["matricule"],
                    poste=r["poste"],
                )
                agence._employes[e.matricule] = e
                max_id_personne = max(max_id_personne, e.id)
            agence._compteur_personnes = max_id_personne

            # 3. Assurances
            agence._assurances.clear()
            max_ass = 0
            for r in conn.execute("SELECT * FROM assurances ORDER BY id_assurance"):
                a = Assurance(
                    id_assurance=r["id_assurance"],
                    nom=r["nom"],
                    prix_journalier=r["prix_journalier"],
                )
                agence._assurances[a.id_assurance] = a
                max_ass = max(max_ass, a.id_assurance)
            agence._compteur_assurances = max_ass

            # 4. Options
            agence._options.clear()
            max_opt = 0
            for r in conn.execute("SELECT * FROM options_location ORDER BY id_option"):
                o = OptionLocation(
                    id_option=r["id_option"],
                    nom=r["nom"],
                    mode_tarification=r["mode_tarification"],
                    prix=r["prix"],
                )
                agence._options[o.id_option] = o
                max_opt = max(max_opt, o.id_option)
            agence._compteur_options = max_opt

            # 5. Locations + Lignes d'options
            agence._locations.clear()
            max_loc = 0
            for r in conn.execute("SELECT * FROM locations ORDER BY reference"):
                ref = r["reference"]
                client = agence._clients[r["id_client"]]
                voiture = agence._voitures[r["immatriculation"]]
                employe = agence._employes[r["matricule_employe"]]
                assurance = (
                    agence._assurances.get(r["id_assurance"])
                    if r["id_assurance"] is not None else None
                )

                lignes = []
                for rl in conn.execute(
                    "SELECT * FROM lignes_options WHERE reference_location = ? ORDER BY id_ligne",
                    (ref,),
                ):
                    opt = agence._options[rl["id_option"]]
                    lignes.append(
                        LigneOption(
                            option=opt,
                            quantite=rl["quantite"],
                            prix_unitaire=rl["prix_unitaire"],
                            nb_jours=rl["nb_jours"],
                        )
                    )

                # Reconstruit l'objet Location en respectant ses tarifs historiques figés
                loc = Location.__new__(Location)
                loc.reference = ref
                loc.client = client
                loc.voiture = voiture
                loc.employe = employe
                loc.date_debut = date.fromisoformat(r["date_debut"])
                loc.date_fin = date.fromisoformat(r["date_fin"])
                loc.mode_paiement = r["mode_paiement"]
                loc.assurance = assurance
                loc.tarif_voiture_applique = float(r["tarif_voiture_applique"])
                loc.tarif_assurance_applique = float(r["tarif_assurance_applique"])
                loc._lignes_options = lignes
                loc._statut = StatutLocation(r["statut"])
                loc._montant_total = float(r["montant_total"])
                loc.facture = None
                loc.retour = None

                agence._locations[ref] = loc
                if ref.startswith("LOC-") and ref[4:].isdigit():
                    max_loc = max(max_loc, int(ref[4:]))
            agence._compteur_locations = max_loc

            # 6. Factures
            agence._factures.clear()
            for r in conn.execute("SELECT * FROM factures ORDER BY numero"):
                loc = agence._locations[r["reference_location"]]
                details = [
                    {
                        "id_option": l.option.id_option,
                        "nom": l.option.nom,
                        "mode_tarification": l.option.mode_tarification,
                        "quantite": l.quantite,
                        "prix_unitaire": l.prix_unitaire,
                        "sous_total": l.calculer_sous_total(),
                    }
                    for l in loc.lignes_options
                ]
                fact = Facture(
                    numero=r["numero"],
                    date_emission=date.fromisoformat(r["date_emission"]),
                    montant_location=r["montant_location"],
                    montant_assurance=r["montant_assurance"],
                    montant_options=r["montant_options"],
                    montant_total=r["montant_total"],
                    reference_location=r["reference_location"],
                    details_options=details,
                )
                loc.facture = fact
                agence._factures[fact.reference_location] = fact

            # 7. Retours
            agence._retours.clear()
            max_ret = 0
            for r in conn.execute("SELECT * FROM retours ORDER BY id_retour"):
                loc = agence._locations[r["reference_location"]]
                ret = Retour(
                    id_retour=r["id_retour"],
                    date_retour=date.fromisoformat(r["date_retour"]),
                    observations=r["observations"],
                    etat_vehicule=r["etat_vehicule"],
                    reference_location=r["reference_location"],
                )
                loc.retour = ret
                agence._retours[ret.reference_location] = ret
                max_ret = max(max_ret, ret.id_retour)
            agence._compteur_retours = max_ret

        # Recalcule la disponibilité courante des voitures pour la date du jour
        for voiture in agence._voitures.values():
            agence.actualiser_disponibilite_voiture(voiture)
