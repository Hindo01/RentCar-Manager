# RentCar Manager

Application web de gestion d'une agence de location de voitures réalisée en **Python 3**, **POO**, **UML** et **Flask 3** dans le cadre du projet final du module **Python avancé** (IA S3 — EST Tétouan).

Principe architectural : **les classes métier décident, Flask transmet.**

## Contexte, problématique et acteurs

- **Contexte :** une agence de location de voitures souhaite centraliser la gestion de son parc, de ses clients, de ses employés, de ses contrats de location, de ses assurances, de ses options, de ses factures et de ses retours.
- **Problématique :** éviter les erreurs manuelles (double location d'une même voiture sur des dates qui se chevauchent, permis expiré ou invalide, erreurs de calcul tarifaire, perte de l'historique après un retour, modification rétroactive des tarifs).
- **Acteurs :**
  - **Employé (agent / responsable d'agence)** : enregistre les voitures, clients, employés, assurances et options ; crée/annule des locations ; génère les factures ; enregistre les retours.
  - **Client** : personne titulaire d'un permis valide qui loue une ou plusieurs voitures.

## Fonctionnalités principales

1. **Dashboard** : dernières locations, état de la flotte et section **Statistiques et visualisation** en bas de page (statistiques générales, indicateurs NumPy et 3 graphiques Matplotlib).
2. **Voitures** : ajout, modification, suppression (si non présente dans l'historique des locations), recherche, filtrage (catégorie, carburant, disponibilité), plaque unique normalisée, prix protégé (`@property` / `@setter`, `math.isfinite()`).
3. **Clients** : ajout, modification, recherche, unicité de l'identifiant et du numéro de permis, vérification de validité du permis (≤ 10 ans, date non future), historique individuel.
4. **Employés** : ajout, modification, recherche, unicité de l'identifiant et du matricule, affectation obligatoire à chaque location.
5. **Assurances & Options** : ajout et modification des formules d'assurance (tarif journalier) et des options (`journalier` ou `forfait`), tarifs figés au moment de la réservation.
6. **Locations** : création (1 client + 1 voiture + 1 employé + 0..1 assurance + 0..* options), vérification stricte des permis/dates/chevauchements, durée inclusive `(date_fin - date_debut).days + 1`, calcul automatique, annulation et conservation de l'historique.
7. **Factures** : génération unique par location via `Facture.depuis_location(location)` (récapitulatif financier, aucun paiement bancaire simulé).
8. **Retours** : enregistrement réel du retour (date, état du véhicule, observations), passage automatique de la location à `TERMINEE` et actualisation de la disponibilité de la voiture.

## Architecture : 11 classes métier et 3 Enum

| Catégorie | Éléments | Fichier |
| --- | --- | --- |
| **3 Énumérations** | `StatutLocation`, `TypeCarburant`, `CategorieVoiture` | `models.py` |
| **10 Classes métier** | `Personne`, `Client`, `Employe`, `Voiture`, `Assurance`, `OptionLocation`, `LigneOption`, `Location`, `Facture`, `Retour` | `models.py` |
| **11e Classe métier** | `Agence` | `agence.py` |

- **Pas de `Vehicule`** : l'agence gère exclusivement des voitures (`Voiture` est autonome).
- **Pas de `ConflitError`** : utilisation des exceptions Python standard (`ValueError`/`TypeError` → `400`, `LookupError` → `404`, `RuntimeError` → `409`).
- **Héritage métier réel** : `Client(Personne)` et `Employe(Personne)`.

## Structure du projet

```text
RentCar-Manager/
├── models.py                      # 10 classes métier, 3 Enum et validations
├── agence.py                      # 11e classe : Agence (règles métier + synchro SQLite)
├── database.py                    # Persistance relationnelle SQLite (`rentcar.db`)
├── app.py                         # API REST Flask + routes HTML + injection Enum
├── analyse.py                     # Analyse en lecture seule (NumPy, Pandas, Matplotlib)
├── requirements.txt               # Flask, numpy, pandas, matplotlib
├── .gitignore                     # Ignore .venv, __pycache__, *.db, rentcar.db
├── README.md                      # Présentation, installation, lancement et API
├── GUIDE_COMPREHENSION_PROJET.md  # Guide de soutenance, UML exact et Q&A oral
├── rentcar.db                     # Base SQLite créée automatiquement au 1er lancement (ignorée par Git)
├── templates/
│   ├── base.html                  # Squelette commun (sidebar, topbar, modale, footer)
│   ├── dashboard.html             # Tableau de bord + section Statistiques et visualisation
│   ├── voitures.html              # Gestion des voitures
│   ├── clients.html               # Gestion des clients
│   ├── employes.html              # Gestion des employés
│   ├── locations.html             # Création et suivi des locations
│   ├── assurances_options.html    # Catalogue assurances & options
│   ├── retours.html               # Enregistrement et historique des retours
│   ├── factures.html              # Récapitulatifs de factures
│   └── historique.html            # Archives des locations terminées/annulées
├── static/
│   ├── style.css                  # Design responsive moderne (sans CDN externe)
│   ├── app.js                     # JS natif (fetch, try/catch, response.ok, textContent)
│   └── graphiques/                # Images PNG générées par Matplotlib
└── tests/
    ├── test_models.py             # Tests unitaires des modèles et Enum
    ├── test_agence.py             # Tests métier d'Agence
    ├── test_database.py           # Tests SQLite, clés étrangères et persistance
    ├── test_api.py                # Tests API REST, pages HTML et scénario démo
    └── test_analyse.py            # Tests NumPy, Pandas, Matplotlib et routes d'analyse
```

## Installation

Dans un terminal ouvert dans le dossier `RentCar-Manager` :

```powershell
# Windows (PowerShell ou CMD)
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Lancement

```bash
python app.py
```

Ouvrez ensuite **`http://127.0.0.1:5000`** dans votre navigateur.

### Persistance SQLite (`rentcar.db`)

Au premier lancement, `database.py` crée automatiquement `rentcar.db` et ses **11 tables relationnelles** (`agence`, `personnes`, `clients`, `employes`, `voitures`, `assurances`, `options_location`, `locations`, `lignes_options`, `factures`, `retours`) avec contraintes de clés étrangères (`PRAGMA foreign_keys = ON`) et y insère les données de démonstration :
- **4 voitures** : `12345-A-1` (Dacia Sandero), `67890-B-1` (Renault Clio 5), `11223-C-1` (Peugeot 208), `44556-D-1` (Hyundai Tucson).
- **2 clients** : Sara El Amrani (`id=1`), Youssef Bennani (`id=2`).
- **2 employés** : Omar Tazi (`EMP-001`), Nadia Chraibi (`EMP-002`).
- **2 assurances** : Standard (40 DH/j), Tous risques (80 DH/j).
- **3 options** : GPS intégré (30 DH/j), Siège bébé (25 DH/j), Conducteur supplémentaire (150 DH forfait).
- **2 locations** (dates dynamiques relatives au 1er lancement) : `LOC-001` (terminée, avec facture et retour) et `LOC-002` (active, avec facture).

Toutes les modifications suivantes sont **conservées après redémarrage**. Le fichier `rentcar.db` est exclu de Git via `.gitignore`.

## Tests automatiques

Sans avoir besoin de démarrer le serveur :

```bash
python tests/test_models.py
python tests/test_agence.py
python tests/test_database.py
python tests/test_api.py
python tests/test_analyse.py
```

## Routes web (UI)

| URL | Page |
| --- | --- |
| `/` | Dashboard (avec section **Statistiques et visualisation** et graphiques en bas de page) |
| `/ui/voitures` | Gestion des voitures |
| `/ui/clients` | Gestion des clients |
| `/ui/employes` | Gestion des employés |
| `/ui/locations` | Création et suivi des locations |
| `/ui/assurances-options` | Assurances & Options |
| `/ui/retours` | Retours de véhicules |
| `/ui/factures` | Factures récapitulatives |
| `/ui/historique` | Historique des locations |

*(L'onglet Analyse a été retiré du menu latéral : les statistiques et graphiques sont intégrés directement en bas du Dashboard. Les routes `/ui/analyse` et `/analyse` restent accessibles techniquement.)*

## Routes de l'API REST (JSON)

| Méthode | Route | Rôle | Codes HTTP |
| --- | --- | --- | --- |
| `GET` | `/enums` | Valeurs officielles des 3 Enum Python | `200` |
| `GET` | `/stats` | Statistiques réelles de l'agence | `200` |
| `GET` | `/voitures` | Lister/filtrer (`?q=`, `?categorie=`, `?carburant=`, `?disponible=`) | `200`, `400` |
| `GET` | `/voitures/<immat>` | Consulter une voiture | `200`, `400`, `404` |
| `POST` | `/voitures` | Ajouter une voiture | `201`, `400`, `409` |
| `PUT` | `/voitures/<immat>` | Modifier une voiture | `200`, `400`, `404` |
| `DELETE` | `/voitures/<immat>` | Supprimer une voiture non liée à une location | `200`, `400`, `404`, `409` |
| `GET` | `/clients` | Lister/rechercher (`?q=`) | `200` |
| `GET` | `/clients/<id>` | Consulter un client et son historique | `200`, `400`, `404` |
| `POST` | `/clients` | Ajouter un client | `201`, `400`, `409` |
| `PUT` | `/clients/<id>` | Modifier un client | `200`, `400`, `404`, `409` |
| `GET` | `/employes` | Lister/rechercher (`?q=`) | `200` |
| `GET` | `/employes/<matricule>` | Consulter un employé | `200`, `400`, `404` |
| `POST` | `/employes` | Ajouter un employé | `201`, `400`, `409` |
| `PUT` | `/employes/<matricule>` | Modifier un employé | `200`, `400`, `404` |
| `GET` / `POST` / `PUT` | `/assurances`, `/assurances/<id>` | Gérer les assurances | `200`, `201`, `400`, `404`, `409` |
| `GET` / `POST` / `PUT` | `/options`, `/options/<id>` | Gérer les options | `200`, `201`, `400`, `404`, `409` |
| `GET` | `/locations` | Lister/filtrer (`?statut=`) | `200`, `400` |
| `GET` | `/locations/<ref>` | Consulter une location | `200`, `400`, `404` |
| `POST` | `/locations` | Créer une location | `201`, `400`, `404`, `409` |
| `POST` | `/locations/<ref>/annuler` | Annuler une location active | `200`, `400`, `404`, `409` |
| `POST` | `/locations/<ref>/facture` | Générer la facture unique | `201`, `400`, `404`, `409` |
| `GET` | `/factures`, `/factures/<ref>` | Consulter les factures | `200`, `400`, `404` |
| `POST` | `/locations/<ref>/retour` | Enregistrer le retour réel | `201`, `400`, `404`, `409` |
| `GET` | `/retours`, `/retours/<ref>` | Consulter les retours | `200`, `400`, `404` |
| `GET` | `/analyse` | Résultats NumPy/Pandas et chemins des graphiques PNG | `200` |

## Utilisation de NumPy, Pandas et Matplotlib dans RentCar Manager

Le module `analyse.py` complète la couche POO **en lecture seule** (il ne modifie jamais les objets de `Agence`).

- **NumPy** (`np.array`, `np.sum`, `np.mean`, `np.max`, `np.min`) : calcul du montant total, moyen, maximal et minimal des locations, ainsi que du prix journalier moyen/min/max des voitures.
- **Pandas** (`pd.DataFrame`, `head`, `shape`, `value_counts`, `groupby`, `to_dict`) : répartition des locations par statut, répartition des voitures par catégorie, regroupement des locations par immatriculation et aperçu tabulaire des locations.
- **Matplotlib** (`plt.figure`, `plt.bar`, `plt.title`, `plt.xlabel`, `plt.ylabel`, `plt.savefig`, `plt.close`) : génération de 3 graphiques en barres PNG dans `static/graphiques/` (`locations_par_statut.png`, `voitures_par_categorie.png`, `locations_par_voiture.png`), affichés directement en bas du Dashboard (`/`).

## Limites connues

- **Base SQLite locale mono-fichier** : adaptée à un projet universitaire ou une petite agence (aucun serveur externe requis).
- **Aucun paiement bancaire ni authentification** : `mode_paiement` est purement informatif et `Facture` est un récapitulatif financier.

## Guide de soutenance

Consultez [GUIDE_COMPREHENSION_PROJET.md](GUIDE_COMPREHENSION_PROJET.md) pour le diagramme UML exact, l'explication des 11 classes et 3 Enum, 32 questions probables de soutenance avec leurs réponses, et la répartition du travail entre les 3 membres.
