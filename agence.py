"""Classe 5 — Agence : logique métier centrale de RentCar Manager.

Rôle :
- Gérer en mémoire les 8 collections du diagramme UML :
  voitures, clients, employés, locations, assurances, options, factures, retours.
- Garantir les règles métier transversales (unicité, disponibilité,
  non-chevauchement des dates, génération unique de facture et de retour,
  conservation de l'historique).

Ce module est indépendant de Flask : il peut être utilisé et testé seul.
"""

from datetime import date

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
    convertir_enum,
    est_date_valide,
    normaliser_code,
    verifier_entier_positif,
    verifier_texte_non_vide,
)


class Agence:
    """Coordonne l'ensemble des entités de l'agence de location.

    Attributs UML :
    - id_agence : int
    - nom : str
    - adresse : str
    - telephone : str
    """

    def __init__(
        self,
        id_agence=1,
        nom="RentCar Manager",
        adresse="Avenue Mohammed VI, Tétouan",
        telephone="0539000000",
        db=None,
    ):
        self.id_agence = verifier_entier_positif(id_agence, "id_agence")
        self.nom = verifier_texte_non_vide(nom, "nom")
        self.adresse = verifier_texte_non_vide(adresse, "adresse")
        self.telephone = verifier_texte_non_vide(telephone, "telephone")
        # Persistance SQLite optionnelle (None = mode mémoire pur pour les tests unitaires)
        self._db = db

        # Collections en mémoire (dictionnaires protégés)
        self._voitures = {}     # immatriculation -> Voiture
        self._clients = {}      # id (int) -> Client
        self._employes = {}     # matricule (str) -> Employe
        self._locations = {}    # reference (str) -> Location
        self._assurances = {}   # id_assurance (int) -> Assurance
        self._options = {}      # id_option (int) -> OptionLocation
        self._factures = {}     # reference_location (str) -> Facture
        self._retours = {}      # reference_location (str) -> Retour

        # Compteurs simples pour la numérotation automatique
        self._compteur_locations = 0
        self._compteur_retours = 0
        self._compteur_personnes = 0
        self._compteur_assurances = 0
        self._compteur_options = 0

        if self._db is not None:
            self._db.sauvegarder_agence(self)

    def prochain_id_personne(self):
        """Retourne un nouvel identifiant entier unique pour Client/Employe."""
        self._compteur_personnes += 1
        return self._compteur_personnes

    def prochain_id_assurance(self):
        """Retourne un nouvel identifiant entier unique pour Assurance."""
        self._compteur_assurances += 1
        return self._compteur_assurances

    def prochain_id_option(self):
        """Retourne un nouvel identifiant entier unique pour OptionLocation."""
        self._compteur_options += 1
        return self._compteur_options

    # =================================================================
    # VOITURES
    # =================================================================

    def ajouter_voiture(self, voiture):
        """Ajoute une voiture en refusant les immatriculations en double."""
        if not isinstance(voiture, Voiture):
            raise TypeError("L'objet ajouté doit être une instance de Voiture.")
        if voiture.immatriculation in self._voitures:
            raise RuntimeError(
                f"Une voiture avec l'immatriculation '{voiture.immatriculation}' existe déjà."
            )
        if self._db is not None:
            self._db.sauvegarder_voiture(self.id_agence, voiture)
        self._voitures[voiture.immatriculation] = voiture

    def supprimer_voiture(self, immatriculation):
        """Supprime une voiture uniquement si aucune location n'y est rattachée."""
        voiture = self.chercher_voiture(immatriculation)
        if voiture is None:
            raise LookupError(f"Voiture introuvable : {immatriculation}")
        if any(
            loc.voiture.immatriculation == voiture.immatriculation
            for loc in self._locations.values()
        ):
            raise RuntimeError(
                f"Impossible de supprimer la voiture '{voiture.immatriculation}' : "
                "elle figure dans l'historique des locations."
            )
        if self._db is not None:
            self._db.supprimer_voiture(voiture.immatriculation)
        del self._voitures[voiture.immatriculation]

    def chercher_voiture(self, immatriculation):
        """Recherche une voiture par sa plaque (insensible à la casse)."""
        code = normaliser_code(immatriculation, "immatriculation")
        return self._voitures.get(code)

    def modifier_voiture(self, immatriculation, **modifications):
        """Modifie les attributs autorisés d'une voiture existante."""
        voiture = self.chercher_voiture(immatriculation)
        if voiture is None:
            raise LookupError(f"Voiture introuvable : {immatriculation}")

        if "marque" in modifications:
            voiture.marque = verifier_texte_non_vide(modifications["marque"], "marque")
        if "modele" in modifications:
            voiture.modele = verifier_texte_non_vide(modifications["modele"], "modele")
        if "annee" in modifications:
            annee = modifications["annee"]
            annee_max = date.today().year + 1
            if type(annee) is not int or not (1950 <= annee <= annee_max):
                raise ValueError(f"Année invalide : {annee}.")
            voiture.annee = annee
        if "prix_journalier" in modifications:
            voiture.prix_journalier = modifications["prix_journalier"]
        if "nombre_places" in modifications:
            places = modifications["nombre_places"]
            if type(places) is not int or places <= 0:
                raise ValueError(f"Nombre de places invalide : {places}.")
            voiture.nombre_places = places
        if "type_carburant" in modifications:
            voiture.type_carburant = convertir_enum(
                modifications["type_carburant"], TypeCarburant, "type_carburant"
            )
        if "categorie" in modifications:
            voiture.categorie = convertir_enum(
                modifications["categorie"], CategorieVoiture, "categorie"
            )
        if self._db is not None:
            self._db.sauvegarder_voiture(self.id_agence, voiture)
        return voiture

    def lister_voitures(self, categorie=None, carburant=None, disponible=None, recherche=None, statut=None):
        """Retourne les voitures filtrées selon les critères fournis."""
        resultat = list(self._voitures.values())
        if categorie is not None and str(categorie).strip():
            cible = convertir_enum(categorie, CategorieVoiture, "categorie")
            resultat = [v for v in resultat if v.categorie == cible]
        if carburant is not None and str(carburant).strip():
            cible = convertir_enum(carburant, TypeCarburant, "type_carburant")
            resultat = [v for v in resultat if v.type_carburant == cible]
        if disponible is not None:
            resultat = [v for v in resultat if v.disponible is disponible]
        if statut is not None and str(statut).strip():
            cle = str(statut).strip().lower().replace("é", "e")
            correspondances = {
                "disponible": "Disponible",
                "reservee": "Réservée",
                "louee": "Louée",
            }
            if cle not in correspondances:
                raise ValueError(
                    f"Statut voiture invalide : {statut!r} (attendu : Disponible, Réservée, Louée)."
                )
            cible_statut = correspondances[cle]
            resultat = [v for v in resultat if self.statut_voiture(v) == cible_statut]
        if recherche is not None and str(recherche).strip():
            terme = str(recherche).strip().lower()
            resultat = [
                v for v in resultat
                if terme in v.immatriculation.lower()
                or terme in v.marque.lower()
                or terme in v.modele.lower()
            ]
        return resultat

    # =================================================================
    # CLIENTS
    # =================================================================

    def _verifier_id_personne_libre(self, id_personne):
        """Empêche deux personnes (client ou employé) de partager le même id."""
        if id_personne in self._clients:
            raise RuntimeError(f"Un client avec l'identifiant {id_personne} existe déjà.")
        if any(e.id == id_personne for e in self._employes.values()):
            raise RuntimeError(f"Un employé avec l'identifiant {id_personne} existe déjà.")

    def ajouter_client(self, client):
        """Enregistre un client en vérifiant l'unicité de l'id et du permis."""
        if not isinstance(client, Client):
            raise TypeError("L'objet ajouté doit être une instance de Client.")
        self._verifier_id_personne_libre(client.id)
        for existant in self._clients.values():
            if existant.numero_permis == client.numero_permis:
                raise RuntimeError(
                    f"Un client avec le permis '{client.numero_permis}' existe déjà."
                )
        if self._db is not None:
            self._db.sauvegarder_client(client)
        self._clients[client.id] = client
        self._compteur_personnes = max(self._compteur_personnes, client.id)

    def chercher_client(self, id_client):
        """Recherche un client par son identifiant entier."""
        id_valide = verifier_entier_positif(id_client, "id_client")
        return self._clients.get(id_valide)

    def modifier_client(self, id_client, **modifications):
        """Modifie les informations autorisées d'un client existant."""
        client = self.chercher_client(id_client)
        if client is None:
            raise LookupError(f"Client introuvable : {id_client}")

        if "nom" in modifications:
            client.nom = verifier_texte_non_vide(modifications["nom"], "nom")
        if "prenom" in modifications:
            client.prenom = verifier_texte_non_vide(modifications["prenom"], "prenom")
        if "telephone" in modifications:
            client.telephone = verifier_texte_non_vide(modifications["telephone"], "telephone")
        if "email" in modifications:
            from models import verifier_email
            client.email = verifier_email(modifications["email"])
        if "numero_permis" in modifications:
            permis = normaliser_code(modifications["numero_permis"], "numero_permis")
            for autre in self._clients.values():
                if autre.id != client.id and autre.numero_permis == permis:
                    raise RuntimeError(f"Numéro de permis déjà utilisé : {permis}")
            client.numero_permis = permis
        if "date_obtention_permis" in modifications:
            dt = modifications["date_obtention_permis"]
            if not est_date_valide(dt):
                raise TypeError("date_obtention_permis doit être un objet date.")
            client.date_obtention_permis = dt
        if self._db is not None:
            self._db.sauvegarder_client(client)
        return client

    def supprimer_client(self, id_client):
        """Supprime un client uniquement s'il ne figure dans aucune location."""
        client = self.chercher_client(id_client)
        if client is None:
            raise LookupError(f"Client introuvable : {id_client}")
        nb_locations = sum(
            1 for loc in self._locations.values() if loc.client.id == client.id
        )
        if nb_locations > 0:
            raise RuntimeError(
                f"Impossible de supprimer le client '{client.nom_complet()}' : "
                f"il est rattaché à {nb_locations} location(s) dans l'historique."
            )
        if self._db is not None:
            self._db.supprimer_client(client.id)
        del self._clients[client.id]

    def lister_clients(self, recherche=None):
        """Retourne les clients, filtrables par nom, prénom, email ou permis."""
        resultat = list(self._clients.values())
        if recherche is not None and str(recherche).strip():
            terme = str(recherche).strip().lower()
            resultat = [
                c for c in resultat
                if terme in str(c.id)
                or terme in c.nom.lower()
                or terme in c.prenom.lower()
                or terme in c.email.lower()
                or terme in c.numero_permis.lower()
            ]
        return resultat

    # =================================================================
    # EMPLOYÉS
    # =================================================================

    def ajouter_employe(self, employe):
        """Enregistre un employé en vérifiant l'unicité de l'id et du matricule."""
        if not isinstance(employe, Employe):
            raise TypeError("L'objet ajouté doit être une instance de Employe.")
        self._verifier_id_personne_libre(employe.id)
        if employe.matricule in self._employes:
            raise RuntimeError(
                f"Un employé avec le matricule '{employe.matricule}' existe déjà."
            )
        if self._db is not None:
            self._db.sauvegarder_employe(employe)
        self._employes[employe.matricule] = employe
        self._compteur_personnes = max(self._compteur_personnes, employe.id)

    def chercher_employe(self, matricule):
        """Recherche un employé par son matricule (insensible à la casse)."""
        code = normaliser_code(matricule, "matricule")
        return self._employes.get(code)

    def modifier_employe(self, matricule, **modifications):
        """Modifie les informations autorisées d'un employé existant."""
        employe = self.chercher_employe(matricule)
        if employe is None:
            raise LookupError(f"Employé introuvable : {matricule}")

        if "nom" in modifications:
            employe.nom = verifier_texte_non_vide(modifications["nom"], "nom")
        if "prenom" in modifications:
            employe.prenom = verifier_texte_non_vide(modifications["prenom"], "prenom")
        if "telephone" in modifications:
            employe.telephone = verifier_texte_non_vide(modifications["telephone"], "telephone")
        if "email" in modifications:
            from models import verifier_email
            employe.email = verifier_email(modifications["email"])
        if "poste" in modifications:
            employe.poste = verifier_texte_non_vide(modifications["poste"], "poste")
        if self._db is not None:
            self._db.sauvegarder_employe(employe)
        return employe

    def supprimer_employe(self, matricule):
        """Supprime un employé uniquement s'il ne figure dans aucune location."""
        employe = self.chercher_employe(matricule)
        if employe is None:
            raise LookupError(f"Employé introuvable : {matricule}")
        nb_locations = sum(
            1 for loc in self._locations.values()
            if loc.employe.matricule == employe.matricule
        )
        if nb_locations > 0:
            raise RuntimeError(
                f"Impossible de supprimer l'employé '{employe.matricule}' : "
                f"il est rattaché à {nb_locations} location(s) dans l'historique."
            )
        if self._db is not None:
            self._db.supprimer_employe(employe.id)
        del self._employes[employe.matricule]

    def lister_employes(self, recherche=None):
        """Retourne les employés, filtrables par matricule, nom, prénom ou poste."""
        resultat = list(self._employes.values())
        if recherche is not None and str(recherche).strip():
            terme = str(recherche).strip().lower()
            resultat = [
                e for e in resultat
                if terme in e.matricule.lower()
                or terme in e.nom.lower()
                or terme in e.prenom.lower()
                or terme in e.poste.lower()
            ]
        return resultat

    # =================================================================
    # ASSURANCES ET OPTIONS
    # =================================================================

    def ajouter_assurance(self, assurance):
        """Ajoute une formule d'assurance (id unique)."""
        if not isinstance(assurance, Assurance):
            raise TypeError("L'objet ajouté doit être une instance de Assurance.")
        if assurance.id_assurance in self._assurances:
            raise RuntimeError(
                f"Une assurance avec l'id {assurance.id_assurance} existe déjà."
            )
        if self._db is not None:
            self._db.sauvegarder_assurance(self.id_agence, assurance)
        self._assurances[assurance.id_assurance] = assurance
        self._compteur_assurances = max(self._compteur_assurances, assurance.id_assurance)

    def chercher_assurance(self, id_assurance):
        """Recherche une assurance par son identifiant entier."""
        id_valide = verifier_entier_positif(id_assurance, "id_assurance")
        return self._assurances.get(id_valide)

    def modifier_assurance(self, id_assurance, **modifications):
        """Modifie le nom ou le tarif journalier d'une assurance."""
        assurance = self.chercher_assurance(id_assurance)
        if assurance is None:
            raise LookupError(f"Assurance introuvable : {id_assurance}")
        if "nom" in modifications:
            assurance.nom = verifier_texte_non_vide(modifications["nom"], "nom")
        if "prix_journalier" in modifications:
            from models import est_nombre_fini
            prix = modifications["prix_journalier"]
            if not est_nombre_fini(prix) or prix < 0:
                raise ValueError(f"Prix journalier d'assurance invalide : {prix}.")
            assurance.prix_journalier = float(prix)
        if self._db is not None:
            self._db.sauvegarder_assurance(self.id_agence, assurance)
        return assurance

    def supprimer_assurance(self, id_assurance):
        """Supprime une assurance uniquement si aucune location ne la référence."""
        assurance = self.chercher_assurance(id_assurance)
        if assurance is None:
            raise LookupError(f"Assurance introuvable : {id_assurance}")
        nb_locations = sum(
            1 for loc in self._locations.values()
            if loc.assurance is not None
            and loc.assurance.id_assurance == assurance.id_assurance
        )
        if nb_locations > 0:
            raise RuntimeError(
                f"Impossible de supprimer l'assurance '{assurance.nom}' : "
                f"elle est utilisée dans {nb_locations} location(s) de l'historique."
            )
        if self._db is not None:
            self._db.supprimer_assurance(assurance.id_assurance)
        del self._assurances[assurance.id_assurance]

    def lister_assurances(self):
        return list(self._assurances.values())

    def ajouter_option(self, option):
        """Ajoute une option au catalogue (id unique)."""
        if not isinstance(option, OptionLocation):
            raise TypeError("L'objet ajouté doit être une instance de OptionLocation.")
        if option.id_option in self._options:
            raise RuntimeError(
                f"Une option avec l'id {option.id_option} existe déjà."
            )
        if self._db is not None:
            self._db.sauvegarder_option(self.id_agence, option)
        self._options[option.id_option] = option
        self._compteur_options = max(self._compteur_options, option.id_option)

    def chercher_option(self, id_option):
        """Recherche une option par son identifiant entier."""
        id_valide = verifier_entier_positif(id_option, "id_option")
        return self._options.get(id_valide)

    def modifier_option(self, id_option, **modifications):
        """Modifie le nom, le mode de tarification ou le prix d'une option."""
        option = self.chercher_option(id_option)
        if option is None:
            raise LookupError(f"Option introuvable : {id_option}")
        if "nom" in modifications:
            option.nom = verifier_texte_non_vide(modifications["nom"], "nom")
        if "mode_tarification" in modifications:
            from models import MODES_TARIFICATION_OPTION
            mode = verifier_texte_non_vide(
                modifications["mode_tarification"], "mode_tarification"
            ).lower()
            if mode not in MODES_TARIFICATION_OPTION:
                raise ValueError(f"Mode de tarification invalide : {mode!r}.")
            option.mode_tarification = mode
        if "prix" in modifications:
            from models import est_nombre_fini
            prix = modifications["prix"]
            if not est_nombre_fini(prix) or prix < 0:
                raise ValueError(f"Prix d'option invalide : {prix}.")
            option.prix = float(prix)
        if self._db is not None:
            self._db.sauvegarder_option(self.id_agence, option)
        return option

    def supprimer_option(self, id_option):
        """Supprime une option uniquement si aucune location ne la référence."""
        option = self.chercher_option(id_option)
        if option is None:
            raise LookupError(f"Option introuvable : {id_option}")
        nb_utilisations = sum(
            1 for loc in self._locations.values()
            if any(l.option.id_option == option.id_option for l in loc.lignes_options)
        )
        if nb_utilisations > 0:
            raise RuntimeError(
                f"Impossible de supprimer l'option '{option.nom}' : "
                f"elle est utilisée dans {nb_utilisations} location(s) de l'historique."
            )
        if self._db is not None:
            self._db.supprimer_option(option.id_option)
        del self._options[option.id_option]

    def lister_options(self):
        return list(self._options.values())

    # =================================================================
    # DISPONIBILITÉ, LOCATIONS, FACTURES ET RETOURS
    # =================================================================

    def verifier_disponibilite(self, voiture, date_debut, date_fin, exclure_reference=None):
        """Vérifie qu'aucune location active ne chevauche [date_debut, date_fin].

        Deux périodes se chevauchent si et seulement si :
            location.date_debut <= date_fin  ET  date_debut <= location.date_fin
        `exclure_reference` permet d'ignorer la location en cours de modification.
        """
        if not isinstance(voiture, Voiture):
            raise TypeError("Le paramètre 'voiture' doit être une Voiture.")
        if not est_date_valide(date_debut) or not est_date_valide(date_fin):
            raise TypeError("date_debut et date_fin doivent être des objets date.")
        if date_fin < date_debut:
            raise ValueError(
                f"Dates invalides : la fin ({date_fin}) précède le début ({date_debut})."
            )

        ref_exclue = (
            normaliser_code(exclure_reference, "exclure_reference")
            if exclure_reference is not None else None
        )

        for location in self._locations.values():
            if ref_exclue is not None and location.reference == ref_exclue:
                continue
            if location.voiture.immatriculation != voiture.immatriculation:
                continue
            if location.statut != StatutLocation.ACTIVE:
                continue
            if location.date_debut <= date_fin and date_debut <= location.date_fin:
                return False
        return True

    def statut_voiture(self, voiture, jour=None):
        """Calcule dynamiquement le statut affiché d'une voiture : Louée, Réservée ou Disponible.

        Sans modifier l'attribut booléen `disponible` ni ajouter d'Enum :
        - 'Louée' : location ACTIVE couvrant `jour`.
        - 'Réservée' : location ACTIVE future (`date_debut > jour`).
        - 'Disponible' : aucune location ACTIVE en cours ni à venir.
        """
        cible = jour or date.today()
        a_future = False
        for loc in self._locations.values():
            if loc.voiture.immatriculation != voiture.immatriculation:
                continue
            if loc.statut != StatutLocation.ACTIVE:
                continue
            if loc.date_debut <= cible <= loc.date_fin:
                return "Louée"
            if loc.date_debut > cible:
                a_future = True
        return "Réservée" if a_future else "Disponible"

    def actualiser_disponibilite_voiture(self, voiture, jour=None):
        """Met à jour `voiture.disponible` selon le statut dynamique calculé."""
        voiture.disponible = self.statut_voiture(voiture, jour) == "Disponible"
        return voiture.disponible

    def creer_location(
        self,
        client,
        voiture,
        employe,
        date_debut,
        date_fin,
        mode_paiement="Espèces",
        assurance=None,
        options=None,
    ):
        """Crée une location en vérifiant toutes les règles métier du diagramme."""
        if not isinstance(client, Client):
            raise TypeError("Le paramètre 'client' doit être un Client.")
        if not isinstance(voiture, Voiture):
            raise TypeError("Le paramètre 'voiture' doit être une Voiture.")
        if not isinstance(employe, Employe):
            raise TypeError("Le paramètre 'employe' doit être un Employe.")

        if client.id not in self._clients:
            raise LookupError(f"Client introuvable dans l'agence : {client.id}.")
        if voiture.immatriculation not in self._voitures:
            raise LookupError(
                f"Voiture introuvable dans l'agence : {voiture.immatriculation}."
            )
        if employe.matricule not in self._employes:
            raise LookupError(
                f"Employé introuvable dans l'agence : {employe.matricule}."
            )

        if assurance is None:
            raise ValueError("Une assurance est obligatoire pour toute nouvelle location.")
        if not isinstance(assurance, Assurance):
            raise TypeError("Le paramètre 'assurance' doit être une Assurance.")
        if assurance.id_assurance not in self._assurances:
            raise LookupError(
                f"Assurance introuvable dans l'agence : {assurance.id_assurance}."
            )

        if not est_date_valide(date_debut) or not est_date_valide(date_fin):
            raise TypeError("date_debut et date_fin doivent être des objets date.")
        if date_fin < date_debut:
            raise ValueError(
                f"Dates invalides : la fin ({date_fin}) précède le début ({date_debut})."
            )
        if not client.verifier_validite_permis(date_debut):
            raise ValueError(
                f"Le permis du client {client.nom_complet()} ({client.numero_permis}) "
                "est invalide ou expiré."
            )

        # Construit les LigneOption en figeant le prix catalogue actuel
        lignes = []
        duree = (date_fin - date_debut).days + 1
        if options:
            for item in options:
                if isinstance(item, tuple) and len(item) == 2:
                    opt, quantite = item
                    if not isinstance(opt, OptionLocation):
                        raise TypeError("Option invalide dans la liste d'options.")
                    if opt.id_option not in self._options:
                        raise LookupError(f"Option introuvable : {opt.id_option}.")
                    lignes.append(LigneOption(opt, quantite, opt.prix, duree))
                elif isinstance(item, LigneOption):
                    if item.option.id_option not in self._options:
                        raise LookupError(f"Option introuvable : {item.option.id_option}.")
                    lignes.append(item)
                else:
                    raise TypeError(
                        "Chaque option doit être un `LigneOption` ou un couple `(OptionLocation, quantite)`."
                    )

        if not self.verifier_disponibilite(voiture, date_debut, date_fin):
            raise RuntimeError(
                f"La voiture '{voiture.immatriculation}' n'est pas disponible "
                f"du {date_debut.isoformat()} au {date_fin.isoformat()}."
            )

        self._compteur_locations += 1
        reference = f"LOC-{self._compteur_locations:03d}"

        location = Location(
            reference=reference,
            client=client,
            voiture=voiture,
            employe=employe,
            date_debut=date_debut,
            date_fin=date_fin,
            mode_paiement=mode_paiement,
            assurance=assurance,
            options=lignes,
        )
        location.confirmer_location()
        self._locations[reference] = location
        self.actualiser_disponibilite_voiture(voiture)
        if self._db is not None:
            self._db.sauvegarder_location(self.id_agence, location)
            self._db.sauvegarder_voiture(self.id_agence, voiture)
        return location

    def modifier_location(
        self,
        reference,
        voiture=None,
        date_debut=None,
        date_fin=None,
        assurance=None,
        assurance_fournie=False,
        options=None,
        mode_paiement=None,
    ):
        """Modifie une location active non facturée en vérifiant tous les conflits."""
        from models import MODES_PAIEMENT_AUTORISES

        location = self.chercher_location(reference)
        if location is None:
            raise LookupError(f"Location introuvable : {reference}")
        if location.statut != StatutLocation.ACTIVE:
            raise RuntimeError(
                f"Impossible de modifier la location {location.reference} "
                f"(statut actuel : {location.statut.value})."
            )
        if location.facture is not None or location.reference in self._factures:
            raise RuntimeError(
                f"Impossible de modifier la location {location.reference} : "
                "une facture a déjà été émise."
            )

        ancienne_voiture = location.voiture
        nouvelle_voiture = voiture if voiture is not None else location.voiture
        if not isinstance(nouvelle_voiture, Voiture):
            raise TypeError("Le paramètre 'voiture' doit être une Voiture.")
        if nouvelle_voiture.immatriculation not in self._voitures:
            raise LookupError(
                f"Voiture introuvable dans l'agence : {nouvelle_voiture.immatriculation}."
            )

        nouveau_debut = date_debut if date_debut is not None else location.date_debut
        nouvelle_fin = date_fin if date_fin is not None else location.date_fin
        if not est_date_valide(nouveau_debut) or not est_date_valide(nouvelle_fin):
            raise TypeError("date_debut et date_fin doivent être des objets date.")
        if nouvelle_fin < nouveau_debut:
            raise ValueError(
                f"Dates invalides : la fin ({nouvelle_fin}) précède le début ({nouveau_debut})."
            )

        if not location.client.verifier_validite_permis(nouveau_debut):
            raise ValueError(
                f"Le permis du client {location.client.nom_complet()} "
                f"({location.client.numero_permis}) est invalide ou expiré."
            )

        if assurance_fournie:
            if assurance is None:
                raise ValueError("Une assurance est obligatoire pour toute location.")
            if not isinstance(assurance, Assurance):
                raise TypeError("Le paramètre 'assurance' doit être une Assurance.")
            if assurance.id_assurance not in self._assurances:
                raise LookupError(
                    f"Assurance introuvable dans l'agence : {assurance.id_assurance}."
                )
            nouvelle_assurance = assurance
        else:
            nouvelle_assurance = location.assurance
            if nouvelle_assurance is None:
                raise ValueError(
                    "Une assurance valide doit être sélectionnée pour modifier cette location."
                )

        if mode_paiement is not None:
            paiement = verifier_texte_non_vide(mode_paiement, "mode_paiement")
            if paiement not in MODES_PAIEMENT_AUTORISES:
                raise ValueError(
                    f"Mode de paiement invalide : {paiement!r} "
                    f"(attendu : {', '.join(MODES_PAIEMENT_AUTORISES)})."
                )
        else:
            paiement = location.mode_paiement

        if not self.verifier_disponibilite(
            nouvelle_voiture,
            nouveau_debut,
            nouvelle_fin,
            exclure_reference=location.reference,
        ):
            raise RuntimeError(
                f"La voiture '{nouvelle_voiture.immatriculation}' n'est pas disponible "
                f"du {nouveau_debut.isoformat()} au {nouvelle_fin.isoformat()}."
            )

        nouvelle_duree = (nouvelle_fin - nouveau_debut).days + 1
        if options is not None:
            nouvelles_lignes = []
            for item in options:
                if isinstance(item, tuple) and len(item) == 2:
                    opt, quantite = item
                    if not isinstance(opt, OptionLocation):
                        raise TypeError("Option invalide dans la liste d'options.")
                    if opt.id_option not in self._options:
                        raise LookupError(f"Option introuvable : {opt.id_option}.")
                    nouvelles_lignes.append(LigneOption(opt, quantite, opt.prix, nouvelle_duree))
                elif isinstance(item, LigneOption):
                    if item.option.id_option not in self._options:
                        raise LookupError(f"Option introuvable : {item.option.id_option}.")
                    nouvelles_lignes.append(
                        LigneOption(item.option, item.quantite, item.prix_unitaire, nouvelle_duree)
                    )
                else:
                    raise TypeError(
                        "Chaque option doit être un `LigneOption` ou un couple `(OptionLocation, quantite)`."
                    )
        else:
            nouvelles_lignes = [
                LigneOption(l.option, l.quantite, l.prix_unitaire, nouvelle_duree)
                for l in location.lignes_options
            ]

        # Applique les modifications uniquement après validation complète
        if nouvelle_voiture.immatriculation != location.voiture.immatriculation:
            location.tarif_voiture_applique = float(nouvelle_voiture.prix_journalier)
        if (
            location.assurance is None
            or nouvelle_assurance.id_assurance != location.assurance.id_assurance
        ):
            location.tarif_assurance_applique = float(nouvelle_assurance.prix_journalier)

        location.voiture = nouvelle_voiture
        location.date_debut = nouveau_debut
        location.date_fin = nouvelle_fin
        location.assurance = nouvelle_assurance
        location.mode_paiement = paiement
        location._lignes_options = nouvelles_lignes
        location.calculer_montant_total()

        self.actualiser_disponibilite_voiture(ancienne_voiture)
        self.actualiser_disponibilite_voiture(nouvelle_voiture)
        if self._db is not None:
            self._db.sauvegarder_location(self.id_agence, location)
            self._db.sauvegarder_voiture(self.id_agence, ancienne_voiture)
            if nouvelle_voiture.immatriculation != ancienne_voiture.immatriculation:
                self._db.sauvegarder_voiture(self.id_agence, nouvelle_voiture)
        return location

    def chercher_location(self, reference):
        """Recherche une location par sa référence (insensible à la casse)."""
        code = normaliser_code(reference, "reference")
        return self._locations.get(code)

    def lister_locations(self, statut=None):
        """Retourne les locations (filtrables par `StatutLocation`)."""
        resultat = list(self._locations.values())
        if statut is not None and str(statut).strip():
            cible = convertir_enum(statut, StatutLocation, "statut")
            resultat = [loc for loc in resultat if loc.statut == cible]
        return resultat

    def generer_facture(self, reference_location):
        """Génère la facture unique d'une location (refuse tout doublon)."""
        location = self.chercher_location(reference_location)
        if location is None:
            raise LookupError(f"Location introuvable : {reference_location}")
        if location.facture is not None or location.reference in self._factures:
            raise RuntimeError(
                f"Une facture existe déjà pour la location {location.reference}."
            )

        facture = Facture.depuis_location(location)
        if self._db is not None:
            self._db.sauvegarder_facture(facture)
        location.facture = facture
        self._factures[location.reference] = facture
        return facture

    def chercher_facture(self, reference_location):
        code = normaliser_code(reference_location, "reference_location")
        return self._factures.get(code)

    def lister_factures(self):
        return list(self._factures.values())

    def enregistrer_retour(
        self,
        reference_location,
        date_retour=None,
        observations="",
        etat_vehicule="Bon état",
    ):
        """Enregistre le retour réel d'une voiture et termine sa location."""
        location = self.chercher_location(reference_location)
        if location is None:
            raise LookupError(f"Location introuvable : {reference_location}")
        if location.retour is not None or location.reference in self._retours:
            raise RuntimeError(
                f"Un retour est déjà enregistré pour la location {location.reference}."
            )
        if location.statut != StatutLocation.ACTIVE:
            raise RuntimeError(
                f"Impossible d'enregistrer le retour : location {location.reference} "
                f"au statut {location.statut.value}."
            )

        dt_retour = date_retour or date.today()
        if not est_date_valide(dt_retour):
            raise TypeError("date_retour doit être un objet date.")
        if dt_retour < location.date_debut:
            raise ValueError(
                f"La date de retour ({dt_retour}) ne peut pas précéder le début "
                f"de la location ({location.date_debut})."
            )

        self._compteur_retours += 1
        retour = Retour(
            id_retour=self._compteur_retours,
            date_retour=dt_retour,
            observations=observations,
            etat_vehicule=etat_vehicule,
            reference_location=location.reference,
        )
        location.retour = retour
        location.terminer_location()
        self._retours[location.reference] = retour
        self.actualiser_disponibilite_voiture(location.voiture)
        if self._db is not None:
            self._db.sauvegarder_retour(retour)
            self._db.sauvegarder_location(self.id_agence, location)
            self._db.sauvegarder_voiture(self.id_agence, location.voiture)
        return retour

    def retourner_voiture(
        self,
        reference_location,
        date_retour=None,
        observations="",
        etat_vehicule="Bon état",
    ):
        """Alias métier conforme au diagramme UML : délègue à `enregistrer_retour`."""
        return self.enregistrer_retour(
            reference_location=reference_location,
            date_retour=date_retour,
            observations=observations,
            etat_vehicule=etat_vehicule,
        )

    def lister_retours(self):
        return list(self._retours.values())

    def chercher_retour(self, reference_location):
        code = normaliser_code(reference_location, "reference_location")
        return self._retours.get(code)

    def annuler_location(self, reference_location):
        """Annule une location active et actualise la disponibilité de la voiture."""
        location = self.chercher_location(reference_location)
        if location is None:
            raise LookupError(f"Location introuvable : {reference_location}")
        location.annuler_location()
        self.actualiser_disponibilite_voiture(location.voiture)
        if self._db is not None:
            self._db.sauvegarder_location(self.id_agence, location)
            self._db.sauvegarder_voiture(self.id_agence, location.voiture)
        return location

    def historique_client(self, id_client):
        """Retourne toutes les locations associées à un client."""
        client = self.chercher_client(id_client)
        if client is None:
            raise LookupError(f"Client introuvable : {id_client}")
        return [
            loc for loc in self._locations.values() if loc.client.id == client.id
        ]

    # =================================================================
    # STATISTIQUES RÉELLES
    # =================================================================

    def statistiques(self):
        """Calcule les indicateurs du dashboard uniquement depuis les données réelles."""
        voitures = self.lister_voitures()
        locations = self.lister_locations()

        voitures_dispo = sum(1 for v in voitures if self.statut_voiture(v) == "Disponible")
        voitures_reservees = sum(1 for v in voitures if self.statut_voiture(v) == "Réservée")
        voitures_louees = sum(1 for v in voitures if self.statut_voiture(v) == "Louée")
        actives = sum(1 for loc in locations if loc.statut == StatutLocation.ACTIVE)
        terminees = sum(1 for loc in locations if loc.statut == StatutLocation.TERMINEE)
        annulees = sum(1 for loc in locations if loc.statut == StatutLocation.ANNULEE)
        revenus = round(
            sum(
                loc.montant_total
                for loc in locations
                if loc.statut != StatutLocation.ANNULEE
            ),
            2,
        )

        return {
            "id_agence": self.id_agence,
            "nom_agence": self.nom,
            "total_voitures": len(voitures),
            "voitures_disponibles": voitures_dispo,
            "voitures_reservees": voitures_reservees,
            "voitures_louees": voitures_louees,
            "total_clients": len(self._clients),
            "total_employes": len(self._employes),
            "total_assurances": len(self._assurances),
            "total_options": len(self._options),
            "locations_actives": actives,
            "locations_terminees": terminees,
            "locations_annulees": annulees,
            "total_locations": len(locations),
            "total_factures": len(self._factures),
            "total_retours": len(self._retours),
            "revenus_calcules": revenus,
        }
