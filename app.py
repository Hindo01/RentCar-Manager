"""API REST Flask et interface web de RentCar Manager.

Lancement : python app.py
Principe : les classes métier décident (`models.py` / `agence.py`),
Flask transmet entre HTTP/JSON et Python.

Codes HTTP utilisés :
- 200 : consultation ou modification réussie
- 201 : ressource créée
- 400 : données invalides (`ValueError` / `TypeError`)
- 404 : ressource introuvable (`LookupError`)
- 409 : conflit métier (`RuntimeError`)
"""

from datetime import date, timedelta
import time

from flask import Flask, jsonify, render_template, request

from agence import Agence
from analyse import executer_analyse_complete
from database import BaseDeDonnees, CHEMIN_DB_DEFAUT
from models import (
    Assurance,
    CategorieVoiture,
    Client,
    Employe,
    ETATS_VEHICULE_SUGGERES,
    MODES_PAIEMENT_AUTORISES,
    MODES_TARIFICATION_OPTION,
    OptionLocation,
    StatutLocation,
    TypeCarburant,
    Voiture,
    est_entier,
    normaliser_code,
    serialiser_enum,
)

app = Flask(__name__)
app.json.ensure_ascii = False
app.json.sort_keys = False


# =====================================================================
# INITIALISATION DE L'AGENCE AVEC PERSISTANCE SQLITE (`rentcar.db`)
# =====================================================================

def initialiser_agence(chemin_db=CHEMIN_DB_DEFAUT, utiliser_db=True):
    """Charge l'agence depuis SQLite, ou crée les données de démo au 1er lancement."""
    db = BaseDeDonnees(chemin_db) if utiliser_db else None
    ag = Agence(
        id_agence=1,
        nom="RentCar Manager",
        adresse="Avenue Mohammed VI, Tétouan",
        telephone="0539123456",
        db=db,
    )

    if db is not None and not db.est_vide():
        db.charger_agence(ag)
        return ag

    # Voitures
    v1 = Voiture("12345-A-1", "Dacia", "Sandero", 2023, 250.0, 5, TypeCarburant.ESSENCE, CategorieVoiture.ECONOMIQUE)
    v2 = Voiture("67890-B-1", "Renault", "Clio 5", 2024, 300.0, 5, TypeCarburant.DIESEL, CategorieVoiture.BERLINE)
    v3 = Voiture("11223-C-1", "Peugeot", "208", 2024, 320.0, 5, TypeCarburant.HYBRIDE, CategorieVoiture.ECONOMIQUE)
    v4 = Voiture("44556-D-1", "Hyundai", "Tucson", 2025, 550.0, 5, TypeCarburant.DIESEL, CategorieVoiture.SUV)
    for v in (v1, v2, v3, v4):
        ag.ajouter_voiture(v)

    # Clients (héritent de Personne)
    aujourdhui = date.today()
    c1 = Client(
        ag.prochain_id_personne(), "El Amrani", "Sara", "0612345678", "sara@example.com",
        "MA-2021-4589", aujourdhui - timedelta(days=1200),
    )
    c2 = Client(
        ag.prochain_id_personne(), "Bennani", "Youssef", "0698765432", "youssef@example.com",
        "MA-2022-7741", aujourdhui - timedelta(days=900),
    )
    ag.ajouter_client(c1)
    ag.ajouter_client(c2)

    # Employés (héritent de Personne)
    e1 = Employe(
        ag.prochain_id_personne(), "Tazi", "Omar", "0600112233", "omar@rentcar.ma",
        "EMP-001", "Agent de location",
    )
    e2 = Employe(
        ag.prochain_id_personne(), "Chraibi", "Nadia", "0600445566", "nadia@rentcar.ma",
        "EMP-002", "Responsable d'agence",
    )
    ag.ajouter_employe(e1)
    ag.ajouter_employe(e2)

    # Assurances
    ass_std = Assurance(ag.prochain_id_assurance(), "Standard", 40.0)
    ass_tot = Assurance(ag.prochain_id_assurance(), "Tous risques", 80.0)
    ag.ajouter_assurance(ass_std)
    ag.ajouter_assurance(ass_tot)

    # Options
    opt_gps = OptionLocation(ag.prochain_id_option(), "GPS intégré", "journalier", 30.0)
    opt_siege = OptionLocation(ag.prochain_id_option(), "Siège bébé", "journalier", 25.0)
    opt_cond = OptionLocation(ag.prochain_id_option(), "Conducteur supplémentaire", "forfait", 150.0)
    for opt in (opt_gps, opt_siege, opt_cond):
        ag.ajouter_option(opt)

    # LOC-001 : terminée avec facture et retour (alimente immédiatement historique/factures/retours)
    loc1 = ag.creer_location(
        client=c1, voiture=v3, employe=e1,
        date_debut=aujourdhui - timedelta(days=6),
        date_fin=aujourdhui - timedelta(days=4),
        mode_paiement="Carte",
        assurance=ass_std,
        options=[(opt_gps, 1)],
    )
    ag.generer_facture(loc1.reference)
    ag.enregistrer_retour(
        loc1.reference,
        date_retour=aujourdhui - timedelta(days=4),
        observations="Véhicule rendu propre avec plein effectué.",
        etat_vehicule="Excellent",
    )

    # LOC-002 : active aujourd'hui avec facture (v4 est louée aujourd'hui)
    loc2 = ag.creer_location(
        client=c2, voiture=v4, employe=e2,
        date_debut=aujourdhui,
        date_fin=aujourdhui + timedelta(days=2),
        mode_paiement="Espèces",
        assurance=ass_tot,
        options=[(opt_siege, 1), (opt_cond, 1)],
    )
    ag.generer_facture(loc2.reference)

    return ag


agence = initialiser_agence()


# =====================================================================
# INJECTION DES ENUM PYTHON DANS TOUS LES TEMPLATES JINJA2
# =====================================================================

@app.context_processor
def injecter_enums_dans_templates():
    """Rend les 3 Enum Python disponibles dans tous les fichiers HTML.

    Ainsi, le frontend n'a jamais besoin de redéfinir les Enum en JavaScript.
    """
    return {
        "statuts_location": serialiser_enum(StatutLocation),
        "types_carburant": serialiser_enum(TypeCarburant),
        "categories_voiture": serialiser_enum(CategorieVoiture),
        "modes_tarification": list(MODES_TARIFICATION_OPTION),
        "modes_paiement": list(MODES_PAIEMENT_AUTORISES),
        "etats_vehicule": list(ETATS_VEHICULE_SUGGERES),
        "annee_max": date.today().year + 1,
    }


# =====================================================================
# CONVERSION DES OBJETS PYTHON VERS JSON
# =====================================================================

def voiture_en_dict(v):
    return {
        "immatriculation": v.immatriculation,
        "marque": v.marque,
        "modele": v.modele,
        "annee": v.annee,
        "prix_journalier": v.prix_journalier,
        "disponible": v.disponible,
        "statut": agence.statut_voiture(v),
        "nombre_places": v.nombre_places,
        "type_carburant": v.type_carburant.value,
        "categorie": v.categorie.value,
    }


def client_en_dict(c):
    return {
        "id": c.id,
        "nom": c.nom,
        "prenom": c.prenom,
        "nom_complet": c.nom_complet(),
        "telephone": c.telephone,
        "email": c.email,
        "numero_permis": c.numero_permis,
        "date_obtention_permis": c.date_obtention_permis.isoformat(),
        "permis_valide": c.verifier_validite_permis(),
        "role": c.afficher_role(),
    }


def employe_en_dict(e):
    return {
        "id": e.id,
        "nom": e.nom,
        "prenom": e.prenom,
        "nom_complet": e.nom_complet(),
        "telephone": e.telephone,
        "email": e.email,
        "matricule": e.matricule,
        "poste": e.poste,
        "role": e.afficher_role(),
    }


def assurance_en_dict(a):
    return {
        "id_assurance": a.id_assurance,
        "nom": a.nom,
        "prix_journalier": a.prix_journalier,
    }


def option_en_dict(o):
    return {
        "id_option": o.id_option,
        "nom": o.nom,
        "mode_tarification": o.mode_tarification,
        "prix": o.prix,
    }


def facture_en_dict(f):
    donnees = {
        "numero": f.numero,
        "reference_location": f.reference_location,
        "date_emission": f.date_emission.isoformat(),
        "montant_location": f.montant_location,
        "montant_assurance": f.montant_assurance,
        "montant_options": f.montant_options,
        "montant_total": f.montant_total,
        "details_options": f.details_options,
        "agence": {
            "nom": agence.nom,
            "adresse": agence.adresse,
            "telephone": agence.telephone,
        },
    }
    loc = agence.chercher_location(f.reference_location)
    if loc is not None:
        donnees["client"] = {
            "id": loc.client.id,
            "nom_complet": loc.client.nom_complet(),
            "telephone": loc.client.telephone,
            "email": loc.client.email,
            "numero_permis": loc.client.numero_permis,
        }
        donnees["location"] = {
            "reference": loc.reference,
            "date_debut": loc.date_debut.isoformat(),
            "date_fin": loc.date_fin.isoformat(),
            "duree": loc.calculer_duree(),
            "mode_paiement": loc.mode_paiement,
            "voiture_libelle": f"{loc.voiture.marque} {loc.voiture.modele}",
            "immatriculation": loc.voiture.immatriculation,
            "categorie": loc.voiture.categorie.value,
            "tarif_voiture_applique": loc.tarif_voiture_applique,
            "nom_assurance": loc.assurance.nom if loc.assurance else None,
            "tarif_assurance_applique": loc.tarif_assurance_applique,
            "employe_matricule": loc.employe.matricule,
            "employe_nom": loc.employe.nom_complet(),
        }
    return donnees


def retour_en_dict(r):
    return {
        "id_retour": r.id_retour,
        "reference_location": r.reference_location,
        "date_retour": r.date_retour.isoformat(),
        "observations": r.observations,
        "etat_vehicule": r.etat_vehicule,
    }


def location_en_dict(loc):
    return {
        "reference": loc.reference,
        "client": client_en_dict(loc.client),
        "voiture": voiture_en_dict(loc.voiture),
        "employe": employe_en_dict(loc.employe),
        "date_debut": loc.date_debut.isoformat(),
        "date_fin": loc.date_fin.isoformat(),
        "duree": loc.calculer_duree(),
        "mode_paiement": loc.mode_paiement,
        "assurance": (
            {
                "id_assurance": loc.assurance.id_assurance,
                "nom": loc.assurance.nom,
                "prix_journalier_applique": loc.tarif_assurance_applique,
            }
            if loc.assurance else None
        ),
        "lignes_options": [
            {
                "id_option": l.option.id_option,
                "nom": l.option.nom,
                "mode_tarification": l.option.mode_tarification,
                "quantite": l.quantite,
                "prix_unitaire": l.prix_unitaire,
                "sous_total": l.calculer_sous_total(),
            }
            for l in loc.lignes_options
        ],
        "montant_location": loc.calculer_montant_location(),
        "montant_assurance": loc.calculer_montant_assurance(),
        "montant_options": loc.calculer_montant_options(),
        "montant_total": loc.montant_total,
        "statut": loc.statut.value,
        "facture": facture_en_dict(loc.facture) if loc.facture else None,
        "retour": retour_en_dict(loc.retour) if loc.retour else None,
    }


# =====================================================================
# OUTILS DE LECTURE HTTP / JSON
# =====================================================================

def lire_corps_json(champs_requis=()):
    corps = request.get_json(silent=True)
    if not isinstance(corps, dict):
        return None, "Corps JSON invalide : un objet JSON est attendu."
    manquants = [c for c in champs_requis if c not in corps]
    if manquants:
        return None, f"Champs obligatoires manquants : {', '.join(manquants)}."
    return corps, None


def lire_date(valeur, nom_champ):
    if not isinstance(valeur, str):
        raise ValueError(
            f"Le champ '{nom_champ}' doit être une chaîne au format AAAA-MM-JJ."
        )
    try:
        return date.fromisoformat(valeur)
    except ValueError:
        raise ValueError(
            f"Date invalide pour '{nom_champ}' : '{valeur}' (format AAAA-MM-JJ attendu)."
        )


def lire_entier_url(valeur, nom_champ):
    if not isinstance(valeur, str) or not valeur.isdigit() or int(valeur) <= 0:
        raise ValueError(f"Identifiant '{nom_champ}' invalide : {valeur!r} (entier > 0 attendu).")
    return int(valeur)


def lire_entier_json(valeur, nom_champ):
    if not est_entier(valeur) or valeur <= 0:
        raise ValueError(
            f"Le champ '{nom_champ}' doit être un entier positif (reçu : {valeur!r})."
        )
    return valeur


def extraire_couples_options(valeur):
    if valeur is None:
        return []
    if not isinstance(valeur, list):
        raise ValueError("Le champ 'options' doit être une liste JSON.")
    couples = []
    for elem in valeur:
        if not isinstance(elem, dict) or "id_option" not in elem:
            raise ValueError("Chaque option doit être un objet contenant 'id_option'.")
        id_opt = lire_entier_json(elem["id_option"], "options[].id_option")
        quantite = elem.get("quantite", 1)
        if not est_entier(quantite) or quantite <= 0:
            raise ValueError("La quantité d'une option doit être un entier positif.")
        option = agence.chercher_option(id_opt)
        if option is None:
            raise LookupError(f"Option introuvable : {id_opt}")
        couples.append((option, quantite))
    return couples


def reponse_erreur(erreur):
    """Traduit une exception Python standard en réponse JSON avec le bon code HTTP."""
    if isinstance(erreur, LookupError):
        return jsonify({"erreur": str(erreur)}), 404
    if isinstance(erreur, RuntimeError):
        return jsonify({"erreur": str(erreur)}), 409
    return jsonify({"erreur": str(erreur)}), 400


# =====================================================================
# ROUTES DES PAGES WEB (DASHBOARD MULTI-PAGES)
# =====================================================================

def actualiser_graphiques():
    """Recalcule les statistiques depuis SQLite et régénère les graphiques PNG."""
    return executer_analyse_complete(agence)


@app.after_request
def desactiver_cache_graphiques(reponse):
    """Empêche le navigateur de réutiliser une ancienne image de graphique."""
    chemin = request.path
    if (
        chemin in ("/", "/ui/analyse", "/analyse", "/stats")
        or chemin.startswith("/static/graphiques/")
    ):
        reponse.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        reponse.headers["Pragma"] = "no-cache"
        reponse.headers["Expires"] = "0"
    return reponse


@app.route("/", methods=["GET"])
def page_dashboard():
    resultat = actualiser_graphiques()
    return render_template(
        "dashboard.html",
        page_active="dashboard",
        analyse=resultat,
        horodatage=time.time_ns(),
    )


@app.route("/ui/voitures", methods=["GET"])
def page_voitures():
    return render_template("voitures.html", page_active="voitures")


@app.route("/ui/clients", methods=["GET"])
def page_clients():
    return render_template("clients.html", page_active="clients")


@app.route("/ui/employes", methods=["GET"])
def page_employes():
    return render_template("employes.html", page_active="employes")


@app.route("/ui/locations", methods=["GET"])
def page_locations():
    return render_template("locations.html", page_active="locations")


@app.route("/ui/assurances-options", methods=["GET"])
def page_assurances_options():
    return render_template("assurances_options.html", page_active="assurances_options")


@app.route("/ui/retours", methods=["GET"])
def page_retours():
    return render_template("retours.html", page_active="retours")


@app.route("/ui/factures", methods=["GET"])
def page_factures():
    return render_template("factures.html", page_active="factures")


@app.route("/ui/factures/<reference_location>", methods=["GET"])
def page_facture_imprimable(reference_location):
    """Affiche une facture complète au format A4 imprimable / exportable en PDF."""
    try:
        facture = agence.chercher_facture(reference_location)
        if facture is None:
            raise LookupError(f"Facture introuvable pour la location : {reference_location}")
        location = agence.chercher_location(facture.reference_location)
    except (LookupError, ValueError) as erreur:
        return jsonify({"erreur": str(erreur)}), 404

    return render_template(
        "facture_print.html",
        facture=facture,
        location=location,
        agence=agence,
    )


@app.route("/ui/historique", methods=["GET"])
def page_historique():
    return render_template("historique.html", page_active="historique")


# =====================================================================
# API REST — MÉTADONNÉES (ENUMS) & STATISTIQUES
# =====================================================================

@app.route("/enums", methods=["GET"])
def obtenir_enums():
    """GET /enums : expose les valeurs officielles des 3 Enum Python."""
    return jsonify({
        "StatutLocation": serialiser_enum(StatutLocation),
        "TypeCarburant": serialiser_enum(TypeCarburant),
        "CategorieVoiture": serialiser_enum(CategorieVoiture),
        "modes_tarification": list(MODES_TARIFICATION_OPTION),
        "modes_paiement": list(MODES_PAIEMENT_AUTORISES),
        "etats_vehicule": list(ETATS_VEHICULE_SUGGERES),
    }), 200


@app.route("/stats", methods=["GET"])
def obtenir_statistiques():
    return jsonify(agence.statistiques()), 200


# =====================================================================
# API REST — VOITURES
# =====================================================================

@app.route("/voitures", methods=["GET"])
def lister_voitures():
    categorie = request.args.get("categorie")
    carburant = request.args.get("carburant")
    recherche = request.args.get("q")
    statut_param = request.args.get("statut")
    dispo_param = request.args.get("disponible")
    disponible = None

    if dispo_param is not None and dispo_param.strip() != "":
        val = dispo_param.strip().lower()
        if val in ("true", "1", "oui"):
            disponible = True
        elif val in ("false", "0", "non"):
            disponible = False
        else:
            return jsonify({"erreur": "Paramètre 'disponible' invalide (true/false)."}), 400

    try:
        voitures = agence.lister_voitures(
            categorie=categorie,
            carburant=carburant,
            disponible=disponible,
            recherche=recherche,
            statut=statut_param,
        )
    except (ValueError, TypeError) as erreur:
        return reponse_erreur(erreur)

    return jsonify([voiture_en_dict(v) for v in voitures]), 200


@app.route("/voitures/<immatriculation>", methods=["GET"])
def consulter_voiture(immatriculation):
    try:
        voiture = agence.chercher_voiture(immatriculation)
    except ValueError as erreur:
        return reponse_erreur(erreur)
    if voiture is None:
        return jsonify({"erreur": f"Voiture introuvable : {immatriculation}"}), 404
    return jsonify(voiture_en_dict(voiture)), 200


@app.route("/voitures", methods=["POST"])
def ajouter_voiture():
    champs = (
        "immatriculation", "marque", "modele", "annee",
        "prix_journalier", "nombre_places", "type_carburant", "categorie",
    )
    corps, err = lire_corps_json(champs)
    if err:
        return jsonify({"erreur": err}), 400

    try:
        voiture = Voiture(
            immatriculation=corps["immatriculation"],
            marque=corps["marque"],
            modele=corps["modele"],
            annee=corps["annee"],
            prix_journalier=corps["prix_journalier"],
            nombre_places=corps["nombre_places"],
            type_carburant=corps["type_carburant"],
            categorie=corps["categorie"],
        )
        agence.ajouter_voiture(voiture)
        actualiser_graphiques()
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(voiture_en_dict(voiture)), 201


@app.route("/voitures/<immatriculation>", methods=["PUT"])
def modifier_voiture(immatriculation):
    corps, err = lire_corps_json()
    if err:
        return jsonify({"erreur": err}), 400
    try:
        voiture = agence.modifier_voiture(immatriculation, **corps)
        actualiser_graphiques()
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(voiture_en_dict(voiture)), 200


@app.route("/voitures/<immatriculation>", methods=["DELETE"])
def supprimer_voiture(immatriculation):
    try:
        agence.supprimer_voiture(immatriculation)
        actualiser_graphiques()
    except (RuntimeError, LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify({"message": f"Voiture {normaliser_code(immatriculation)} supprimée."}), 200


# =====================================================================
# API REST — CLIENTS
# =====================================================================

@app.route("/clients", methods=["GET"])
def lister_clients():
    clients = agence.lister_clients(recherche=request.args.get("q"))
    return jsonify([client_en_dict(c) for c in clients]), 200


@app.route("/clients/<raw_id>", methods=["GET"])
def consulter_client(raw_id):
    try:
        id_client = lire_entier_url(raw_id, "id_client")
        client = agence.chercher_client(id_client)
        if client is None:
            raise LookupError(f"Client introuvable : {id_client}")
        historique = agence.historique_client(id_client)
    except (LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)

    donnees = client_en_dict(client)
    donnees["locations"] = [location_en_dict(loc) for loc in historique]
    return jsonify(donnees), 200


@app.route("/clients", methods=["POST"])
def ajouter_client():
    champs = ("nom", "prenom", "telephone", "email", "numero_permis", "date_obtention_permis")
    corps, err = lire_corps_json(champs)
    if err:
        return jsonify({"erreur": err}), 400

    try:
        id_client = corps.get("id") if "id" in corps else agence.prochain_id_personne()
        dt_permis = lire_date(corps["date_obtention_permis"], "date_obtention_permis")
        client = Client(
            id=id_client,
            nom=corps["nom"],
            prenom=corps["prenom"],
            telephone=corps["telephone"],
            email=corps["email"],
            numero_permis=corps["numero_permis"],
            date_obtention_permis=dt_permis,
        )
        agence.ajouter_client(client)
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(client_en_dict(client)), 201


@app.route("/clients/<raw_id>", methods=["PUT"])
def modifier_client(raw_id):
    corps, err = lire_corps_json()
    if err:
        return jsonify({"erreur": err}), 400
    try:
        id_client = lire_entier_url(raw_id, "id_client")
        if "date_obtention_permis" in corps:
            corps["date_obtention_permis"] = lire_date(
                corps["date_obtention_permis"], "date_obtention_permis"
            )
        client = agence.modifier_client(id_client, **corps)
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(client_en_dict(client)), 200


@app.route("/clients/<raw_id>", methods=["DELETE"])
def supprimer_client(raw_id):
    try:
        id_client = lire_entier_url(raw_id, "id_client")
        agence.supprimer_client(id_client)
    except (RuntimeError, LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify({"message": f"Client #{id_client} supprimé."}), 200


# =====================================================================
# API REST — EMPLOYÉS
# =====================================================================

@app.route("/employes", methods=["GET"])
def lister_employes():
    employes = agence.lister_employes(recherche=request.args.get("q"))
    return jsonify([employe_en_dict(e) for e in employes]), 200


@app.route("/employes/<matricule>", methods=["GET"])
def consulter_employe(matricule):
    try:
        employe = agence.chercher_employe(matricule)
    except ValueError as erreur:
        return reponse_erreur(erreur)
    if employe is None:
        return jsonify({"erreur": f"Employé introuvable : {matricule}"}), 404
    return jsonify(employe_en_dict(employe)), 200


@app.route("/employes", methods=["POST"])
def ajouter_employe():
    champs = ("nom", "prenom", "telephone", "email", "matricule", "poste")
    corps, err = lire_corps_json(champs)
    if err:
        return jsonify({"erreur": err}), 400

    try:
        id_emp = corps.get("id") if "id" in corps else agence.prochain_id_personne()
        employe = Employe(
            id=id_emp,
            nom=corps["nom"],
            prenom=corps["prenom"],
            telephone=corps["telephone"],
            email=corps["email"],
            matricule=corps["matricule"],
            poste=corps["poste"],
        )
        agence.ajouter_employe(employe)
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(employe_en_dict(employe)), 201


@app.route("/employes/<matricule>", methods=["PUT"])
def modifier_employe(matricule):
    corps, err = lire_corps_json()
    if err:
        return jsonify({"erreur": err}), 400
    try:
        employe = agence.modifier_employe(matricule, **corps)
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(employe_en_dict(employe)), 200


@app.route("/employes/<matricule>", methods=["DELETE"])
def supprimer_employe(matricule):
    try:
        agence.supprimer_employe(matricule)
    except (RuntimeError, LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify({"message": f"Employé {normaliser_code(matricule)} supprimé."}), 200


# =====================================================================
# API REST — ASSURANCES ET OPTIONS
# =====================================================================

@app.route("/assurances", methods=["GET"])
def lister_assurances():
    return jsonify([assurance_en_dict(a) for a in agence.lister_assurances()]), 200


@app.route("/assurances/<raw_id>", methods=["GET"])
def consulter_assurance(raw_id):
    try:
        id_ass = lire_entier_url(raw_id, "id_assurance")
        assurance = agence.chercher_assurance(id_ass)
        if assurance is None:
            raise LookupError(f"Assurance introuvable : {id_ass}")
    except (LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(assurance_en_dict(assurance)), 200


@app.route("/assurances", methods=["POST"])
def ajouter_assurance():
    corps, err = lire_corps_json(("nom", "prix_journalier"))
    if err:
        return jsonify({"erreur": err}), 400
    try:
        id_ass = corps.get("id_assurance") if "id_assurance" in corps else agence.prochain_id_assurance()
        assurance = Assurance(
            id_assurance=id_ass,
            nom=corps["nom"],
            prix_journalier=corps["prix_journalier"],
        )
        agence.ajouter_assurance(assurance)
    except (RuntimeError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(assurance_en_dict(assurance)), 201


@app.route("/assurances/<raw_id>", methods=["PUT"])
def modifier_assurance(raw_id):
    corps, err = lire_corps_json()
    if err:
        return jsonify({"erreur": err}), 400
    try:
        id_ass = lire_entier_url(raw_id, "id_assurance")
        assurance = agence.modifier_assurance(id_ass, **corps)
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(assurance_en_dict(assurance)), 200


@app.route("/assurances/<raw_id>", methods=["DELETE"])
def supprimer_assurance(raw_id):
    try:
        id_ass = lire_entier_url(raw_id, "id_assurance")
        agence.supprimer_assurance(id_ass)
    except (RuntimeError, LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify({"message": f"Assurance #{id_ass} supprimée."}), 200


@app.route("/options", methods=["GET"])
def lister_options():
    return jsonify([option_en_dict(o) for o in agence.lister_options()]), 200


@app.route("/options/<raw_id>", methods=["GET"])
def consulter_option(raw_id):
    try:
        id_opt = lire_entier_url(raw_id, "id_option")
        option = agence.chercher_option(id_opt)
        if option is None:
            raise LookupError(f"Option introuvable : {id_opt}")
    except (LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(option_en_dict(option)), 200


@app.route("/options", methods=["POST"])
def ajouter_option():
    corps, err = lire_corps_json(("nom", "mode_tarification", "prix"))
    if err:
        return jsonify({"erreur": err}), 400
    try:
        id_opt = corps.get("id_option") if "id_option" in corps else agence.prochain_id_option()
        option = OptionLocation(
            id_option=id_opt,
            nom=corps["nom"],
            mode_tarification=corps["mode_tarification"],
            prix=corps["prix"],
        )
        agence.ajouter_option(option)
    except (RuntimeError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(option_en_dict(option)), 201


@app.route("/options/<raw_id>", methods=["PUT"])
def modifier_option(raw_id):
    corps, err = lire_corps_json()
    if err:
        return jsonify({"erreur": err}), 400
    try:
        id_opt = lire_entier_url(raw_id, "id_option")
        option = agence.modifier_option(id_opt, **corps)
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(option_en_dict(option)), 200


@app.route("/options/<raw_id>", methods=["DELETE"])
def supprimer_option(raw_id):
    try:
        id_opt = lire_entier_url(raw_id, "id_option")
        agence.supprimer_option(id_opt)
    except (RuntimeError, LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify({"message": f"Option #{id_opt} supprimée."}), 200


# =====================================================================
# API REST — LOCATIONS, FACTURES ET RETOURS
# =====================================================================

@app.route("/locations", methods=["GET"])
def lister_locations():
    try:
        locations = agence.lister_locations(statut=request.args.get("statut"))
    except ValueError as erreur:
        return reponse_erreur(erreur)
    return jsonify([location_en_dict(loc) for loc in locations]), 200


@app.route("/locations/<reference>", methods=["GET"])
def consulter_location(reference):
    try:
        location = agence.chercher_location(reference)
    except ValueError as erreur:
        return reponse_erreur(erreur)
    if location is None:
        return jsonify({"erreur": f"Location introuvable : {reference}"}), 404
    return jsonify(location_en_dict(location)), 200


@app.route("/locations", methods=["POST"])
def creer_location():
    champs = ("id_client", "immatriculation", "matricule_employe", "date_debut", "date_fin")
    corps, err = lire_corps_json(champs)
    if err:
        return jsonify({"erreur": err}), 400

    try:
        id_client = lire_entier_json(corps["id_client"], "id_client")
        immat = normaliser_code(corps["immatriculation"], "immatriculation")
        matricule = normaliser_code(corps["matricule_employe"], "matricule_employe")

        client = agence.chercher_client(id_client)
        if client is None:
            raise LookupError(f"Client introuvable : {id_client}")
        voiture = agence.chercher_voiture(immat)
        if voiture is None:
            raise LookupError(f"Voiture introuvable : {immat}")
        employe = agence.chercher_employe(matricule)
        if employe is None:
            raise LookupError(f"Employé introuvable : {matricule}")

        id_ass = corps.get("id_assurance")
        if id_ass is None or id_ass == "":
            raise ValueError("Une assurance est obligatoire pour toute nouvelle location.")
        id_ass_val = lire_entier_json(id_ass, "id_assurance")
        assurance = agence.chercher_assurance(id_ass_val)
        if assurance is None:
            raise LookupError(f"Assurance introuvable : {id_ass_val}")

        debut = lire_date(corps["date_debut"], "date_debut")
        fin = lire_date(corps["date_fin"], "date_fin")
        options = extraire_couples_options(corps.get("options"))
        mode_paiement = corps.get("mode_paiement", "Espèces")

        location = agence.creer_location(
            client=client,
            voiture=voiture,
            employe=employe,
            date_debut=debut,
            date_fin=fin,
            mode_paiement=mode_paiement,
            assurance=assurance,
            options=options,
        )
        actualiser_graphiques()
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)

    return jsonify(location_en_dict(location)), 201


@app.route("/locations/<reference>", methods=["PUT"])
def modifier_location(reference):
    corps, err = lire_corps_json()
    if err:
        return jsonify({"erreur": err}), 400

    try:
        voiture = None
        if "immatriculation" in corps:
            immat = normaliser_code(corps["immatriculation"], "immatriculation")
            voiture = agence.chercher_voiture(immat)
            if voiture is None:
                raise LookupError(f"Voiture introuvable : {immat}")

        date_debut = (
            lire_date(corps["date_debut"], "date_debut")
            if "date_debut" in corps else None
        )
        date_fin = (
            lire_date(corps["date_fin"], "date_fin")
            if "date_fin" in corps else None
        )

        assurance_fournie = "id_assurance" in corps
        assurance = None
        if assurance_fournie:
            id_ass = corps["id_assurance"]
            if id_ass is None or id_ass == "":
                raise ValueError("Une assurance est obligatoire pour toute location.")
            id_ass_val = lire_entier_json(id_ass, "id_assurance")
            assurance = agence.chercher_assurance(id_ass_val)
            if assurance is None:
                raise LookupError(f"Assurance introuvable : {id_ass_val}")

        options = (
            extraire_couples_options(corps["options"])
            if "options" in corps else None
        )
        mode_paiement = corps.get("mode_paiement")

        location = agence.modifier_location(
            reference=reference,
            voiture=voiture,
            date_debut=date_debut,
            date_fin=date_fin,
            assurance=assurance,
            assurance_fournie=assurance_fournie,
            options=options,
            mode_paiement=mode_paiement,
        )
        actualiser_graphiques()
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)

    return jsonify(location_en_dict(location)), 200


@app.route("/locations/<reference>/annuler", methods=["POST"])
def annuler_location(reference):
    try:
        location = agence.annuler_location(reference)
        actualiser_graphiques()
    except (RuntimeError, LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(location_en_dict(location)), 200


@app.route("/locations/<reference>/facture", methods=["POST"])
def generer_facture_location(reference):
    try:
        facture = agence.generer_facture(reference)
    except (RuntimeError, LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(facture_en_dict(facture)), 201


@app.route("/factures", methods=["GET"])
def lister_factures():
    return jsonify([facture_en_dict(f) for f in agence.lister_factures()]), 200


@app.route("/factures/<reference_location>", methods=["GET"])
def consulter_facture(reference_location):
    try:
        facture = agence.chercher_facture(reference_location)
        if facture is None:
            raise LookupError(f"Facture introuvable pour : {reference_location}")
    except (LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(facture_en_dict(facture)), 200


@app.route("/locations/<reference>/retour", methods=["POST"])
def enregistrer_retour_location(reference):
    corps = request.get_json(silent=True)
    if corps is None:
        corps = {}
    if not isinstance(corps, dict):
        return jsonify({"erreur": "Corps JSON invalide : un objet JSON est attendu."}), 400

    try:
        dt_retour = (
            lire_date(corps["date_retour"], "date_retour")
            if corps.get("date_retour") else date.today()
        )
        observations = corps.get("observations", "")
        etat_vehicule = corps.get("etat_vehicule", "Bon état")
        retour = agence.enregistrer_retour(
            reference_location=reference,
            date_retour=dt_retour,
            observations=observations,
            etat_vehicule=etat_vehicule,
        )
        actualiser_graphiques()
    except (RuntimeError, LookupError, TypeError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(retour_en_dict(retour)), 201


@app.route("/retours", methods=["GET"])
def lister_retours():
    return jsonify([retour_en_dict(r) for r in agence.lister_retours()]), 200


@app.route("/retours/<reference_location>", methods=["GET"])
def consulter_retour(reference_location):
    try:
        retour = agence.chercher_retour(reference_location)
        if retour is None:
            raise LookupError(f"Retour introuvable pour : {reference_location}")
    except (LookupError, ValueError) as erreur:
        return reponse_erreur(erreur)
    return jsonify(retour_en_dict(retour)), 200


# =====================================================================
# STATISTIQUES, ANALYSE ET VISUALISATION (NumPy, Pandas, Matplotlib)
# =====================================================================

@app.route("/ui/analyse", methods=["GET"])
def page_analyse():
    """GET /ui/analyse : exécute l'analyse en lecture seule et affiche les graphiques."""
    resultat = actualiser_graphiques()
    return render_template(
        "analyse.html",
        page_active="analyse",
        analyse=resultat,
        horodatage=time.time_ns(),
    )


@app.route("/analyse", methods=["GET"])
def obtenir_analyse_json():
    """GET /analyse : renvoie les résultats NumPy/Pandas au format JSON."""
    resultat = actualiser_graphiques()
    return jsonify({
        "stats_locations": resultat["stats_locations"],
        "stats_voitures": resultat["stats_voitures"],
        "shape_locations": list(resultat["shape_locations"]),
        "shape_voitures": list(resultat["shape_voitures"]),
        "repartition_statuts": resultat["repartition_statuts"],
        "repartition_categories": resultat["repartition_categories"],
        "locations_par_voiture": resultat["locations_par_voiture"],
        "graphiques": resultat["graphiques"],
        "graphiques_interactifs": resultat["graphiques_interactifs"],
        "horodatage": time.time_ns(),
    }), 200


if __name__ == "__main__":
    app.run(debug=True)
