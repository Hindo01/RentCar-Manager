# Guide de compréhension et de soutenance — RentCar Manager

**Module :** Python avancé — IA S3 — EST Tétouan  
**Soutenance :** mercredi 23 décembre 2026

Ce guide permet à chacun des trois membres du groupe d'expliquer clairement les **11 classes métier**, les **3 énumérations**, les **relations UML**, les **règles métier**, l'**API Flask**, le **frontend** et les **tests**.

---

## 1. Présentation, contexte et problématique

**RentCar Manager** est une application web Python / Flask de gestion d'une agence de location de voitures.

- **Problématique :** gérer manuellement des réservations entraîne des conflits de dates (deux clients sur la même voiture), des erreurs de calcul de prix, l'oubli du contrôle du permis de conduire et la perte d'historique après un retour.
- **Objectif :** concevoir un modèle orienté objet rigoureux et propre, puis l'exposer via une API REST Flask et une interface web simple, moderne et réactive.

## 2. Acteurs

1. **Employé de l'agence** (`Employe`) : gère le parc, les clients, les assurances/options, crée les locations, génère les factures et enregistre les retours.
2. **Client** (`Client`) : titulaire d'un permis de conduire valide, il loue une ou plusieurs voitures dans le temps.

## 3. Fonctionnalités principales

- Gestion complète (ajout, modification, recherche, filtrage) des voitures, clients, employés, assurances et options.
- Création et suivi des locations (contrôle du permis, dates, disponibilité, chevauchement, tarifs figés, durée inclusive, annulation).
- Génération unique de facture récapitulative par location (`Facture.depuis_location`).
- Enregistrement réel du retour (`Retour` avec date, état du véhicule et observations) et libération automatique de la voiture.
- Historique complet conservé (locations terminées et annulées).
- Dashboard affichant des statistiques calculées uniquement depuis les données réelles.

## 4. Architecture du projet

```text
Navigateur (HTML/CSS/JS) ou Postman
        │  Requêtes HTTP / JSON (fetch)
        ▼
  Flask (app.py)          ── valide le format JSON, injecte les Enum Python dans Jinja2
        │  Appels Python
        ▼
  Agence (agence.py)      ── stocke les 8 collections en mémoire, vérifie les règles métier
        │  Manipule
        ▼
  Modèles (models.py)     ── 10 classes métier + 3 Enum + validations + calculs
```

**Règle d'or :** *les classes métier décident, Flask transmet.*

## 5. Les 11 classes métier

| # | Classe | Fichier | Rôle et attributs clés | Méthodes principales |
| --- | --- | --- | --- | --- |
| 1 | `Personne` | `models.py` | Classe mère (`@dataclass`) de `Client` et `Employe`. Attributs : `id`, `nom`, `prenom`, `telephone`, `email`. | `nom_complet()`, `afficher_role()` |
| 2 | `Client` | `models.py` | Hérite de `Personne`. Ajoute `numero_permis`, `date_obtention_permis`. | `verifier_validite_permis()`, `afficher_role()` |
| 3 | `Employe` | `models.py` | Hérite de `Personne`. Ajoute `matricule` (identifiant pro unique), `poste`. | `afficher_role()` |
| 4 | `Voiture` | `models.py` | Classe autonome (pas de `Vehicule`). Attributs : `immatriculation`, `marque`, `modele`, `annee`, `prix_journalier`, `disponible`, `nombre_places`, `type_carburant`, `categorie`. | `calculer_prix(jours)`, `libelle_complet()` |
| 5 | `Agence` | `agence.py` | Coordonne les 8 collections en mémoire. Attributs : `id_agence`, `nom`, `adresse`, `telephone`. | `ajouter_*`, `modifier_*`, `chercher_*`, `lister_*`, `creer_location()`, `verifier_disponibilite()`, `enregistrer_retour()`, `retourner_voiture()`, `annuler_location()`, `generer_facture()`, `historique_client()`, `statistiques()` |
| 6 | `Location` | `models.py` | Contrat central liant 1 `Client`, 1 `Voiture`, 1 `Employe`, 0..1 `Assurance`, 0..* `LigneOption`, 0..1 `Facture`, 0..1 `Retour`. Attributs : `reference`, `date_debut`, `date_fin`, `statut`, `montant_total`, `mode_paiement`. | `calculer_duree()`, `calculer_montant_location()`, `calculer_montant_assurance()`, `calculer_montant_options()`, `calculer_montant_total()`, `ajouter_option()`, `confirmer_location()`, `annuler_location()`, `terminer_location()` |
| 7 | `Assurance` | `models.py` | Formule d'assurance (`id_assurance`, `nom`, `prix_journalier`). | Validation dans `__post_init__` |
| 8 | `OptionLocation` | `models.py` | Option catalogue (`id_option`, `nom`, `mode_tarification`, `prix`). | Validation (`journalier` ou `forfait`) |
| 9 | `LigneOption` | `models.py` | Classe d'association entre `Location` et `OptionLocation` (`quantite`, `prix_unitaire`, `nb_jours`). | `calculer_sous_total()` |
| 10 | `Facture` | `models.py` | Récapitulatif financier (`numero`, `date_emission`, `montant_location`, `montant_assurance`, `montant_options`, `montant_total`, `details_options`). | `@classmethod depuis_location(location)` |
| 11 | `Retour` | `models.py` | Retour réel (`id_retour`, `date_retour`, `observations`, `etat_vehicule`, `reference_location`). | Validation dans `__post_init__` |

### Distinction importante entre les identifiants
- **`Personne.id` (`int`)** : identifiant interne unique d'un client ou employé.
- **`Employe.matricule` (`str`)** : identifiant professionnel unique d'un employé (ex. `EMP-001`).
- **`Client.numero_permis` (`str`)** : numéro unique du permis de conduire (ex. `MA-2021-4589`).
- **`Voiture.immatriculation` (`str`)** : plaque unique d'une voiture (ex. `12345-A-1`).
- **`Location.reference` (`str`)** : code du contrat de location (ex. `LOC-001`).

## 6. Les 3 Énumérations (`Enum`)

- `StatutLocation` : `ACTIVE`, `TERMINEE`, `ANNULEE` *(note : sur l'image UML initiale figurait `ACTIVEE` ; conformément au cahier des charges écrit et au français grammatical, le code utilise `ACTIVE`)*.
- `TypeCarburant` : `ESSENCE`, `DIESEL`, `HYBRIDE`, `ELECTRIQUE`.
- `CategorieVoiture` : `ECONOMIQUE`, `BERLINE`, `SUV`, `LUXE`, `UTILITAIRE`.

**Pourquoi utiliser `Enum` ?**
- Contrairement à une simple chaîne de caractères, une `Enum` définit un ensemble fermé de valeurs autorisées et empêche les fautes de frappe.
- En héritant de `(str, Enum)`, les membres se convertissent facilement vers JSON (`membre.value`).
- Les templates HTML reçoivent les valeurs directement depuis Python via `@app.context_processor` (`injecter_enums_dans_templates`), et JavaScript peut aussi les lire via `GET /enums` — aucune redéfinition en dur côté frontend.
- Côté backend, `convertir_enum()` valide et normalise même les variantes d'accents/casse (`"Économique"` → `CategorieVoiture.ECONOMIQUE`).

## 7. Diagramme UML exact (correspondant au code final)

```mermaid
classDiagram
    class StatutLocation {
        <<enumeration>>
        ACTIVE
        TERMINEE
        ANNULEE
    }

    class TypeCarburant {
        <<enumeration>>
        ESSENCE
        DIESEL
        HYBRIDE
        ELECTRIQUE
    }

    class CategorieVoiture {
        <<enumeration>>
        ECONOMIQUE
        BERLINE
        SUV
        LUXE
        UTILITAIRE
    }

    class Personne {
        <<dataclass>>
        +int id
        +str nom
        +str prenom
        +str telephone
        +str email
        +nom_complet() str
        +afficher_role() str
    }

    class Client {
        <<dataclass>>
        +str numero_permis
        +date date_obtention_permis
        +verifier_validite_permis() bool
        +afficher_role() str
    }

    class Employe {
        <<dataclass>>
        +str matricule
        +str poste
        +afficher_role() str
    }

    class Voiture {
        -str _immatriculation
        +str marque
        +str modele
        +int annee
        -float _prix_journalier
        -bool _disponible
        +int nombre_places
        +TypeCarburant type_carburant
        +CategorieVoiture categorie
        +calculer_prix(jours: int) float
        +libelle_complet() str
    }

    class Agence {
        +int id_agence
        +str nom
        +str adresse
        +str telephone
        +ajouter_voiture()
        +ajouter_client()
        +ajouter_employe()
        +creer_location() Location
        +verifier_disponibilite() bool
        +enregistrer_retour() Retour
        +retourner_voiture() Retour
        +annuler_location() Location
        +generer_facture() Facture
        +historique_client() list
        +statistiques() dict
    }

    class Location {
        +str reference
        +date date_debut
        +date date_fin
        -StatutLocation _statut
        -float _montant_total
        +str mode_paiement
        +float tarif_voiture_applique
        +float tarif_assurance_applique
        +calculer_duree() int
        +calculer_montant_total() float
        +confirmer_location()
        +annuler_location()
        +terminer_location()
    }

    class Assurance {
        <<dataclass>>
        +int id_assurance
        +str nom
        +float prix_journalier
    }

    class OptionLocation {
        <<dataclass>>
        +int id_option
        +str nom
        +str mode_tarification
        +float prix
    }

    class LigneOption {
        <<dataclass>>
        +OptionLocation option
        +int quantite
        +float prix_unitaire
        +int nb_jours
        +calculer_sous_total() float
    }

    class Facture {
        <<dataclass>>
        +str numero
        +date date_emission
        +float montant_location
        +float montant_assurance
        +float montant_options
        +float montant_total
        +list details_options
        +depuis_location(location: Location)$ Facture
    }

    class Retour {
        <<dataclass>>
        +int id_retour
        +date date_retour
        +str observations
        +str etat_vehicule
    }

    Personne <|-- Client
    Personne <|-- Employe
    Agence "1" o-- "0..*" Voiture
    Agence "1" o-- "0..*" Client
    Agence "1" o-- "1..*" Employe
    Agence "1" o-- "0..*" Location
    Agence "1" o-- "0..*" Assurance
    Agence "1" o-- "0..*" OptionLocation
    Agence "1" o-- "0..*" Facture
    Agence "1" o-- "0..*" Retour
    Location "0..*" --> "1" Client
    Location "0..*" --> "1" Voiture
    Location "0..*" --> "1" Employe
    Location "0..*" --> "0..1" Assurance
    Location "1" *-- "0..*" LigneOption
    LigneOption "0..*" --> "1" OptionLocation
    Location "1" -- "0..1" Facture
    Location "1" -- "0..1" Retour
    Voiture ..> TypeCarburant
    Voiture ..> CategorieVoiture
    Location ..> StatutLocation
```

## 8. Concepts POO utilisés et localisation dans le code

- **Héritage + `super()`** : `Client(Personne)` et `Employe(Personne)` appellent `super().__post_init__()` (`models.py`).
- **`@dataclass` et `__post_init__`** : `Personne`, `Client`, `Employe`, `Assurance`, `OptionLocation`, `LigneOption`, `Facture`, `Retour` (`models.py`).
- **`field(default_factory=list)`** : `Facture.details_options` (`models.py`) — évite de partager une liste entre deux factures.
- **Constructeur `__init__` et `self`** : `Voiture`, `Location` (`models.py`) et `Agence` (`agence.py`).
- **Encapsulation (`_attribut`) + `@property` / `@setter`** :
  - `Voiture` : `_immatriculation`, `_prix_journalier` (vérifie `math.isfinite()` et `> 0`), `_disponible`.
  - `Location` : `_statut`, `_montant_total`, `_lignes_options` en lecture seule (modifiés uniquement par les méthodes métier).
- **Composition** : `Location` possède ses `LigneOption` (crée ses propres instances et expose une copie).
- **Agrégation / Association** : `Agence` référence ses collections ; `Location` référence `Client`, `Voiture`, `Employe`, `Assurance`, `Facture`, `Retour`.
- **Classe d'association** : `LigneOption` entre `Location` et `OptionLocation`.
- **`@classmethod`** : `Facture.depuis_location(cls, location)`.
- **Exceptions standard + `raise` + `try/except`** : `ValueError`/`TypeError` (HTTP `400`), `LookupError` (HTTP `404`), `RuntimeError` (HTTP `409`). Aucune classe `ConflitError`.

## 9. Règles métier essentielles (calculs, disponibilité, retours)

- **Durée inclusive :** `(date_fin - date_debut).days + 1`. Du 10 au 12 = **3 jours**.
- **Détection de chevauchement :** `location.date_debut <= date_fin and date_debut <= location.date_fin` (uniquement sur les locations `ACTIVE` de la même voiture).
- **Historique financier figé :** `Location` copie `tarif_voiture_applique`, `tarif_assurance_applique`, et `LigneOption` copie `prix_unitaire` au moment de la création. Changer ensuite un tarif du catalogue ne modifie jamais les anciennes locations ni leurs factures.
- **Calcul du total :** `montant_location + montant_assurance + montant_options`.
- **Permis valide :** ≥ 4 caractères, date non future (`<= date.today()` et `<= date_debut`), ancienneté ≤ 10 ans (`<= 3652` jours).
- **Facture unique :** une seule `Facture` par `Location` (doublon refusé avec `RuntimeError` → HTTP `409`).
- **Retour unique :** un seul `Retour` par `Location` active ; passe la location à `TERMINEE` et met à jour `voiture.disponible`.

## 10. Tests automatisés

- `python tests/test_models.py` : 3 Enum, absence de `Vehicule`/`ConflitError`, héritage `Personne`/`Client`/`Employe`, permis valide/futur/expiré, encapsulation `Voiture` (`NaN`, `inf`, `-10`), assurances/options/`LigneOption`, tarifs figés, `Facture.depuis_location`, `Retour` et transitions de statut.
- `python tests/test_agence.py` : unicité (plaque, permis, matricule), modifications, chevauchements (partiel, borne commune, dates inversées), permis invalide, employé inconnu, facture unique, retour unique, annulation, historique client et statistiques réelles.
- `python tests/test_api.py` : toutes les pages HTML et ressources statiques, `/enums`, `/stats`, CRUD voitures/clients/employés/assurances/options, types JSON invalides sur `POST /locations` (aucun `500`), permis invalide (`400`), scénario de démonstration complet (location → conflit `409` → facture `201`/`409` → retour `201`/`409`).

## 11. Répartition équilibrée entre trois membres

- **Membre 1 — Modèles POO & UML (`models.py`, `tests/test_models.py`)** : `Personne`, `Client`, `Employe`, `Voiture`, `Assurance`, `OptionLocation`, `LigneOption`, `Location`, `Facture`, `Retour`, les 3 `Enum`, diagramme UML, validations et tests unitaires.
- **Membre 2 — Logique métier (`agence.py`, `tests/test_agence.py`)** : les 8 collections en mémoire, unicité, recherche/filtrage, disponibilité et chevauchement, création de location, facturation unique, retour réel, annulation, historique client, statistiques et tests métier.
- **Membre 3 — Web, Flask & Frontend (`app.py`, `templates/`, `static/`, `tests/test_api.py`)** : routes REST `GET`/`POST`/`PUT`, gestion propre des codes `200`/`201`/`400`/`404`/`409`, injection des Enum Python dans Jinja2, dashboard responsive, JS sécurisé (`fetch`, `try/catch`, `response.ok`, `textContent`) et tests d'intégration API/UI.

## 12. 32 questions probables du professeur (avec réponses simples)

1. **Pourquoi utiliser la POO plutôt que des dictionnaires ?**  
   Une classe rassemble données et règles de validation au même endroit, ce qui évite les données incohérentes (`models.py`).
2. **Différence entre classe et objet ?**  
   `Voiture` est le modèle (plan). `Voiture("12345-A-1", "Dacia", ...)` est un objet concret (`models.py`).
3. **À quoi sert `self` ?**  
   Il désigne l'instance précise sur laquelle la méthode s'exécute (`models.py`, `agence.py`).
4. **Pourquoi avez-vous supprimé `Vehicule` ?**  
   Notre agence gère uniquement des voitures ; une classe mère avec une seule fille aurait été artificielle.
5. **Pourquoi avoir gardé `Personne` alors ?**  
   Parce qu'elle factorise réellement les attributs communs de **deux** classes utiles : `Client` et `Employe` (`models.py`).
6. **Que fait `super().__post_init__()` dans `Client` et `Employe` ?**  
   Il exécute d'abord les validations de `Personne` (`id`, `nom`, `prenom`, `telephone`, `email`) avant de valider le permis ou le matricule (`models.py`).
7. **Quelle différence entre `id`, `matricule`, `numero_permis` et `immatriculation` ?**  
   `id` = identifiant entier de `Personne` ; `matricule` = code pro de `Employe` ; `numero_permis` = permis du `Client` ; `immatriculation` = plaque de `Voiture`.
8. **Différence entre `__init__` et `__post_init__` ?**  
   `__init__` est le constructeur (écrit à la main dans `Voiture`/`Location`/`Agence`). `__post_init__` est appelée automatiquement après le `__init__` généré par `@dataclass`.
9. **Pourquoi `@dataclass` sur `Client`, `Assurance`, `Facture`, etc. ?**  
   Python génère automatiquement `__init__`, `__repr__` et `__eq__`, rendant le code plus court et lisible (`models.py`).
10. **Pourquoi `Voiture` n'est-elle pas une `@dataclass` ?**  
    Pour définir directement `@property` / `@setter` sur `immatriculation`, `prix_journalier` et `disponible` et valider chaque modification après création (`models.py`).
11. **À quoi sert `math.isfinite()` ?**  
    À refuser `NaN`, `inf` et `-inf` qui passeraient un test classique `prix <= 0` (`models.py`).
12. **Qu'est-ce que l'encapsulation et que signifie `_prix_journalier` ?**  
    C'est la protection des attributs internes : le `_` signale un attribut protégé à manipuler via `@property` ou méthode métier.
13. **Pourquoi `statut` et `montant_total` n'ont-ils pas de setter public dans `Location` ?**  
    Pour empêcher une modification arbitraire. Le statut ne change que via `annuler_location()` et `terminer_location()`, et le montant est toujours recalculé.
14. **À quoi sert `field(default_factory=list)` dans `Facture` ?**  
    À créer une liste neuve pour chaque facture et éviter qu'elles partagent la même liste en mémoire (`models.py`).
15. **Pourquoi utiliser `@classmethod` pour `Facture.depuis_location()` ?**  
    C'est un constructeur alternatif propre qui calcule et remplit automatiquement la facture depuis une `Location` (`models.py`).
16. **Pourquoi figer `prix_unitaire` dans `LigneOption` et `tarif_assurance_applique` dans `Location` ?**  
    Pour que modifier un prix du catalogue plus tard ne change jamais le montant des anciennes locations ni des factures émises.
17. **Différence entre association, agrégation et composition ?**  
    Association = lien simple (`Location` → `Client`). Agrégation = conteneur d'objets indépendants (`Agence` o-- `Voiture`). Composition = l'enfant dépend du parent (`Location` *-- `LigneOption`).
18. **Pourquoi `LigneOption` est-elle une classe d'association ?**  
    Parce qu'elle porte des attributs propres à la relation entre `Location` et `OptionLocation` (`quantite`, `prix_unitaire`).
19. **Pourquoi utiliser `Enum` plutôt que des chaînes libres ?**  
    Pour limiter les valeurs autorisées (`StatutLocation`, `TypeCarburant`, `CategorieVoiture`) et éviter les fautes de frappe (`models.py`).
20. **Comment le frontend utilise-t-il les Enum sans les recopier en JavaScript ?**  
    Flask les injecte dans les templates Jinja2 (`injecter_enums_dans_templates`) et les expose aussi via `GET /enums` (`app.py`).
21. **Pourquoi avoir supprimé `ConflitError` ?**  
    Pour rester simple avec les exceptions Python standard : `ValueError`/`TypeError` (`400`), `LookupError` (`404`), `RuntimeError` (`409`).
22. **Comment empêchez-vous les chevauchements de dates ?**  
    Dans `Agence.verifier_disponibilite()`, on ignore les locations non actives et les autres voitures, puis on teste `location.date_debut <= date_fin and date_debut <= location.date_fin` (`agence.py`).
23. **Comment est calculée la durée d'une location ?**  
    `(date_fin - date_debut).days + 1` — les deux dates sont incluses (du 10 au 12 = 3 jours).
24. **Pourquoi vérifier `date_obtention_permis > date.today()` dans `verifier_validite_permis()` ?**  
    Un permis ne peut pas avoir été obtenu dans le futur, même si la réservation commence le mois prochain (`models.py`).
25. **Pourquoi la classe `Retour` existe-t-elle au lieu d'un simple booléen ?**  
    Un retour réel contient des données propres (`id_retour`, `date_retour`, `etat_vehicule`, `observations`) à conserver dans l'historique.
26. **Comment empêchez-vous une erreur HTTP `500` sur `POST /locations` ?**  
    On vérifie les types (`int` positif pour `id_client`, `str` non vide pour `immatriculation`/`matricule_employe`) avant tout accès aux dictionnaires, et on renvoie `400` (`app.py`).
27. **Différence entre les codes HTTP `200`, `201`, `400`, `404` et `409` ?**  
    `200` succès, `201` création, `400` donnée invalide, `404` ressource absente, `409` conflit métier (doublon, indisponibilité, double facture/retour).
28. **À quoi servent `request.get_json(silent=True)` et `jsonify()` ?**  
    `request.get_json(silent=True)` lit le JSON reçu sans planter si le texte est invalide ; `jsonify()` convertit un dictionnaire Python en réponse HTTP JSON (`app.py`).
29. **Pourquoi utiliser `textContent` au lieu de `innerHTML` dans `app.js` ?**  
    Pour empêcher les injections HTML/JS (failles XSS) lorsque des textes saisis par l'utilisateur sont affichés (`static/app.js`).
30. **Pourquoi utiliser `try/catch` et `response.ok` avec `fetch()` ?**  
    `fetch()` ne lève pas d'exception sur un `400`/`404`/`409` : il faut vérifier `response.ok`. Et `try/catch` attrape les coupures réseau si Flask est arrêté (`static/app.js`).
31. **Pourquoi conserver le stockage en mémoire ?**  
    Conformément aux consignes du module, cela évite d'ajouter SQL/SQLAlchemy pour rester concentré sur la POO et Flask. En production, on utiliserait une base de données.
32. **Comment garantissez-vous que la voiture `12345-A-1` ne peut pas être facturée ou retournée deux fois ?**  
    `generer_facture()` vérifie `location.facture is not None` et `enregistrer_retour()` vérifie `location.retour is not None` ainsi que `statut == StatutLocation.ACTIVE`, en levant `RuntimeError` (HTTP `409`) (`agence.py`).

---

## 13. Utilisation de NumPy, Pandas et Matplotlib dans RentCar Manager

Dans `analyse.py`, ces trois bibliothèques viennent **compléter** notre modèle POO **en lecture seule** :

```text
Objets métier (Agence)  ──►  NumPy & Pandas (calculs et tableaux)  ──►  Matplotlib (images PNG)  ──►  Flask (/ui/analyse)
```

### NumPy (calcul numérique)
- **Qu'est-ce que NumPy ?** Une bibliothèque Python spécialisée dans les calculs rapides sur des tableaux numériques (`ndarray`).
- **Pourquoi l'utiliser ici ?** Pour calculer proprement les indicateurs numériques de l'agence (total, moyenne, maximum, minimum) sans réécrire des boucles de calcul.
- **Qu'est-ce qu'un tableau NumPy ?** Une structure homogène contenant des nombres (ici des montants ou des prix journaliers).
- **Fonctions utilisées :**
  - `np.array(liste)` : convertit une liste Python en tableau NumPy.
  - `np.sum(tableau)` : calcule la somme.
  - `np.mean(tableau)` : calcule la moyenne.
  - `np.max(tableau)` / `np.min(tableau)` : trouve la valeur maximale / minimale.
- **Exemple réel (`analyse.py`) :** `calculer_statistiques_locations()` convertit les `montant_total` des locations en `tableau_montants = np.array(montants, dtype=float)`, puis calcule le total (`3285.00 DH`), la moyenne (`1642.50 DH`), le max (`2115.00 DH`) et le min (`1170.00 DH`) sur les données de démonstration.

### Pandas (organisation et analyse tabulaire)
- **Qu'est-ce que Pandas ?** Une bibliothèque dédiée à la manipulation et l'analyse de données sous forme de tableaux structurés.
- **Qu'est-ce qu'un DataFrame ?** Un tableau à deux dimensions (lignes et colonnes nommées), proche d'une feuille Excel.
- **Pourquoi l'utiliser ici ?** Pour regrouper et compter facilement nos objets `Location` et `Voiture` selon des critères métier.
- **Fonctions utilisées :**
  - `pd.DataFrame(lignes)` : crée le tableau de données.
  - `df.head(5)` : affiche les 5 premières lignes.
  - `df.shape` : retourne `(nombre_de_lignes, nombre_de_colonnes)`.
  - `df["colonne"].value_counts()` : compte le nombre d'occurrences de chaque valeur (statuts, catégories).
  - `df.groupby("immatriculation")["montant_total"].agg(["count", "sum"])` : regroupe les locations par voiture.
  - `df.to_dict(orient="records")` : convertit le résultat en liste de dictionnaires facile à envoyer à Flask/Jinja2.
- **Exemple réel (`analyse.py`) :** `analyser_locations_par_statut()` compte `ACTIVE: 1`, `TERMINEE: 1`, `ANNULEE: 0`, et `analyser_voitures_par_categorie()` compte `ECONOMIQUE: 2`, `BERLINE: 1`, `SUV: 1`, `LUXE: 0`, `UTILITAIRE: 0`.

### Matplotlib (visualisation graphique)
- **Qu'est-ce que Matplotlib ?** La bibliothèque standard de création de graphiques en Python.
- **Pourquoi l'utiliser ici ?** Pour rendre les statistiques immédiatement lisibles en un coup d'œil dans la page `/ui/analyse`.
- **Fonctions utilisées :**
  - `plt.figure(figsize=(6.5, 4))` : crée une nouvelle zone de dessin.
  - `plt.bar(etiquettes, valeurs)` : trace un graphique en barres (idéal pour comparer des catégories discrètes comme des statuts ou des immatriculations, contrairement à une courbe `plt.plot()` qui sert plutôt à suivre une évolution continue dans le temps).
  - `plt.title()`, `plt.xlabel()`, `plt.ylabel()` : ajoutent le titre et les noms des axes.
  - `plt.savefig(chemin_fichier)` : enregistre le graphique en image PNG dans `static/graphiques/`.
  - `plt.close()` : ferme la figure pour libérer la mémoire du serveur Flask.
- **Affichage dans Flask :** le mode `matplotlib.use("Agg")` génère les 3 PNG sans fenêtre graphique ; `templates/analyse.html` les affiche avec `<img src="{{ url_for('static', filename=...) }}">` et un paramètre `?v={{ horodatage }}` pour éviter que le navigateur garde une ancienne image en cache.

### Différence entre les trois bibliothèques (et pourquoi garder la POO)
- **NumPy** : calcul numérique.
- **Pandas** : organisation et analyse tabulaire des données.
- **Matplotlib** : représentation graphique des résultats.
- **Nos classes POO (`models.py`, `agence.py`)** restent le cœur de l'application : elles protègent les règles métier (permis valide, chevauchement de dates, prix positif, facture unique, retour unique). Les DataFrames Pandas sont créés uniquement pour analyser une photo des données, jamais pour les stocker ou les modifier.

### 18 questions probables (NumPy, Pandas, Matplotlib)

1. **Pourquoi avoir choisi NumPy ?**  
   Pour effectuer des calculs numériques simples et fiables (`sum`, `mean`, `max`, `min`) sur les montants des locations et les tarifs des voitures (`analyse.py`).
2. **Pourquoi avoir choisi Pandas ?**  
   Pour organiser les données en tableaux (`DataFrame`), compter les occurrences par statut/catégorie et regrouper les locations par voiture (`analyse.py`).
3. **Pourquoi avoir choisi Matplotlib ?**  
   Pour transformer les résultats de Pandas en 3 graphiques en barres clairs et intégrables directement dans Flask (`analyse.py`, `templates/analyse.html`).
4. **Quelle est la différence entre NumPy et Pandas ?**  
   NumPy travaille sur des tableaux numériques homogènes (calculs). Pandas travaille sur des tableaux à colonnes nommées (`DataFrame`) contenant différents types de données (organisation et analyse).
5. **Quelle est la différence entre Pandas et Matplotlib ?**  
   Pandas prépare et analyse les données ; Matplotlib dessine les graphiques à partir de ces données.
6. **Qu'est-ce qu'un DataFrame ?**  
   Un tableau à 2 dimensions (lignes et colonnes nommées), comme une feuille Excel en Python.
7. **Qu'est-ce qu'un tableau NumPy ?**  
   Un tableau numérique créé avec `np.array()` permettant des calculs rapides sur un ensemble de nombres.
8. **Pourquoi utiliser `np.mean()` ?**  
   Pour calculer la moyenne arithmétique (ex. montant moyen d'une location, prix journalier moyen des voitures).
9. **Que fait `value_counts()` ?**  
   Il compte combien de fois chaque valeur apparaît dans une colonne (ex. nombre de locations `ACTIVE`, `TERMINEE`, `ANNULEE`).
10. **Que fait `groupby()` ?**  
    Il regroupe les lignes ayant la même valeur dans une colonne (ici `immatriculation`) afin de calculer le nombre de locations et le montant cumulé par voiture.
11. **Pourquoi utiliser un graphique en barres ?**  
    Parce qu'on compare des catégories indépendantes (statuts, catégories de voitures, plaques d'immatriculation), pas une évolution temporelle continue.
12. **Comment Matplotlib génère-t-il une image sur un serveur ?**  
    Avec le backend `matplotlib.use("Agg")` et `plt.savefig("...png")`, qui enregistre l'image sur le disque sans ouvrir de fenêtre.
13. **Comment Flask affiche-t-il le graphique ?**  
    Flask enregistre les PNG dans `static/graphiques/` et `templates/analyse.html` les affiche via une balise `<img>` pointant vers `url_for('static', ...)`.
14. **Est-ce que les graphiques utilisent de fausses données ?**  
    Non. Ils sont générés uniquement à partir des objets réels de `agence`. Si une liste est vide, un message s'affiche à la place du graphique.
15. **Est-ce que l'analyse modifie les données originales ?**  
    Non. `analyse.py` fonctionne en lecture seule et ne modifie jamais les objets `Voiture`, `Location` ou `Agence`.
16. **Pourquoi ne pas stocker directement les locations dans Pandas ?**  
    Pandas ne gère pas naturellement nos règles métier (encapsulation, validation du permis, transitions de statut, composition `Location` → `LigneOption`).
17. **Pourquoi garder notre architecture POO ?**  
    Parce que la POO structure l'application, protège les données et facilite la maintenance ; NumPy/Pandas/Matplotlib sont juste des outils d'analyse complémentaires.
18. **Quel est le rôle de chaque bibliothèque dans le projet ?**  
    NumPy calcule (total, moyenne, min, max), Pandas organise/regroupe (`DataFrame`, `value_counts`, `groupby`), Matplotlib dessine les 3 graphiques PNG affichés en bas du Dashboard (`/`).

---

## 14. Persistance SQLite (`database.py` — `rentcar.db`)

### Pourquoi SQLite ?
- Intégré nativement à Python (`import sqlite3`), aucune installation ni serveur externe requis.
- Les données sont enregistrées sur le disque dans `rentcar.db` et **restent présentes après arrêt et redémarrage** de Flask.
- Le fichier `rentcar.db` (ainsi que `*.db`, `*.sqlite`, `*.sqlite3`) est ignoré par Git (`.gitignore`).

### Fonctionnement de `database.py`
- La classe `BaseDeDonnees` initialise automatiquement les **11 tables relationnelles** au premier lancement (`CREATE TABLE IF NOT EXISTS ...`).
- Chaque connexion exécute `PRAGMA foreign_keys = ON` pour faire respecter les clés étrangères, et ferme proprement la connexion dans un bloc `finally: connexion.close()` (évite les verrous de fichier sous Windows).
- Toutes les requêtes utilisent des paramètres (`?`) afin d'empêcher les **injections SQL**.
- Les erreurs `sqlite3.IntegrityError` et `sqlite3.Error` sont interceptées et transformées en `RuntimeError` propres.
- **Séparation claire :** `Agence` continue de manipuler les vrais objets Python (`Voiture`, `Client`, `Employe`, `Location`, `Facture`, `Retour`, etc.) ; `database.py` assure uniquement la sauvegarde (`sauvegarder_*`, `supprimer_voiture`) et le rechargement (`charger_agence`).

### Les 11 tables et leurs relations
- `agence` (PK : `id_agence`)
- `personnes` (PK : `id`, `type_personne` ∈ `{'CLIENT', 'EMPLOYE'}`)
- `clients` (PK/FK : `id_personne` → `personnes.id`, `numero_permis` UNIQUE)
- `employes` (PK/FK : `id_personne` → `personnes.id`, `matricule` UNIQUE)
- `voitures` (PK : `immatriculation`, FK : `id_agence` → `agence.id_agence`)
- `assurances` (PK : `id_assurance`, FK : `id_agence` → `agence.id_agence`)
- `options_location` (PK : `id_option`, FK : `id_agence` → `agence.id_agence`)
- `locations` (PK : `reference`, FK vers `agence`, `clients`, `voitures`, `employes`, `assurances`)
- `lignes_options` (PK : `id_ligne` AUTOINCREMENT, FK vers `locations` et `options_location`)
- `factures` (PK : `numero`, FK UNIQUE : `reference_location` → `locations.reference`)
- `retours` (PK : `id_retour`, FK UNIQUE : `reference_location` → `locations.reference`)

### Intégration dans le Dashboard
- L'onglet indépendant « Analyse & Graphiques » a été retiré du menu latéral.
- Les statistiques générales, les indicateurs NumPy et les 3 graphiques Matplotlib sont désormais affichés dans la section **Statistiques et visualisation** tout en bas du Dashboard (`/`).
- Les informations techniques (EST Tétouan, RentCar Manager, technologies et liens API JSON `/enums`, `/stats`, `/voitures`, `/locations`) sont regroupées uniquement dans le footer commun (`templates/base.html`).
