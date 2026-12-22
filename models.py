"""Modèles métier de RentCar Manager (Python avancé — EST Tétouan, IA S3).

Ce fichier définit 10 des 11 classes métier du diagramme UML officiel
(la 11e classe, `Agence`, se trouve dans `agence.py`) ainsi que les 3 Enum :

Énumérations :
- `StatutLocation` : ACTIVE, TERMINEE, ANNULEE
- `TypeCarburant` : ESSENCE, DIESEL, HYBRIDE, ELECTRIQUE
- `CategorieVoiture` : ECONOMIQUE, BERLINE, SUV, LUXE, UTILITAIRE

Classes métier dans ce fichier :
1. `Personne`       (classe mère de `Client` et `Employe`)
2. `Client`         (hérite de `Personne`)
3. `Employe`        (hérite de `Personne`)
4. `Voiture`        (classe autonome — pas de classe `Vehicule`)
5. `Assurance`
6. `OptionLocation`
7. `LigneOption`    (classe d'association entre `Location` et `OptionLocation`)
8. `Location`       (contrat de location, composition de `LigneOption`)
9. `Facture`        (récapitulatif financier généré via `@classmethod`)
10. `Retour`        (retour réel d'une voiture louée)

Gestion des erreurs (exceptions Python standard — pas de classe personnalisée) :
- `ValueError` / `TypeError` : données ou formats invalides  -> HTTP 400
- `LookupError`              : ressource introuvable          -> HTTP 404
- `RuntimeError`             : conflit métier / état invalide -> HTTP 409
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
import math
import unicodedata


# =====================================================================
# 1. LES 3 ÉNUMÉRATIONS OFFICIELLES
# =====================================================================

class StatutLocation(str, Enum):
    """États autorisés d'une location.

    Hériter de `str` en plus de `Enum` facilite la conversion vers JSON
    tout en garantissant une liste fermée de valeurs valides.
    """

    ACTIVE = "ACTIVE"
    TERMINEE = "TERMINEE"
    ANNULEE = "ANNULEE"


class TypeCarburant(str, Enum):
    """Types de carburant proposés pour une voiture."""

    ESSENCE = "ESSENCE"
    DIESEL = "DIESEL"
    HYBRIDE = "HYBRIDE"
    ELECTRIQUE = "ELECTRIQUE"


class CategorieVoiture(str, Enum):
    """Catégories commerciales des voitures de l'agence."""

    ECONOMIQUE = "ECONOMIQUE"
    BERLINE = "BERLINE"
    SUV = "SUV"
    LUXE = "LUXE"
    UTILITAIRE = "UTILITAIRE"


# Valeurs autorisées pour les champs métier à choix contrôlé
MODES_TARIFICATION_OPTION = ("journalier", "forfait")
MODES_PAIEMENT_AUTORISES = ("Espèces", "Carte", "Virement", "Chèque")
ETATS_VEHICULE_SUGGERES = ("Excellent", "Bon état", "Rayures légères", "À réviser")


# =====================================================================
# 2. FONCTIONS DE VALIDATION PARTAGÉES
# =====================================================================

def verifier_texte_non_vide(valeur, nom_champ):
    """Vérifie qu'une valeur est une chaîne non vide et retire les espaces."""
    if not isinstance(valeur, str) or not valeur.strip():
        raise ValueError(f"Le champ '{nom_champ}' doit être un texte non vide.")
    return valeur.strip()


def normaliser_code(valeur, nom_champ="code"):
    """Valide une chaîne non vide et la passe en majuscules.

    Exemple : " 12345-a-1 " -> "12345-A-1".
    Empêche aussi les erreurs `TypeError: unhashable type` si Flask reçoit
    une liste ou un dictionnaire JSON à la place d'une chaîne.
    """
    return verifier_texte_non_vide(valeur, nom_champ).upper()


def est_entier(valeur):
    """Retourne True uniquement pour un vrai `int` (exclut `bool` et `float`)."""
    return type(valeur) is int


def est_nombre_fini(valeur):
    """Retourne True pour un `int`/`float` fini (exclut `bool`, `NaN`, `inf`)."""
    return (
        isinstance(valeur, (int, float))
        and not isinstance(valeur, bool)
        and math.isfinite(valeur)
    )


def est_date_valide(valeur):
    """Retourne True uniquement pour `datetime.date` (exclut `datetime`)."""
    return isinstance(valeur, date) and not isinstance(valeur, datetime)


def verifier_entier_positif(valeur, nom_champ):
    """Vérifie qu'une valeur est un entier strictement positif."""
    if not est_entier(valeur) or valeur <= 0:
        raise ValueError(
            f"Le champ '{nom_champ}' doit être un entier positif (reçu : {valeur!r})."
        )
    return valeur


def verifier_email(email):
    """Vérifie un format simple et lisible pour une adresse email."""
    texte = verifier_texte_non_vide(email, "email")
    if " " in texte or texte.count("@") != 1:
        raise ValueError(f"Adresse email invalide : {texte}")
    partie_locale, domaine = texte.split("@")
    if not partie_locale or "." not in domaine:
        raise ValueError(f"Adresse email invalide : {texte}")
    if any(not morceau for morceau in domaine.split(".")):
        raise ValueError(f"Adresse email invalide : {texte}")
    return texte


def _sans_accents_majuscules(texte):
    """Normalise une chaîne en majuscules sans accents (ex. 'Économique' -> 'ECONOMIQUE')."""
    decompose = unicodedata.normalize("NFKD", texte.strip())
    sans_accents = "".join(c for c in decompose if not unicodedata.combining(c))
    return sans_accents.upper()


def convertir_enum(valeur, classe_enum, nom_champ):
    """Convertit une chaîne (nom ou valeur, avec ou sans accents) vers `classe_enum`."""
    if isinstance(valeur, classe_enum):
        return valeur
    if isinstance(valeur, str):
        texte = _sans_accents_majuscules(valeur)
        for membre in classe_enum:
            if membre.name == texte or _sans_accents_majuscules(membre.value) == texte:
                return membre
    valeurs = ", ".join(m.value for m in classe_enum)
    raise ValueError(
        f"Valeur invalide pour '{nom_champ}' : {valeur!r} (attendu : {valeurs})."
    )


def serialiser_enum(classe_enum):
    """Retourne les valeurs d'une Enum sous forme de liste pour JSON / Jinja2."""
    return [membre.value for membre in classe_enum]


# =====================================================================
# 3. CLASSE 1 — Personne (classe mère de Client et Employe)
# =====================================================================

@dataclass
class Personne:
    """Classe mère centralisant les informations communes aux clients et employés.

    Concepts POO démontrés :
    - `@dataclass` : génère automatiquement `__init__`, `__repr__` et `__eq__`.
    - `__post_init__` : valide les données dès la création de l'objet.
    - Héritage : sert de base à `Client` et `Employe`.
    """

    id: int
    nom: str
    prenom: str
    telephone: str
    email: str

    def __post_init__(self):
        # Appelée automatiquement juste après le constructeur généré par @dataclass.
        self.id = verifier_entier_positif(self.id, "id")
        self.nom = verifier_texte_non_vide(self.nom, "nom")
        self.prenom = verifier_texte_non_vide(self.prenom, "prenom")
        self.telephone = verifier_texte_non_vide(self.telephone, "telephone")
        self.email = verifier_email(self.email)

    def nom_complet(self):
        """Retourne le prénom suivi du nom."""
        return f"{self.prenom} {self.nom}"

    def afficher_role(self):
        """Retourne le rôle générique (redéfini dans Client et Employe)."""
        return "Personne"


# =====================================================================
# 4. CLASSE 2 — Client (hérite de Personne)
# =====================================================================

@dataclass
class Client(Personne):
    """Représente un client de l'agence.

    Hérite de `Personne` (réutilise `id`, `nom`, `prenom`, `telephone`, `email`).
    Ajoute les informations de permis de conduire exigées avant toute location.
    """

    numero_permis: str
    date_obtention_permis: date

    def __post_init__(self):
        # `super().__post_init__()` exécute d'abord les validations de Personne.
        super().__post_init__()
        self.numero_permis = normaliser_code(self.numero_permis, "numero_permis")
        if not est_date_valide(self.date_obtention_permis):
            raise TypeError(
                "Le champ 'date_obtention_permis' doit être un objet date."
            )

    def verifier_validite_permis(self, date_reference=None):
        """Vérifie si le permis du client est valide à la date donnée.

        Règle métier simple et claire :
        - numéro de permis d'au moins 4 caractères ;
        - date d'obtention non future (`<= date_reference`) ;
        - permis obtenu depuis au maximum 10 ans (`<= 3652` jours).
        """
        aujourdhui = date.today()
        cible = date_reference or aujourdhui
        if len(self.numero_permis) < 4:
            return False
        if self.date_obtention_permis > aujourdhui or self.date_obtention_permis > cible:
            return False
        anciennete_jours = (cible - self.date_obtention_permis).days
        return anciennete_jours <= 3652

    def afficher_role(self):
        """Retourne le rôle du client."""
        return "Client"


# =====================================================================
# 5. CLASSE 3 — Employe (hérite de Personne)
# =====================================================================

@dataclass
class Employe(Personne):
    """Représente un employé de l'agence responsable de locations.

    Distinction essentielle :
    - `id` : identifiant interne hérité de `Personne` (entier).
    - `matricule` : identifiant professionnel unique de l'employé (texte).
    Ne jamais confondre avec `numero_permis` (client) ni `immatriculation` (voiture).
    """

    matricule: str
    poste: str

    def __post_init__(self):
        super().__post_init__()
        self.matricule = normaliser_code(self.matricule, "matricule")
        self.poste = verifier_texte_non_vide(self.poste, "poste")

    def afficher_role(self):
        """Retourne le rôle complet de l'employé."""
        return f"Employé ({self.poste})"


# =====================================================================
# 6. CLASSE 4 — Voiture (classe autonome, sans Vehicule)
# =====================================================================

class Voiture:
    """Représente exclusivement une voiture louable par l'agence.

    Utilise un `__init__` classique + `@property` / `@setter` pour empêcher
    toute modification invalide de `prix_journalier` ou `immatriculation`
    même après la création de l'objet.
    """

    def __init__(
        self,
        immatriculation,
        marque,
        modele,
        annee,
        prix_journalier,
        nombre_places,
        type_carburant,
        categorie,
        disponible=True,
    ):
        self.immatriculation = immatriculation  # passe par le setter
        self.marque = verifier_texte_non_vide(marque, "marque")
        self.modele = verifier_texte_non_vide(modele, "modele")

        annee_max = date.today().year + 1
        if not est_entier(annee) or not (1950 <= annee <= annee_max):
            raise ValueError(
                f"Année invalide : {annee} (attendue entre 1950 et {annee_max})."
            )
        self.annee = annee

        self.prix_journalier = prix_journalier  # passe par le setter

        if not est_entier(nombre_places) or nombre_places <= 0:
            raise ValueError(
                f"Nombre de places invalide : {nombre_places} (entier positif attendu)."
            )
        self.nombre_places = nombre_places

        self.type_carburant = convertir_enum(
            type_carburant, TypeCarburant, "type_carburant"
        )
        self.categorie = convertir_enum(categorie, CategorieVoiture, "categorie")

        if type(disponible) is not bool:
            raise ValueError("Le champ 'disponible' doit être un booléen.")
        self._disponible = disponible

    @property
    def immatriculation(self):
        """Getter : plaque d'immatriculation normalisée en majuscules."""
        return self._immatriculation

    @immatriculation.setter
    def immatriculation(self, valeur):
        """Setter : empêche une plaque vide et normalise la casse."""
        self._immatriculation = normaliser_code(valeur, "immatriculation")

    @property
    def prix_journalier(self):
        """Getter : tarif journalier protégé."""
        return self._prix_journalier

    @prix_journalier.setter
    def prix_journalier(self, valeur):
        """Setter : refuse prix négatif, nul, booléen, NaN ou infini."""
        if not est_nombre_fini(valeur) or valeur <= 0:
            raise ValueError(
                f"Prix journalier invalide : {valeur} (nombre fini positif attendu)."
            )
        self._prix_journalier = float(valeur)

    @property
    def disponible(self):
        """Getter : indique si la voiture est actuellement disponible."""
        return self._disponible

    @disponible.setter
    def disponible(self, valeur):
        """Setter : n'accepte qu'un booléen."""
        if type(valeur) is not bool:
            raise ValueError("Le champ 'disponible' doit être un booléen.")
        self._disponible = valeur

    def calculer_prix(self, jours):
        """Calcule le prix de base de la voiture pour `jours` jours."""
        if not est_entier(jours) or jours <= 0:
            raise ValueError(f"Nombre de jours invalide : {jours} (entier > 0 attendu).")
        return round(self._prix_journalier * jours, 2)

    def libelle_complet(self):
        """Retourne un libellé lisible pour les tableaux et factures."""
        return f"{self.marque} {self.modele} ({self._immatriculation})"

    def __repr__(self):
        return (
            f"Voiture(immatriculation={self._immatriculation!r}, marque={self.marque!r}, "
            f"modele={self.modele!r}, annee={self.annee}, "
            f"prix_journalier={self._prix_journalier}, disponible={self._disponible}, "
            f"nombre_places={self.nombre_places}, "
            f"type_carburant={self.type_carburant.value!r}, "
            f"categorie={self.categorie.value!r})"
        )

    def __eq__(self, autre):
        if type(self) is not type(autre):
            return False
        return (
            self._immatriculation == autre._immatriculation
            and self.marque == autre.marque
            and self.modele == autre.modele
            and self.annee == autre.annee
            and self._prix_journalier == autre._prix_journalier
            and self.nombre_places == autre.nombre_places
            and self.type_carburant == autre.type_carburant
            and self.categorie == autre.categorie
        )


# =====================================================================
# 7. CLASSE 7 — Assurance
# =====================================================================

@dataclass
class Assurance:
    """Formule d'assurance optionnelle facturée par jour de location."""

    id_assurance: int
    nom: str
    prix_journalier: float

    def __post_init__(self):
        self.id_assurance = verifier_entier_positif(self.id_assurance, "id_assurance")
        self.nom = verifier_texte_non_vide(self.nom, "nom")
        if not est_nombre_fini(self.prix_journalier) or self.prix_journalier < 0:
            raise ValueError(
                f"Prix journalier d'assurance invalide : {self.prix_journalier}."
            )
        self.prix_journalier = float(self.prix_journalier)


# =====================================================================
# 8. CLASSE 8 — OptionLocation
# =====================================================================

@dataclass
class OptionLocation:
    """Option supplémentaire proposée par l'agence (GPS, siège bébé, etc.).

    `mode_tarification` vaut :
    - `"journalier"` : multiplié par la quantité et le nombre de jours ;
    - `"forfait"`    : montant unique multiplié uniquement par la quantité.
    """

    id_option: int
    nom: str
    mode_tarification: str
    prix: float

    def __post_init__(self):
        self.id_option = verifier_entier_positif(self.id_option, "id_option")
        self.nom = verifier_texte_non_vide(self.nom, "nom")
        if not isinstance(self.mode_tarification, str):
            raise ValueError("Le mode de tarification doit être une chaîne.")
        mode = self.mode_tarification.strip().lower()
        if mode not in MODES_TARIFICATION_OPTION:
            raise ValueError(
                f"Mode de tarification invalide : {self.mode_tarification!r} "
                f"(attendu : {', '.join(MODES_TARIFICATION_OPTION)})."
            )
        self.mode_tarification = mode
        if not est_nombre_fini(self.prix) or self.prix < 0:
            raise ValueError(f"Prix d'option invalide : {self.prix}.")
        self.prix = float(self.prix)


# =====================================================================
# 9. CLASSE 9 — LigneOption (classe d'association / composition)
# =====================================================================

@dataclass
class LigneOption:
    """Option sélectionnée dans une `Location`, avec quantité et prix figé.

    Pourquoi conserver `prix_unitaire` ici ?
    Si le tarif du catalogue `OptionLocation` change plus tard, le montant
    historique de la location déjà enregistrée ne bouge pas.
    """

    option: OptionLocation
    quantite: int
    prix_unitaire: float
    nb_jours: int = 1

    def __post_init__(self):
        if not isinstance(self.option, OptionLocation):
            raise TypeError("L'option doit être une instance de OptionLocation.")
        self.quantite = verifier_entier_positif(self.quantite, "quantite")
        if not est_nombre_fini(self.prix_unitaire) or self.prix_unitaire < 0:
            raise ValueError(f"Prix unitaire invalide : {self.prix_unitaire}.")
        self.prix_unitaire = float(self.prix_unitaire)
        self.nb_jours = verifier_entier_positif(self.nb_jours, "nb_jours")

    def calculer_sous_total(self):
        """Calcule le sous-total de cette ligne selon le mode de l'option."""
        if self.option.mode_tarification == "journalier":
            return round(self.quantite * self.prix_unitaire * self.nb_jours, 2)
        return round(self.quantite * self.prix_unitaire, 2)


# =====================================================================
# 10. CLASSE 10 — Facture (récapitulatif financier)
# =====================================================================

@dataclass
class Facture:
    """Récapitulatif financier généré pour une location (pas de paiement bancaire).

    Démontre `field(default_factory=list)` pour éviter de partager une liste
    entre plusieurs factures, et `@classmethod` pour `depuis_location()`.
    """

    numero: str
    date_emission: date
    montant_location: float
    montant_assurance: float
    montant_options: float
    montant_total: float
    reference_location: str = ""
    details_options: list = field(default_factory=list)

    @classmethod
    def depuis_location(cls, location, numero=None):
        """Construit une `Facture` complète à partir d'un objet `Location`."""
        if not isinstance(location, Location):
            raise TypeError("Une facture doit être générée depuis une Location.")

        num = normaliser_code(numero, "numero") if numero else f"FAC-{location.reference}"
        montant_loc = location.calculer_montant_location()
        montant_ass = location.calculer_montant_assurance()
        montant_opt = location.calculer_montant_options()
        total = round(montant_loc + montant_ass + montant_opt, 2)

        details = [
            {
                "id_option": ligne.option.id_option,
                "nom": ligne.option.nom,
                "mode_tarification": ligne.option.mode_tarification,
                "quantite": ligne.quantite,
                "prix_unitaire": ligne.prix_unitaire,
                "sous_total": ligne.calculer_sous_total(),
            }
            for ligne in location.lignes_options
        ]

        return cls(
            numero=num,
            date_emission=date.today(),
            montant_location=montant_loc,
            montant_assurance=montant_ass,
            montant_options=montant_opt,
            montant_total=total,
            reference_location=location.reference,
            details_options=details,
        )


# =====================================================================
# 11. CLASSE 11 — Retour (retour réel d'une voiture louée)
# =====================================================================

@dataclass
class Retour:
    """Représente le retour effectif d'une voiture à la fin d'une location."""

    id_retour: int
    date_retour: date
    observations: str
    etat_vehicule: str
    reference_location: str = ""

    def __post_init__(self):
        self.id_retour = verifier_entier_positif(self.id_retour, "id_retour")
        if not est_date_valide(self.date_retour):
            raise TypeError("Le champ 'date_retour' doit être un objet date.")
        if not isinstance(self.observations, str):
            raise ValueError("Le champ 'observations' doit être un texte.")
        self.observations = self.observations.strip()
        self.etat_vehicule = verifier_texte_non_vide(self.etat_vehicule, "etat_vehicule")


# =====================================================================
# 12. CLASSE 6 — Location (contrat central et relations UML)
# =====================================================================

class Location:
    """Contrat de location liant un client, une voiture et un employé responsable.

    Relations UML :
    - 1 `Client` (avec permis vérifié)
    - 1 `Voiture`
    - 1 `Employe` responsable
    - 0..1 `Assurance` (tarif journalier figé au moment de la réservation)
    - 0..* `LigneOption` (composition : créées et possédées par la location)
    - 0..1 `Facture`
    - 0..1 `Retour`
    """

    def __init__(
        self,
        reference,
        client,
        voiture,
        employe,
        date_debut,
        date_fin,
        mode_paiement="Espèces",
        assurance=None,
        options=None,
    ):
        self.reference = normaliser_code(reference, "reference")

        if not isinstance(client, Client):
            raise TypeError("Le client doit être une instance de Client.")
        if not isinstance(voiture, Voiture):
            raise TypeError("La voiture doit être une instance de Voiture.")
        if not isinstance(employe, Employe):
            raise TypeError("L'employé responsable doit être une instance de Employe.")
        if assurance is None:
            raise ValueError("Une assurance est obligatoire pour toute nouvelle location.")
        if not isinstance(assurance, Assurance):
            raise TypeError("L'assurance doit être une instance de Assurance.")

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

        paiement = verifier_texte_non_vide(mode_paiement, "mode_paiement")
        if paiement not in MODES_PAIEMENT_AUTORISES:
            raise ValueError(
                f"Mode de paiement invalide : {paiement!r} "
                f"(attendu : {', '.join(MODES_PAIEMENT_AUTORISES)})."
            )

        self.client = client
        self.voiture = voiture
        self.employe = employe
        self.date_debut = date_debut
        self.date_fin = date_fin
        self.mode_paiement = paiement

        # On fige le tarif journalier de l'assurance et de la voiture
        # au moment de la réservation pour préserver l'historique financier.
        self.assurance = assurance
        self.tarif_assurance_applique = (
            float(assurance.prix_journalier) if assurance is not None else 0.0
        )
        self.tarif_voiture_applique = float(voiture.prix_journalier)

        # Composition : chaque LigneOption appartient exclusivement à cette Location.
        self._lignes_options = []
        duree = self.calculer_duree()
        if options:
            for item in options:
                if isinstance(item, LigneOption):
                    ligne = LigneOption(
                        option=item.option,
                        quantite=item.quantite,
                        prix_unitaire=item.prix_unitaire,
                        nb_jours=duree,
                    )
                    self._lignes_options.append(ligne)
                else:
                    raise TypeError(
                        "Chaque option doit être une instance de LigneOption."
                    )

        self._statut = StatutLocation.ACTIVE
        self._montant_total = 0.0
        self.facture = None
        self.retour = None
        self.calculer_montant_total()

    @property
    def statut(self):
        """Statut en lecture seule : évolue uniquement via les méthodes métier."""
        return self._statut

    @property
    def montant_total(self):
        """Montant total en lecture seule, toujours calculé par la classe."""
        return self._montant_total

    @property
    def lignes_options(self):
        """Retourne une copie de la liste pour protéger la composition interne."""
        return list(self._lignes_options)

    def ajouter_option(self, option, quantite=1):
        """Ajoute une option à une location active en figeant son prix unitaire."""
        if self._statut != StatutLocation.ACTIVE:
            raise RuntimeError(
                f"Impossible d'ajouter une option : location {self.reference} non active."
            )
        if not isinstance(option, OptionLocation):
            raise TypeError("L'option doit être une instance de OptionLocation.")
        ligne = LigneOption(
            option=option,
            quantite=quantite,
            prix_unitaire=option.prix,
            nb_jours=self.calculer_duree(),
        )
        self._lignes_options.append(ligne)
        self.calculer_montant_total()
        return ligne

    def calculer_duree(self):
        """Calcule la durée inclusive : `(date_fin - date_debut).days + 1`."""
        return (self.date_fin - self.date_debut).days + 1

    def calculer_montant_location(self):
        """Montant de la voiture (tarif figé × nombre de jours)."""
        return round(self.tarif_voiture_applique * self.calculer_duree(), 2)

    def calculer_montant_assurance(self):
        """Montant de l'assurance (tarif figé × nombre de jours)."""
        if self.assurance is None:
            return 0.0
        return round(self.tarif_assurance_applique * self.calculer_duree(), 2)

    def calculer_montant_options(self):
        """Somme des sous-totaux de toutes les lignes d'option."""
        return round(
            sum(ligne.calculer_sous_total() for ligne in self._lignes_options), 2
        )

    def calculer_montant_total(self):
        """Calcule et mémorise : voiture + assurance + options."""
        total = (
            self.calculer_montant_location()
            + self.calculer_montant_assurance()
            + self.calculer_montant_options()
        )
        self._montant_total = round(total, 2)
        return self._montant_total

    def confirmer_location(self):
        """Vérifie et confirme une location encore active."""
        if self._statut != StatutLocation.ACTIVE:
            raise RuntimeError(
                f"Impossible de confirmer la location {self.reference} "
                f"(statut actuel : {self._statut.value})."
            )
        self.calculer_montant_total()

    def annuler_location(self):
        """Passe une location active à ANNULEE (impossible si terminée/annulée)."""
        if self._statut != StatutLocation.ACTIVE:
            raise RuntimeError(
                f"Impossible d'annuler la location {self.reference} "
                f"(statut actuel : {self._statut.value})."
            )
        self._statut = StatutLocation.ANNULEE

    def terminer_location(self):
        """Passe une location active à TERMINEE (impossible si déjà close)."""
        if self._statut != StatutLocation.ACTIVE:
            raise RuntimeError(
                f"Impossible de terminer la location {self.reference} "
                f"(statut actuel : {self._statut.value})."
            )
        self._statut = StatutLocation.TERMINEE

    def __repr__(self):
        return (
            f"Location(reference={self.reference!r}, client={self.client.id}, "
            f"voiture={self.voiture.immatriculation!r}, employe={self.employe.matricule!r}, "
            f"date_debut={self.date_debut.isoformat()!r}, "
            f"date_fin={self.date_fin.isoformat()!r}, "
            f"statut={self._statut.value!r}, montant_total={self._montant_total})"
        )
