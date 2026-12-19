"""Module d'analyse statistique et de visualisation pour RentCar Manager.

Ce module fonctionne EN LECTURE SEULE à partir des objets métier de `Agence`.
Il ne modifie jamais les voitures, clients ou locations d'origine.

Bibliothèques utilisées (notions fondamentales uniquement) :
- NumPy (`np.array`, `np.sum`, `np.mean`, `np.max`, `np.min`) : calculs numériques.
- Pandas (`pd.DataFrame`, `head`, `shape`, `value_counts`, `groupby`, `to_dict`) :
  organisation et analyse tabulaire des données.
- Matplotlib (`plt.figure`, `plt.bar`, `plt.title`, `plt.xlabel`, `plt.ylabel`,
  `plt.savefig`, `plt.close`) : génération des graphiques PNG.
"""

from pathlib import Path

import matplotlib
# Le mode "Agg" permet de créer des images PNG sans ouvrir de fenêtre graphique.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from models import CategorieVoiture, StatutLocation


# Dossier où Flask sert les images générées par Matplotlib
DOSSIER_GRAPHIQUES = Path(__file__).resolve().parent / "static" / "graphiques"


# =====================================================================
# 1. NUMPY — CALCULS NUMÉRIQUES SIMPLES
# =====================================================================

def calculer_statistiques_locations(locations):
    """Calcule les indicateurs numériques des locations avec NumPy.

    Paramètre :
        locations (list) : liste d'objets `Location`.
    Retourne :
        dict contenant total, moyenne, maximum, minimum et nombre de locations.
    """
    montants = []
    for loc in locations:
        montants.append(loc.montant_total)

    # Gestion d'une liste vide pour éviter toute erreur NumPy
    if len(montants) == 0:
        return {
            "nombre_locations": 0,
            "montant_total": 0.0,
            "montant_moyen": 0.0,
            "montant_max": 0.0,
            "montant_min": 0.0,
        }

    # Transformation de la liste Python en tableau NumPy
    tableau_montants = np.array(montants, dtype=float)

    return {
        "nombre_locations": len(tableau_montants),
        "montant_total": round(float(np.sum(tableau_montants)), 2),
        "montant_moyen": round(float(np.mean(tableau_montants)), 2),
        "montant_max": round(float(np.max(tableau_montants)), 2),
        "montant_min": round(float(np.min(tableau_montants)), 2),
    }


def calculer_statistiques_voitures(voitures):
    """Calcule les indicateurs numériques des tarifs des voitures avec NumPy."""
    prix_liste = []
    for voiture in voitures:
        prix_liste.append(voiture.prix_journalier)

    if len(prix_liste) == 0:
        return {
            "nombre_voitures": 0,
            "prix_moyen": 0.0,
            "prix_max": 0.0,
            "prix_min": 0.0,
        }

    tableau_prix = np.array(prix_liste, dtype=float)

    return {
        "nombre_voitures": len(tableau_prix),
        "prix_moyen": round(float(np.mean(tableau_prix)), 2),
        "prix_max": round(float(np.max(tableau_prix)), 2),
        "prix_min": round(float(np.min(tableau_prix)), 2),
    }


# =====================================================================
# 2. PANDAS — ORGANISATION ET ANALYSE DES DONNÉES
# =====================================================================

def creer_dataframe_locations(locations):
    """Transforme la liste des objets Location en DataFrame Pandas."""
    lignes = []
    for loc in locations:
        lignes.append({
            "reference": loc.reference,
            "immatriculation": loc.voiture.immatriculation,
            "categorie": loc.voiture.categorie.value,
            "statut": loc.statut.value,
            "duree": loc.calculer_duree(),
            "montant_total": loc.montant_total,
        })

    if len(lignes) == 0:
        return pd.DataFrame(
            columns=["reference", "immatriculation", "categorie", "statut", "duree", "montant_total"]
        )
    return pd.DataFrame(lignes)


def creer_dataframe_voitures(voitures):
    """Transforme la liste des objets Voiture en DataFrame Pandas."""
    lignes = []
    for v in voitures:
        lignes.append({
            "immatriculation": v.immatriculation,
            "marque": v.marque,
            "modele": v.modele,
            "categorie": v.categorie.value,
            "type_carburant": v.type_carburant.value,
            "prix_journalier": v.prix_journalier,
        })

    if len(lignes) == 0:
        return pd.DataFrame(
            columns=["immatriculation", "marque", "modele", "categorie", "type_carburant", "prix_journalier"]
        )
    return pd.DataFrame(lignes)


def analyser_locations_par_statut(locations):
    """Compte le nombre de locations pour chaque statut (ACTIVE, TERMINEE, ANNULEE)."""
    df = creer_dataframe_locations(locations)
    comptage = df["statut"].value_counts()

    # On garde toujours les 3 statuts officiels de l'Enum (0 si absent)
    lignes = []
    for statut in StatutLocation:
        nombre = int(comptage.get(statut.value, 0))
        lignes.append({"statut": statut.value, "nombre": nombre})

    return lignes


def analyser_voitures_par_categorie(voitures):
    """Compte le nombre de voitures dans chaque catégorie de l'Enum."""
    df = creer_dataframe_voitures(voitures)
    comptage = df["categorie"].value_counts()

    lignes = []
    for categorie in CategorieVoiture:
        nombre = int(comptage.get(categorie.value, 0))
        lignes.append({"categorie": categorie.value, "nombre": nombre})

    return lignes


def analyser_locations_par_voiture(locations):
    """Regroupe les locations par immatriculation avec Pandas `groupby()`."""
    df = creer_dataframe_locations(locations)
    if df.empty:
        return []

    # Regroupement simple : nombre de locations et montant cumulé par voiture
    groupe = df.groupby("immatriculation")["montant_total"].agg(["count", "sum"])
    groupe = groupe.reset_index()
    groupe = groupe.rename(columns={"count": "nombre_locations", "sum": "montant_cumule"})
    groupe["nombre_locations"] = groupe["nombre_locations"].astype(int)
    groupe["montant_cumule"] = groupe["montant_cumule"].round(2)

    # Conversion en liste de dictionnaires simple pour Flask / Jinja2
    return groupe.to_dict(orient="records")


# =====================================================================
# 3. MATPLOTLIB — GÉNÉRATION DES 3 GRAPHIQUES EN BARRES (PNG)
# =====================================================================

def _creer_graphique_barres(etiquettes, valeurs, titre, axe_x, axe_y, chemin_fichier, couleur):
    """Génère un graphique en barres simple, lisible et l'enregistre en PNG."""
    plt.figure(figsize=(6.5, 4))
    barres = plt.bar(etiquettes, valeurs, color=couleur)

    # Afficher la valeur exacte au-dessus de chaque barre
    for barre in barres:
        hauteur = barre.get_height()
        plt.text(
            barre.get_x() + barre.get_width() / 2,
            hauteur,
            str(int(hauteur)),
            ha="center",
            va="bottom",
        )

    plt.title(titre)
    plt.xlabel(axe_x)
    plt.ylabel(axe_y)
    plt.ylim(0, max(valeurs) + 1 if len(valeurs) > 0 else 1)
    plt.yticks(range(0, int(max(valeurs)) + 2 if len(valeurs) > 0 else 2))
    plt.tight_layout()
    plt.savefig(chemin_fichier)
    # Toujours fermer la figure pour libérer la mémoire du serveur Flask
    plt.close()


def generer_graphiques(
    repartition_statuts,
    repartition_categories,
    locations_par_voiture,
    dossier_sortie=DOSSIER_GRAPHIQUES,
):
    """Crée les 3 graphiques PNG uniquement si des données réelles existent."""
    dossier = Path(dossier_sortie)
    dossier.mkdir(parents=True, exist_ok=True)

    fichiers = {
        "statuts": None,
        "categories": None,
        "voitures": None,
    }

    # Graphique 1 : Répartition des locations par statut
    total_statuts = sum(ligne["nombre"] for ligne in repartition_statuts)
    if total_statuts > 0:
        etiquettes = [ligne["statut"] for ligne in repartition_statuts]
        valeurs = [ligne["nombre"] for ligne in repartition_statuts]
        nom_fichier = "locations_par_statut.png"
        _creer_graphique_barres(
            etiquettes=etiquettes,
            valeurs=valeurs,
            titre="Répartition des locations par statut",
            axe_x="Statut de la location",
            axe_y="Nombre de locations",
            chemin_fichier=dossier / nom_fichier,
            couleur="#2563eb",
        )
        fichiers["statuts"] = f"graphiques/{nom_fichier}"

    # Graphique 2 : Nombre de voitures par catégorie
    total_categories = sum(ligne["nombre"] for ligne in repartition_categories)
    if total_categories > 0:
        etiquettes = [ligne["categorie"] for ligne in repartition_categories]
        valeurs = [ligne["nombre"] for ligne in repartition_categories]
        nom_fichier = "voitures_par_categorie.png"
        _creer_graphique_barres(
            etiquettes=etiquettes,
            valeurs=valeurs,
            titre="Nombre de voitures par catégorie",
            axe_x="Catégorie de voiture",
            axe_y="Nombre de voitures",
            chemin_fichier=dossier / nom_fichier,
            couleur="#0f766e",
        )
        fichiers["categories"] = f"graphiques/{nom_fichier}"

    # Graphique 3 : Nombre de locations par voiture
    if len(locations_par_voiture) > 0:
        etiquettes = [ligne["immatriculation"] for ligne in locations_par_voiture]
        valeurs = [ligne["nombre_locations"] for ligne in locations_par_voiture]
        nom_fichier = "locations_par_voiture.png"
        _creer_graphique_barres(
            etiquettes=etiquettes,
            valeurs=valeurs,
            titre="Nombre de locations par voiture",
            axe_x="Immatriculation",
            axe_y="Nombre de locations",
            chemin_fichier=dossier / nom_fichier,
            couleur="#d97706",
        )
        fichiers["voitures"] = f"graphiques/{nom_fichier}"

    return fichiers


# =====================================================================
# 4. FONCTION PRINCIPALE APPELÉE PAR FLASK
# =====================================================================

def executer_analyse_complete(agence, dossier_sortie=DOSSIER_GRAPHIQUES):
    """Assemble les calculs NumPy, les tableaux Pandas et les graphiques Matplotlib."""
    # Lecture seule des objets métier existants
    locations = agence.lister_locations()
    voitures = agence.lister_voitures()

    stats_locations = calculer_statistiques_locations(locations)
    stats_voitures = calculer_statistiques_voitures(voitures)

    df_locations = creer_dataframe_locations(locations)
    df_voitures = creer_dataframe_voitures(voitures)

    repartition_statuts = analyser_locations_par_statut(locations)
    repartition_categories = analyser_voitures_par_categorie(voitures)
    locations_par_voiture = analyser_locations_par_voiture(locations)

    graphiques = generer_graphiques(
        repartition_statuts=repartition_statuts,
        repartition_categories=repartition_categories,
        locations_par_voiture=locations_par_voiture,
        dossier_sortie=dossier_sortie,
    )

    return {
        "stats_locations": stats_locations,
        "stats_voitures": stats_voitures,
        "shape_locations": df_locations.shape,
        "shape_voitures": df_voitures.shape,
        "apercu_locations": df_locations.head(5).to_dict(orient="records"),
        "repartition_statuts": repartition_statuts,
        "repartition_categories": repartition_categories,
        "locations_par_voiture": locations_par_voiture,
        "graphiques": graphiques,
    }
