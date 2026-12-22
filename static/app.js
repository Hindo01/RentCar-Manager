/* =====================================================================
   RentCar Manager — JavaScript natif (fetch + async/await + DOM sécurisé)
   Principe :
   - Les valeurs des Enum viennent de Python (Jinja2 + GET /enums).
   - Chaque appel réseau passe par `requeteAPI()` (try/catch + response.ok).
   - Aucun `innerHTML` : on utilise `textContent` pour éviter les failles XSS.
   ===================================================================== */

const messageZone = document.getElementById("message-zone");
const modal = document.getElementById("detail-modal");
const modalTitle = document.getElementById("modal-title");
const modalBody = document.getElementById("modal-body");

let enumsCache = null;

async function obtenirEnums() {
    if (enumsCache) return enumsCache;
    const res = await requeteAPI("/enums");
    if (res.ok) enumsCache = res.donnees;
    return enumsCache;
}

/* ---------- Utilitaires ---------- */

function afficherMessage(texte, type = "success") {
    messageZone.textContent = texte;
    messageZone.className = `alert ${type}`;
}

function cacherMessage() {
    messageZone.className = "alert hidden";
}

function formaterPrix(valeur) {
    return `${Number(valeur).toFixed(2)} DH`;
}

function dateISO(decalageJours = 0) {
    const d = new Date();
    d.setDate(d.getDate() + decalageJours);
    const annee = d.getFullYear();
    const mois = String(d.getMonth() + 1).padStart(2, "0");
    const jour = String(d.getDate()).padStart(2, "0");
    return `${annee}-${mois}-${jour}`;
}

function creerCellule(texte) {
    const td = document.createElement("td");
    td.textContent = texte;
    return td;
}

function creerBadge(texte, variante) {
    const span = document.createElement("span");
    span.className = `badge badge-${variante}`;
    span.textContent = texte;
    return span;
}

function badgeStatut(statut) {
    if (statut === "ACTIVE") return creerBadge("ACTIVE", "success");
    if (statut === "TERMINEE") return creerBadge("TERMINEE", "neutral");
    return creerBadge("ANNULEE", "danger");
}

function badgeStatutVoiture(statut) {
    if (statut === "Disponible") return creerBadge("Disponible", "success");
    if (statut === "Réservée") return creerBadge("Réservée", "info");
    return creerBadge("Louée", "warning");
}

function ajouterLigneVide(tbody, nbColonnes, texte) {
    const tr = document.createElement("tr");
    const td = creerCellule(texte);
    td.colSpan = nbColonnes;
    td.className = "empty-cell";
    tr.appendChild(td);
    tbody.appendChild(tr);
}

/* ---------- Menu mobile ---------- */
const btnMenu = document.getElementById("btn-menu-toggle");
const sidebar = document.getElementById("sidebar");
if (btnMenu && sidebar) {
    btnMenu.addEventListener("click", () => sidebar.classList.toggle("open"));
}

/* ---------- Modale réutilisable ---------- */
function ouvrirModale(titre, contenuElement) {
    modalTitle.textContent = titre;
    modalBody.replaceChildren(contenuElement);
    modal.classList.remove("hidden");
}

function fermerModale() {
    modal.classList.add("hidden");
}

document.getElementById("modal-close")?.addEventListener("click", fermerModale);
document.getElementById("modal-backdrop")?.addEventListener("click", fermerModale);

function creerListeDetails(paires) {
    const dl = document.createElement("dl");
    dl.className = "detail-list";
    for (const [label, valeur] of paires) {
        const dt = document.createElement("dt");
        dt.className = "detail-label";
        dt.textContent = label;
        const dd = document.createElement("dd");
        dd.textContent = valeur;
        dl.appendChild(dt);
        dl.appendChild(dd);
    }
    return dl;
}

function creerChampFormulaire(config) {
    const div = document.createElement("div");
    div.className = "field";
    const label = document.createElement("label");
    label.textContent = config.label;
    label.htmlFor = `edit-${config.name}`;
    div.appendChild(label);

    let input;
    if (config.type === "select") {
        input = document.createElement("select");
        for (const val of config.options) {
            const opt = document.createElement("option");
            opt.value = val;
            opt.textContent = val;
            if (String(val) === String(config.value)) opt.selected = true;
            input.appendChild(opt);
        }
    } else {
        input = document.createElement("input");
        input.type = config.type || "text";
        input.value = config.value ?? "";
        if (config.step) input.step = config.step;
        if (config.min !== undefined) input.min = config.min;
    }
    input.id = `edit-${config.name}`;
    input.name = config.name;
    input.required = config.required !== false;
    div.appendChild(input);
    return div;
}

function ouvrirModaleEdition(titre, champs, onSubmit) {
    const form = document.createElement("form");
    form.className = "form-grid";
    for (const c of champs) form.appendChild(creerChampFormulaire(c));

    const actions = document.createElement("div");
    actions.className = "form-actions";
    const btn = document.createElement("button");
    btn.type = "submit";
    btn.className = "btn btn-primary";
    btn.textContent = "Enregistrer les modifications";
    actions.appendChild(btn);
    form.appendChild(actions);

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const donnees = {};
        for (const c of champs) {
            const brut = document.getElementById(`edit-${c.name}`).value;
            donnees[c.name] = c.cast === "number" ? Number(brut) : brut;
        }
        await onSubmit(donnees);
    });
    ouvrirModale(titre, form);
}

/* ---------- Helper HTTP (try/catch + response.ok) ---------- */
async function requeteAPI(url, options = {}) {
    try {
        const reponse = await fetch(url, options);
        let donnees = null;
        try {
            donnees = await reponse.json();
        } catch {
            donnees = null;
        }
        if (!reponse.ok) {
            return {
                ok: false,
                status: reponse.status,
                erreur: donnees?.erreur || `Erreur serveur (code ${reponse.status}).`,
                donnees,
            };
        }
        return { ok: true, status: reponse.status, donnees };
    } catch {
        return {
            ok: false,
            status: 0,
            erreur: "Impossible de contacter le serveur Flask. Vérifiez qu'il est démarré.",
            donnees: null,
        };
    }
}

async function envoyerJSON(url, methode, corps) {
    return requeteAPI(url, {
        method: methode,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(corps),
    });
}

/* ---------- Modale Facture ---------- */
async function afficherModaleFacture(referenceLocation) {
    const res = await requeteAPI(`/factures/${encodeURIComponent(referenceLocation)}`);
    if (!res.ok) {
        afficherMessage(`(${res.status}) ${res.erreur}`, "warning");
        return;
    }
    const f = res.donnees;
    const bloc = document.createElement("div");
    bloc.appendChild(
        creerListeDetails([
            ["N° Facture", f.numero],
            ["Location", f.reference_location],
            ["Date d'émission", f.date_emission],
            ["Montant location", formaterPrix(f.montant_location)],
            ["Montant assurance", formaterPrix(f.montant_assurance)],
            ["Montant options", formaterPrix(f.montant_options)],
        ])
    );

    if (f.details_options && f.details_options.length > 0) {
        const h3 = document.createElement("h3");
        h3.textContent = "Détail des options";
        h3.style.margin = "12px 0 8px";
        h3.style.fontSize = "0.95rem";
        bloc.appendChild(h3);
        const ul = document.createElement("ul");
        ul.style.paddingLeft = "18px";
        ul.style.fontSize = "0.88rem";
        for (const o of f.details_options) {
            const li = document.createElement("li");
            li.textContent = `${o.nom} × ${o.quantite} (${o.mode_tarification}, ${formaterPrix(o.prix_unitaire)}) = ${formaterPrix(o.sous_total)}`;
            ul.appendChild(li);
        }
        bloc.appendChild(ul);
    }

    const totalDiv = document.createElement("div");
    totalDiv.className = "invoice-total";
    const s1 = document.createElement("span");
    s1.textContent = "Montant total";
    const s2 = document.createElement("span");
    s2.textContent = formaterPrix(f.montant_total);
    totalDiv.appendChild(s1);
    totalDiv.appendChild(s2);
    bloc.appendChild(totalDiv);

    const note = document.createElement("p");
    note.className = "hint-text";
    note.style.marginTop = "10px";
    note.textContent = "Récapitulatif financier généré par RentCar Manager (pas de paiement bancaire).";
    bloc.appendChild(note);
    ouvrirModale(`Facture ${f.numero}`, bloc);
}

/* =====================================================================
   PAGE : DASHBOARD
   ===================================================================== */
function mettreAJourKPIsDashboard(s) {
    const set = (id, val) => {
        const el = document.getElementById(id);
        if (el) el.textContent = val;
    };
    set("stat-total-voitures", s.total_voitures);
    set(
        "stat-hint-flotte",
        `${s.voitures_disponibles} dispo · ${s.voitures_reservees ?? 0} réservée(s) · ${s.voitures_louees} louée(s)`
    );
    set("stat-total-clients", s.total_clients);
    set("stat-total-employes", s.total_employes);
    set("stat-total-locations", s.total_locations);
    set(
        "stat-hint-locations",
        `${s.locations_actives} active(s) · ${s.locations_terminees} terminée(s) · ${s.locations_annulees} annulée(s)`
    );
    set("stat-retours-factures", `${s.total_retours} / ${s.total_factures}`);
    set("stat-revenus", formaterPrix(s.revenus_calcules));
}

function rendreGraphiqueInteractif(divId, emptyId, donnees, options) {
    const conteneur = document.getElementById(divId);
    const msgVide = document.getElementById(emptyId);
    if (!conteneur) return;

    const vide = !donnees || !donnees.total || donnees.total === 0 || !donnees.etiquettes || donnees.etiquettes.length === 0;
    if (vide) {
        conteneur.classList.add("hidden");
        if (msgVide) msgVide.classList.remove("hidden");
        if (typeof Plotly !== "undefined") Plotly.purge(conteneur);
        return;
    }

    if (typeof Plotly === "undefined") {
        conteneur.classList.add("hidden");
        if (msgVide) {
            msgVide.textContent = "Plotly.js local introuvable : graphique interactif indisponible.";
            msgVide.classList.remove("hidden");
        }
        return;
    }

    conteneur.classList.remove("hidden");
    if (msgVide) msgVide.classList.add("hidden");

    const maxVal = Math.max(...donnees.valeurs, 1);
    let traces;

    if (options.legendeParBarre) {
        traces = donnees.etiquettes.map((etiquette, idx) => ({
            type: "bar",
            name: etiquette,
            x: [etiquette],
            y: [donnees.valeurs[idx]],
            text: [String(donnees.valeurs[idx])],
            textposition: "outside",
            cliponaxis: false,
            marker: { color: options.couleurs[idx % options.couleurs.length] },
            hovertemplate: `<b>%{x}</b><br>${options.libelleY} : <b>%{y}</b><extra></extra>`,
        }));
    } else {
        const customdata = donnees.montants
            ? donnees.montants.map((m) => formaterPrix(m))
            : undefined;
        const hovertemplate = donnees.montants
            ? `<b>%{x}</b><br>${options.libelleY} : <b>%{y}</b><br>Montant cumulé : <b>%{customdata}</b><extra></extra>`
            : `<b>%{x}</b><br>${options.libelleY} : <b>%{y}</b><extra></extra>`;
        traces = [
            {
                type: "bar",
                name: options.nomSerie || options.libelleY,
                x: donnees.etiquettes,
                y: donnees.valeurs,
                text: donnees.valeurs.map(String),
                textposition: "outside",
                cliponaxis: false,
                customdata,
                marker: { color: options.couleurs[0] },
                hovertemplate,
            },
        ];
    }

    const layout = {
        margin: { t: 24, r: 16, b: 56, l: 48 },
        height: 290,
        barmode: "group",
        showlegend: true,
        legend: { orientation: "h", y: -0.25, x: 0 },
        paper_bgcolor: "#ffffff",
        plot_bgcolor: "#f8fafc",
        xaxis: { title: options.axeX, type: "category", automargin: true },
        yaxis: {
            title: options.axeY,
            range: [0, maxVal + Math.max(1, Math.ceil(maxVal * 0.25))],
            dtick: maxVal <= 10 ? 1 : undefined,
            zeroline: true,
        },
        font: { family: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif", size: 12 },
    };

    Plotly.react(conteneur, traces, layout, {
        responsive: true,
        displaylogo: false,
        modeBarButtonsToRemove: ["lasso2d", "select2d"],
    });
}

function rendreTousLesGraphiques(interactifs) {
    if (!interactifs) return;
    rendreGraphiqueInteractif("chart-statuts", "chart-statuts-empty", interactifs.statuts, {
        axeX: "Statut",
        axeY: "Locations",
        libelleY: "Nombre de locations",
        legendeParBarre: true,
        couleurs: ["#16a34a", "#64748b", "#dc2626"],
    });
    rendreGraphiqueInteractif("chart-categories", "chart-categories-empty", interactifs.categories, {
        axeX: "Catégorie",
        axeY: "Voitures",
        libelleY: "Nombre de voitures",
        legendeParBarre: true,
        couleurs: ["#2563eb", "#0f766e", "#d97706", "#7c3aed", "#475569"],
    });
    rendreGraphiqueInteractif("chart-voitures", "chart-voitures-empty", interactifs.voitures, {
        axeX: "Immatriculation",
        axeY: "Locations",
        libelleY: "Nombre de locations",
        nomSerie: "Locations par voiture",
        legendeParBarre: false,
        couleurs: ["#d97706"],
    });
}

async function initDashboard() {
    const initialEl = document.getElementById("initial-analytics-data");
    if (initialEl && initialEl.textContent.trim()) {
        try {
            rendreTousLesGraphiques(JSON.parse(initialEl.textContent));
        } catch {
            // Rechargement asynchrone ci-dessous si le JSON embarqué échoue
        }
    }

    const [resStats, resLoc, resVoi] = await Promise.all([
        requeteAPI(`/stats?t=${Date.now()}`, { cache: "no-store" }),
        requeteAPI(`/locations?t=${Date.now()}`, { cache: "no-store" }),
        requeteAPI(`/voitures?t=${Date.now()}`, { cache: "no-store" }),
    ]);

    if (!resStats.ok) {
        afficherMessage(resStats.erreur, "error");
        return;
    }

    mettreAJourKPIsDashboard(resStats.donnees);

    const tbodyLoc = document.getElementById("tbody-recent-locations");
    tbodyLoc.replaceChildren();
    const locs = resLoc.ok ? resLoc.donnees.slice(-5).reverse() : [];
    if (locs.length === 0) {
        ajouterLigneVide(tbodyLoc, 6, "Aucune location enregistrée.");
    } else {
        for (const loc of locs) {
            const tr = document.createElement("tr");
            tr.appendChild(creerCellule(loc.reference));
            tr.appendChild(creerCellule(loc.client.nom_complet));
            tr.appendChild(creerCellule(`${loc.voiture.marque} ${loc.voiture.modele}`));
            tr.appendChild(creerCellule(loc.employe.matricule));
            tr.appendChild(creerCellule(formaterPrix(loc.montant_total)));
            const tdS = document.createElement("td");
            tdS.appendChild(badgeStatut(loc.statut));
            tr.appendChild(tdS);
            tbodyLoc.appendChild(tr);
        }
    }

    const tbodyFlotte = document.getElementById("tbody-fleet-overview");
    tbodyFlotte.replaceChildren();
    const voitures = resVoi.ok ? resVoi.donnees : [];
    if (voitures.length === 0) {
        ajouterLigneVide(tbodyFlotte, 5, "Aucune voiture enregistrée.");
    } else {
        for (const v of voitures) {
            const tr = document.createElement("tr");
            tr.appendChild(creerCellule(v.immatriculation));
            tr.appendChild(creerCellule(`${v.marque} ${v.modele}`));
            tr.appendChild(creerCellule(v.categorie));
            tr.appendChild(creerCellule(formaterPrix(v.prix_journalier)));
            const tdD = document.createElement("td");
            tdD.appendChild(badgeStatutVoiture(v.statut || (v.disponible ? "Disponible" : "Louée")));
            tr.appendChild(tdD);
            tbodyFlotte.appendChild(tr);
        }
    }

    const btnRefresh = document.getElementById("btn-refresh-analytics");
    if (btnRefresh && !btnRefresh.dataset.bound) {
        btnRefresh.dataset.bound = "1";
        btnRefresh.addEventListener("click", rafraichirAnalyseDashboard);
    }
}

async function rafraichirAnalyseDashboard() {
    const res = await requeteAPI(`/analyse?t=${Date.now()}`, { cache: "no-store" });
    if (!res.ok) {
        afficherMessage(res.erreur, "error");
        return;
    }

    const a = res.donnees;
    const elMoy = document.getElementById("stat-montant-moyen");
    const elHintMontants = document.getElementById("stat-hint-montants");
    const elPrix = document.getElementById("stat-prix-moyen");
    const elHintPrix = document.getElementById("stat-hint-prix");

    if (elMoy) elMoy.textContent = formaterPrix(a.stats_locations.montant_moyen);
    if (elHintMontants) {
        elHintMontants.textContent = `Min : ${Number(a.stats_locations.montant_min).toFixed(2)} · Max : ${Number(a.stats_locations.montant_max).toFixed(2)}`;
    }
    if (elPrix) elPrix.textContent = formaterPrix(a.stats_voitures.prix_moyen);
    if (elHintPrix) {
        elHintPrix.textContent = `Min : ${Number(a.stats_voitures.prix_min).toFixed(2)} · Max : ${Number(a.stats_voitures.prix_max).toFixed(2)}`;
    }

    rendreTousLesGraphiques(a.graphiques_interactifs);
    await initDashboard();
}

async function initDashboardStatsRapides() {
    const resStats = await requeteAPI(`/stats?t=${Date.now()}`, { cache: "no-store" });
    if (!resStats.ok) return;
    mettreAJourKPIsDashboard(resStats.donnees);
}

// Empêche le navigateur d'afficher une ancienne copie (bfcache) lors d'un retour arrière
window.addEventListener("pageshow", (event) => {
    if (event.persisted && document.body.dataset.page === "dashboard") {
        window.location.reload();
    }
});

/* =====================================================================
   PAGE : VOITURES
   ===================================================================== */
async function chargerVoitures() {
    const params = new URLSearchParams();
    const q = document.getElementById("search-voiture").value.trim();
    const cat = document.getElementById("filter-categorie").value;
    const carb = document.getElementById("filter-carburant").value;
    const dispo = document.getElementById("filter-dispo").value;
    if (q) params.set("q", q);
    if (cat) params.set("categorie", cat);
    if (carb) params.set("carburant", carb);
    if (dispo) params.set("statut", dispo);

    const url = params.toString() ? `/voitures?${params.toString()}` : "/voitures";
    const res = await requeteAPI(url);
    if (!res.ok) {
        afficherMessage(res.erreur, "error");
        return;
    }

    const tbody = document.getElementById("tbody-voitures");
    tbody.replaceChildren();
    if (res.donnees.length === 0) {
        ajouterLigneVide(tbody, 9, "Aucune voiture trouvée.");
        return;
    }

    for (const v of res.donnees) {
        const tr = document.createElement("tr");
        tr.appendChild(creerCellule(v.immatriculation));
        tr.appendChild(creerCellule(`${v.marque} ${v.modele}`));
        tr.appendChild(creerCellule(v.annee));
        tr.appendChild(creerCellule(v.categorie));
        tr.appendChild(creerCellule(v.type_carburant));
        tr.appendChild(creerCellule(v.nombre_places));
        tr.appendChild(creerCellule(formaterPrix(v.prix_journalier)));
        const tdD = document.createElement("td");
        tdD.appendChild(badgeStatutVoiture(v.statut || (v.disponible ? "Disponible" : "Louée")));
        tr.appendChild(tdD);

        const tdAct = document.createElement("td");
        const grp = document.createElement("div");
        grp.className = "btn-group";

        const btnEdit = document.createElement("button");
        btnEdit.type = "button";
        btnEdit.className = "btn btn-secondary btn-sm";
        btnEdit.textContent = "Modifier";
        btnEdit.addEventListener("click", async () => {
            const enums = await obtenirEnums();
            if (!enums) return;
            ouvrirModaleEdition(
                `Modifier ${v.immatriculation}`,
                [
                    { name: "marque", label: "Marque", value: v.marque },
                    { name: "modele", label: "Modèle", value: v.modele },
                    { name: "annee", label: "Année", type: "number", value: v.annee, cast: "number" },
                    { name: "prix_journalier", label: "Prix / jour (DH)", type: "number", step: "0.01", min: 0.01, value: v.prix_journalier, cast: "number" },
                    { name: "nombre_places", label: "Places", type: "number", min: 1, value: v.nombre_places, cast: "number" },
                    { name: "type_carburant", label: "Carburant", type: "select", options: enums.TypeCarburant, value: v.type_carburant },
                    { name: "categorie", label: "Catégorie", type: "select", options: enums.CategorieVoiture, value: v.categorie },
                ],
                async (payload) => {
                    const r = await envoyerJSON(`/voitures/${encodeURIComponent(v.immatriculation)}`, "PUT", payload);
                    if (!r.ok) {
                        afficherMessage(`(${r.status}) ${r.erreur}`, "error");
                        return;
                    }
                    fermerModale();
                    afficherMessage(`Voiture ${v.immatriculation} mise à jour.`, "success");
                    await chargerVoitures();
                }
            );
        });
        grp.appendChild(btnEdit);

        const btnDel = document.createElement("button");
        btnDel.type = "button";
        btnDel.className = "btn btn-danger btn-sm";
        btnDel.textContent = "Supprimer";
        btnDel.addEventListener("click", async () => {
            const r = await requeteAPI(`/voitures/${encodeURIComponent(v.immatriculation)}`, { method: "DELETE" });
            if (!r.ok) {
                afficherMessage(`(${r.status}) ${r.erreur}`, r.status === 409 ? "warning" : "error");
                return;
            }
            afficherMessage(`Voiture ${v.immatriculation} supprimée.`, "success");
            await chargerVoitures();
        });
        grp.appendChild(btnDel);

        tdAct.appendChild(grp);
        tr.appendChild(tdAct);
        tbody.appendChild(tr);
    }
}

function initVoitures() {
    chargerVoitures();
    document.getElementById("btn-filtrer-voitures").addEventListener("click", () => {
        cacherMessage();
        chargerVoitures();
    });
    document.getElementById("btn-reset-voitures").addEventListener("click", () => {
        document.getElementById("search-voiture").value = "";
        document.getElementById("filter-categorie").value = "";
        document.getElementById("filter-carburant").value = "";
        document.getElementById("filter-dispo").value = "";
        cacherMessage();
        chargerVoitures();
    });
    document.getElementById("form-voiture").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await envoyerJSON("/voitures", "POST", {
            immatriculation: document.getElementById("v-immat").value,
            marque: document.getElementById("v-marque").value,
            modele: document.getElementById("v-modele").value,
            annee: Number(document.getElementById("v-annee").value),
            prix_journalier: Number(document.getElementById("v-prix").value),
            nombre_places: Number(document.getElementById("v-places").value),
            type_carburant: document.getElementById("v-carburant").value,
            categorie: document.getElementById("v-categorie").value,
        });
        if (!res.ok) {
            afficherMessage(`(${res.status}) ${res.erreur}`, res.status === 409 ? "warning" : "error");
            return;
        }
        afficherMessage(`Voiture ${res.donnees.immatriculation} ajoutée.`, "success");
        e.target.reset();
        await chargerVoitures();
    });
}

/* =====================================================================
   PAGE : CLIENTS
   ===================================================================== */
async function chargerClients(terme = "") {
    const url = terme ? `/clients?q=${encodeURIComponent(terme)}` : "/clients";
    const res = await requeteAPI(url);
    if (!res.ok) {
        afficherMessage(res.erreur, "error");
        return;
    }

    const tbody = document.getElementById("tbody-clients");
    tbody.replaceChildren();
    if (res.donnees.length === 0) {
        ajouterLigneVide(tbody, 7, "Aucun client trouvé.");
        return;
    }

    for (const c of res.donnees) {
        const tr = document.createElement("tr");
        tr.appendChild(creerCellule(c.id));
        tr.appendChild(creerCellule(c.nom_complet));
        tr.appendChild(creerCellule(c.telephone));
        tr.appendChild(creerCellule(c.email));
        tr.appendChild(creerCellule(c.numero_permis));
        const tdP = document.createElement("td");
        tdP.appendChild(c.permis_valide ? creerBadge("Valide", "success") : creerBadge("Invalide", "danger"));
        tr.appendChild(tdP);

        const tdAct = document.createElement("td");
        const grp = document.createElement("div");
        grp.className = "btn-group";

        const btnHist = document.createElement("button");
        btnHist.type = "button";
        btnHist.className = "btn btn-secondary btn-sm";
        btnHist.textContent = "Historique";
        btnHist.addEventListener("click", () => voirHistoriqueClient(c.id));
        grp.appendChild(btnHist);

        const btnEdit = document.createElement("button");
        btnEdit.type = "button";
        btnEdit.className = "btn btn-ghost btn-sm";
        btnEdit.textContent = "Modifier";
        btnEdit.addEventListener("click", () => {
            ouvrirModaleEdition(
                `Modifier client #${c.id}`,
                [
                    { name: "nom", label: "Nom", value: c.nom },
                    { name: "prenom", label: "Prénom", value: c.prenom },
                    { name: "telephone", label: "Téléphone", value: c.telephone },
                    { name: "email", label: "Email", type: "email", value: c.email },
                    { name: "numero_permis", label: "Numéro de permis", value: c.numero_permis },
                    { name: "date_obtention_permis", label: "Date d'obtention", type: "date", value: c.date_obtention_permis },
                ],
                async (payload) => {
                    const r = await envoyerJSON(`/clients/${c.id}`, "PUT", payload);
                    if (!r.ok) {
                        afficherMessage(`(${r.status}) ${r.erreur}`, r.status === 409 ? "warning" : "error");
                        return;
                    }
                    fermerModale();
                    afficherMessage(`Client #${c.id} mis à jour.`, "success");
                    await chargerClients(document.getElementById("search-client").value.trim());
                }
            );
        });
        grp.appendChild(btnEdit);

        const btnDel = document.createElement("button");
        btnDel.type = "button";
        btnDel.className = "btn btn-danger btn-sm";
        btnDel.textContent = "Supprimer";
        btnDel.addEventListener("click", async () => {
            if (!window.confirm(`Supprimer le client ${c.nom_complet} (#${c.id}) ?`)) return;
            const r = await requeteAPI(`/clients/${c.id}`, { method: "DELETE" });
            if (!r.ok) {
                afficherMessage(`(${r.status}) ${r.erreur}`, r.status === 409 ? "warning" : "error");
                return;
            }
            afficherMessage(`Client #${c.id} supprimé.`, "success");
            await chargerClients(document.getElementById("search-client").value.trim());
        });
        grp.appendChild(btnDel);

        tdAct.appendChild(grp);
        tr.appendChild(tdAct);
        tbody.appendChild(tr);
    }
}

async function voirHistoriqueClient(idClient) {
    const res = await requeteAPI(`/clients/${idClient}`);
    if (!res.ok) {
        afficherMessage(res.erreur, "error");
        return;
    }
    const c = res.donnees;
    const bloc = document.createElement("div");
    bloc.appendChild(
        creerListeDetails([
            ["ID", String(c.id)],
            ["Rôle", c.role],
            ["Nom complet", c.nom_complet],
            ["Téléphone", c.telephone],
            ["Email", c.email],
            ["Permis", `${c.numero_permis} (${c.date_obtention_permis})`],
            ["Validité permis", c.permis_valide ? "Valide" : "Invalide / expiré"],
        ])
    );

    const h3 = document.createElement("h3");
    h3.textContent = `Locations (${c.locations.length})`;
    h3.style.margin = "14px 0 8px";
    h3.style.fontSize = "0.95rem";
    bloc.appendChild(h3);

    if (c.locations.length === 0) {
        const p = document.createElement("p");
        p.className = "hint-text";
        p.textContent = "Aucune location pour ce client.";
        bloc.appendChild(p);
    } else {
        const ul = document.createElement("ul");
        ul.style.paddingLeft = "18px";
        ul.style.fontSize = "0.88rem";
        for (const loc of c.locations) {
            const li = document.createElement("li");
            li.textContent = `${loc.reference} — ${loc.voiture.immatriculation} (${loc.date_debut} → ${loc.date_fin}) · ${formaterPrix(loc.montant_total)} · ${loc.statut}`;
            ul.appendChild(li);
        }
        bloc.appendChild(ul);
    }
    ouvrirModale(`Client ${c.nom_complet}`, bloc);
}

function initClients() {
    document.getElementById("c-date-permis").value = dateISO(-730);
    chargerClients();

    document.getElementById("btn-search-client").addEventListener("click", () => {
        cacherMessage();
        chargerClients(document.getElementById("search-client").value.trim());
    });
    document.getElementById("btn-reset-client").addEventListener("click", () => {
        document.getElementById("search-client").value = "";
        cacherMessage();
        chargerClients();
    });
    document.getElementById("form-client").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await envoyerJSON("/clients", "POST", {
            nom: document.getElementById("c-nom").value,
            prenom: document.getElementById("c-prenom").value,
            telephone: document.getElementById("c-tel").value,
            email: document.getElementById("c-email").value,
            numero_permis: document.getElementById("c-permis").value,
            date_obtention_permis: document.getElementById("c-date-permis").value,
        });
        if (!res.ok) {
            afficherMessage(`(${res.status}) ${res.erreur}`, res.status === 409 ? "warning" : "error");
            return;
        }
        afficherMessage(`Client ${res.donnees.nom_complet} enregistré (ID ${res.donnees.id}).`, "success");
        e.target.reset();
        document.getElementById("c-date-permis").value = dateISO(-730);
        await chargerClients();
    });
}

/* =====================================================================
   PAGE : EMPLOYÉS
   ===================================================================== */
async function chargerEmployes(terme = "") {
    const url = terme ? `/employes?q=${encodeURIComponent(terme)}` : "/employes";
    const res = await requeteAPI(url);
    if (!res.ok) {
        afficherMessage(res.erreur, "error");
        return;
    }

    const tbody = document.getElementById("tbody-employes");
    tbody.replaceChildren();
    if (res.donnees.length === 0) {
        ajouterLigneVide(tbody, 7, "Aucun employé trouvé.");
        return;
    }

    for (const e of res.donnees) {
        const tr = document.createElement("tr");
        tr.appendChild(creerCellule(e.id));
        tr.appendChild(creerCellule(e.matricule));
        tr.appendChild(creerCellule(e.nom_complet));
        tr.appendChild(creerCellule(e.role));
        tr.appendChild(creerCellule(e.telephone));
        tr.appendChild(creerCellule(e.email));

        const tdAct = document.createElement("td");
        const grp = document.createElement("div");
        grp.className = "btn-group";
        const btnEdit = document.createElement("button");
        btnEdit.type = "button";
        btnEdit.className = "btn btn-secondary btn-sm";
        btnEdit.textContent = "Modifier";
        btnEdit.addEventListener("click", () => {
            ouvrirModaleEdition(
                `Modifier employé ${e.matricule}`,
                [
                    { name: "nom", label: "Nom", value: e.nom },
                    { name: "prenom", label: "Prénom", value: e.prenom },
                    { name: "telephone", label: "Téléphone", value: e.telephone },
                    { name: "email", label: "Email", type: "email", value: e.email },
                    { name: "poste", label: "Poste", value: e.poste },
                ],
                async (payload) => {
                    const r = await envoyerJSON(`/employes/${encodeURIComponent(e.matricule)}`, "PUT", payload);
                    if (!r.ok) {
                        afficherMessage(`(${r.status}) ${r.erreur}`, "error");
                        return;
                    }
                    fermerModale();
                    afficherMessage(`Employé ${e.matricule} mis à jour.`, "success");
                    await chargerEmployes(document.getElementById("search-employe").value.trim());
                }
            );
        });
        grp.appendChild(btnEdit);

        const btnDel = document.createElement("button");
        btnDel.type = "button";
        btnDel.className = "btn btn-danger btn-sm";
        btnDel.textContent = "Supprimer";
        btnDel.addEventListener("click", async () => {
            if (!window.confirm(`Supprimer l'employé ${e.matricule} (${e.nom_complet}) ?`)) return;
            const r = await requeteAPI(`/employes/${encodeURIComponent(e.matricule)}`, { method: "DELETE" });
            if (!r.ok) {
                afficherMessage(`(${r.status}) ${r.erreur}`, r.status === 409 ? "warning" : "error");
                return;
            }
            afficherMessage(`Employé ${e.matricule} supprimé.`, "success");
            await chargerEmployes(document.getElementById("search-employe").value.trim());
        });
        grp.appendChild(btnDel);

        tdAct.appendChild(grp);
        tr.appendChild(tdAct);
        tbody.appendChild(tr);
    }
}

function initEmployes() {
    chargerEmployes();
    document.getElementById("btn-search-employe").addEventListener("click", () => {
        cacherMessage();
        chargerEmployes(document.getElementById("search-employe").value.trim());
    });
    document.getElementById("btn-reset-employe").addEventListener("click", () => {
        document.getElementById("search-employe").value = "";
        cacherMessage();
        chargerEmployes();
    });
    document.getElementById("form-employe").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await envoyerJSON("/employes", "POST", {
            matricule: document.getElementById("e-matricule").value,
            poste: document.getElementById("e-poste").value,
            nom: document.getElementById("e-nom").value,
            prenom: document.getElementById("e-prenom").value,
            telephone: document.getElementById("e-tel").value,
            email: document.getElementById("e-email").value,
        });
        if (!res.ok) {
            afficherMessage(`(${res.status}) ${res.erreur}`, res.status === 409 ? "warning" : "error");
            return;
        }
        afficherMessage(`Employé ${res.donnees.matricule} ajouté.`, "success");
        e.target.reset();
        await chargerEmployes();
    });
}

/* =====================================================================
   PAGE : LOCATIONS
   ===================================================================== */
let cacheVoituresLoc = [];
let cacheAssurancesLoc = [];
let cacheOptionsLoc = [];

function mettreAJourApercuLocation() {
    const apercu = document.getElementById("loc-apercu");
    const debut = document.getElementById("loc-debut").value;
    const fin = document.getElementById("loc-fin").value;
    const immat = document.getElementById("loc-voiture").value;
    const idAss = Number(document.getElementById("loc-assurance").value) || 0;

    if (!debut || !fin || !immat) {
        apercu.textContent = "Choisissez les dates pour estimer le montant.";
        return;
    }

    const msParJour = 24 * 60 * 60 * 1000;
    const nbJours = Math.round((new Date(fin) - new Date(debut)) / msParJour) + 1;
    if (nbJours <= 0) {
        apercu.textContent = "La date de fin doit être égale ou postérieure au début.";
        return;
    }

    const voiture = cacheVoituresLoc.find((v) => v.immatriculation === immat);
    if (!voiture) return;

    let total = voiture.prix_journalier * nbJours;
    const ass = cacheAssurancesLoc.find((a) => a.id_assurance === idAss);
    if (ass) total += ass.prix_journalier * nbJours;

    document.querySelectorAll(".option-checkbox:checked").forEach((cb) => {
        const opt = cacheOptionsLoc.find((o) => o.id_option === Number(cb.value));
        const qty = Number(document.getElementById(`qty-${cb.value}`).value) || 1;
        if (opt) {
            total += opt.mode_tarification === "journalier" ? opt.prix * qty * nbJours : opt.prix * qty;
        }
    });

    apercu.textContent = `Estimation : ${nbJours} jour(s) · Total estimé : ${formaterPrix(total)} (calcul définitif par Python).`;
}

function ouvrirModaleModificationLocation(loc) {
    const form = document.createElement("form");
    form.className = "form-grid";

    // Voiture
    const fVoiture = document.createElement("div");
    fVoiture.className = "field";
    const lVoiture = document.createElement("label");
    lVoiture.htmlFor = "edit-loc-voiture";
    lVoiture.textContent = "Voiture *";
    const sVoiture = document.createElement("select");
    sVoiture.id = "edit-loc-voiture";
    sVoiture.required = true;
    for (const v of cacheVoituresLoc) {
        const opt = document.createElement("option");
        opt.value = v.immatriculation;
        opt.textContent = `${v.marque} ${v.modele} (${v.immatriculation})`;
        if (v.immatriculation === loc.voiture.immatriculation) opt.selected = true;
        sVoiture.appendChild(opt);
    }
    fVoiture.appendChild(lVoiture);
    fVoiture.appendChild(sVoiture);
    form.appendChild(fVoiture);

    // Assurance obligatoire
    const fAss = document.createElement("div");
    fAss.className = "field";
    const lAss = document.createElement("label");
    lAss.htmlFor = "edit-loc-assurance";
    lAss.textContent = "Assurance *";
    const sAss = document.createElement("select");
    sAss.id = "edit-loc-assurance";
    sAss.required = true;
    const optPlaceholder = document.createElement("option");
    optPlaceholder.value = "";
    optPlaceholder.textContent = "-- Choisir une assurance --";
    optPlaceholder.disabled = true;
    if (!loc.assurance) optPlaceholder.selected = true;
    sAss.appendChild(optPlaceholder);
    for (const a of cacheAssurancesLoc) {
        const opt = document.createElement("option");
        opt.value = a.id_assurance;
        opt.textContent = `${a.nom} (+${a.prix_journalier} DH/j)`;
        if (loc.assurance && loc.assurance.id_assurance === a.id_assurance) opt.selected = true;
        sAss.appendChild(opt);
    }
    fAss.appendChild(lAss);
    fAss.appendChild(sAss);
    form.appendChild(fAss);

    form.appendChild(creerChampFormulaire({ name: "loc-debut", label: "Date de début *", type: "date", value: loc.date_debut }));
    form.appendChild(creerChampFormulaire({ name: "loc-fin", label: "Date de fin *", type: "date", value: loc.date_fin }));

    const fPaiement = document.createElement("div");
    fPaiement.className = "field";
    const lPaiement = document.createElement("label");
    lPaiement.htmlFor = "edit-loc-paiement";
    lPaiement.textContent = "Mode de paiement *";
    const sPaiement = document.createElement("select");
    sPaiement.id = "edit-loc-paiement";
    sPaiement.required = true;
    const modes = Array.from(document.getElementById("loc-paiement").options).map((o) => o.value);
    for (const m of modes) {
        const opt = document.createElement("option");
        opt.value = m;
        opt.textContent = m;
        if (m === loc.mode_paiement) opt.selected = true;
        sPaiement.appendChild(opt);
    }
    fPaiement.appendChild(lPaiement);
    fPaiement.appendChild(sPaiement);
    form.appendChild(fPaiement);

    // Options
    const fOpts = document.createElement("div");
    fOpts.className = "field field-full";
    const lOpts = document.createElement("label");
    lOpts.textContent = "Options supplémentaires";
    fOpts.appendChild(lOpts);
    const gridOpts = document.createElement("div");
    gridOpts.className = "options-grid";
    const existantes = new Map(
        (loc.lignes_options || []).map((l) => [l.id_option, l.quantite])
    );
    for (const o of cacheOptionsLoc) {
        const item = document.createElement("div");
        item.className = "option-item";
        const lbl = document.createElement("label");
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.value = o.id_option;
        cb.className = "edit-option-checkbox";
        if (existantes.has(o.id_option)) cb.checked = true;
        const txt = document.createElement("span");
        txt.textContent = `${o.nom} (${o.prix} DH ${o.mode_tarification})`;
        lbl.appendChild(cb);
        lbl.appendChild(txt);

        const qty = document.createElement("input");
        qty.type = "number";
        qty.min = "1";
        qty.value = String(existantes.get(o.id_option) || 1);
        qty.id = `edit-qty-${o.id_option}`;
        qty.className = "option-qty";

        item.appendChild(lbl);
        item.appendChild(qty);
        gridOpts.appendChild(item);
    }
    fOpts.appendChild(gridOpts);
    form.appendChild(fOpts);

    const actions = document.createElement("div");
    actions.className = "form-actions";
    const btn = document.createElement("button");
    btn.type = "submit";
    btn.className = "btn btn-primary";
    btn.textContent = "Enregistrer les modifications";
    actions.appendChild(btn);
    form.appendChild(actions);

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!sAss.value) {
            afficherMessage("Veuillez sélectionner une assurance obligatoire.", "warning");
            return;
        }
        const options = [];
        form.querySelectorAll(".edit-option-checkbox:checked").forEach((cb) => {
            options.push({
                id_option: Number(cb.value),
                quantite: Number(document.getElementById(`edit-qty-${cb.value}`).value) || 1,
            });
        });

        const r = await envoyerJSON(`/locations/${encodeURIComponent(loc.reference)}`, "PUT", {
            immatriculation: sVoiture.value,
            date_debut: document.getElementById("edit-loc-debut").value,
            date_fin: document.getElementById("edit-loc-fin").value,
            id_assurance: Number(sAss.value),
            mode_paiement: sPaiement.value,
            options,
        });
        if (!r.ok) {
            afficherMessage(`(${r.status}) ${r.erreur}`, r.status === 409 ? "warning" : "error");
            return;
        }
        fermerModale();
        afficherMessage(
            `Location ${loc.reference} modifiée — ${r.donnees.duree} jour(s), total : ${formaterPrix(r.donnees.montant_total)}.`,
            "success"
        );
        await chargerLocationsTable();
    });

    ouvrirModale(`Modifier la location ${loc.reference}`, form);
}

async function chargerLocationsTable() {
    const statut = document.getElementById("filter-statut-location").value;
    const url = statut ? `/locations?statut=${encodeURIComponent(statut)}` : "/locations";
    const res = await requeteAPI(url);
    if (!res.ok) {
        afficherMessage(res.erreur, "error");
        return;
    }

    const tbody = document.getElementById("tbody-locations");
    tbody.replaceChildren();
    if (res.donnees.length === 0) {
        ajouterLigneVide(tbody, 9, "Aucune location trouvée.");
        return;
    }

    for (const loc of res.donnees) {
        const tr = document.createElement("tr");
        tr.appendChild(creerCellule(loc.reference));
        tr.appendChild(creerCellule(loc.client.nom_complet));
        tr.appendChild(creerCellule(`${loc.voiture.marque} ${loc.voiture.modele} (${loc.voiture.immatriculation})`));
        tr.appendChild(creerCellule(loc.employe.matricule));
        tr.appendChild(creerCellule(`${loc.date_debut} → ${loc.date_fin}`));
        tr.appendChild(creerCellule(loc.duree));
        tr.appendChild(creerCellule(formaterPrix(loc.montant_total)));

        const tdS = document.createElement("td");
        tdS.appendChild(badgeStatut(loc.statut));
        tr.appendChild(tdS);

        const tdAct = document.createElement("td");
        const grp = document.createElement("div");
        grp.className = "btn-group";

        if (loc.facture) {
            const linkFact = document.createElement("a");
            linkFact.href = `/ui/factures/${encodeURIComponent(loc.reference)}`;
            linkFact.className = "btn btn-secondary btn-sm";
            linkFact.textContent = "Voir facture";
            grp.appendChild(linkFact);
        } else {
            const btnGen = document.createElement("button");
            btnGen.type = "button";
            btnGen.className = "btn btn-secondary btn-sm";
            btnGen.textContent = "Générer facture";
            btnGen.addEventListener("click", async () => {
                const r = await requeteAPI(`/locations/${encodeURIComponent(loc.reference)}/facture`, { method: "POST" });
                if (!r.ok) {
                    afficherMessage(`(${r.status}) ${r.erreur}`, "warning");
                    return;
                }
                afficherMessage(`Facture ${r.donnees.numero} générée.`, "success");
                await chargerLocationsTable();
                await afficherModaleFacture(loc.reference);
            });
            grp.appendChild(btnGen);
        }

        if (loc.statut === "ACTIVE" && !loc.facture) {
            const btnEdit = document.createElement("button");
            btnEdit.type = "button";
            btnEdit.className = "btn btn-ghost btn-sm";
            btnEdit.textContent = "Modifier";
            btnEdit.addEventListener("click", () => ouvrirModaleModificationLocation(loc));
            grp.appendChild(btnEdit);
        }

        if (loc.statut === "ACTIVE") {
            const btnAnn = document.createElement("button");
            btnAnn.type = "button";
            btnAnn.className = "btn btn-danger btn-sm";
            btnAnn.textContent = "Annuler";
            btnAnn.addEventListener("click", async () => {
                const r = await requeteAPI(`/locations/${encodeURIComponent(loc.reference)}/annuler`, { method: "POST" });
                if (!r.ok) {
                    afficherMessage(`(${r.status}) ${r.erreur}`, "warning");
                    return;
                }
                afficherMessage(`Location ${loc.reference} annulée.`, "success");
                await chargerLocationsTable();
            });
            grp.appendChild(btnAnn);
        }

        tdAct.appendChild(grp);
        tr.appendChild(tdAct);
        tbody.appendChild(tr);
    }
}

async function initLocations() {
    document.getElementById("loc-debut").value = dateISO(3);
    document.getElementById("loc-fin").value = dateISO(5);

    const [resCli, resVoi, resEmp, resAss, resOpt] = await Promise.all([
        requeteAPI("/clients"),
        requeteAPI("/voitures"),
        requeteAPI("/employes"),
        requeteAPI("/assurances"),
        requeteAPI("/options"),
    ]);

    if (resCli.ok) {
        const sel = document.getElementById("loc-client");
        sel.replaceChildren();
        for (const c of resCli.donnees) {
            const opt = document.createElement("option");
            opt.value = c.id;
            const flag = c.permis_valide ? "Permis OK" : "Permis INVALIDE";
            opt.textContent = `${c.nom_complet} (${c.numero_permis} · ${flag})`;
            sel.appendChild(opt);
        }
    }

    if (resVoi.ok) {
        cacheVoituresLoc = resVoi.donnees;
        const sel = document.getElementById("loc-voiture");
        sel.replaceChildren();
        for (const v of cacheVoituresLoc) {
            const opt = document.createElement("option");
            opt.value = v.immatriculation;
            opt.textContent = `${v.marque} ${v.modele} (${v.immatriculation} · ${v.prix_journalier} DH/j)`;
            sel.appendChild(opt);
        }
    }

    if (resEmp.ok) {
        const sel = document.getElementById("loc-employe");
        sel.replaceChildren();
        for (const e of resEmp.donnees) {
            const opt = document.createElement("option");
            opt.value = e.matricule;
            opt.textContent = `${e.matricule} — ${e.nom_complet} (${e.poste})`;
            sel.appendChild(opt);
        }
    }

    if (resAss.ok) {
        cacheAssurancesLoc = resAss.donnees;
        const sel = document.getElementById("loc-assurance");
        for (const a of cacheAssurancesLoc) {
            const opt = document.createElement("option");
            opt.value = a.id_assurance;
            opt.textContent = `${a.nom} (+${a.prix_journalier} DH/j)`;
            sel.appendChild(opt);
        }
    }

    if (resOpt.ok) {
        cacheOptionsLoc = resOpt.donnees;
        const container = document.getElementById("loc-options-container");
        container.replaceChildren();
        for (const o of cacheOptionsLoc) {
            const item = document.createElement("div");
            item.className = "option-item";
            const lbl = document.createElement("label");
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.value = o.id_option;
            cb.className = "option-checkbox";
            cb.addEventListener("change", mettreAJourApercuLocation);
            const txt = document.createElement("span");
            txt.textContent = `${o.nom} (${o.prix} DH ${o.mode_tarification})`;
            lbl.appendChild(cb);
            lbl.appendChild(txt);

            const qty = document.createElement("input");
            qty.type = "number";
            qty.min = "1";
            qty.value = "1";
            qty.id = `qty-${o.id_option}`;
            qty.className = "option-qty";
            qty.addEventListener("input", mettreAJourApercuLocation);

            item.appendChild(lbl);
            item.appendChild(qty);
            container.appendChild(item);
        }
    }

    ["loc-voiture", "loc-debut", "loc-fin", "loc-assurance"].forEach((id) => {
        document.getElementById(id).addEventListener("change", mettreAJourApercuLocation);
    });

    mettreAJourApercuLocation();
    await chargerLocationsTable();

    document.getElementById("filter-statut-location").addEventListener("change", chargerLocationsTable);
    document.getElementById("btn-refresh-locations").addEventListener("click", chargerLocationsTable);

    document.getElementById("form-location").addEventListener("submit", async (e) => {
        e.preventDefault();
        const valeurAssurance = document.getElementById("loc-assurance").value;
        if (!valeurAssurance) {
            afficherMessage("Veuillez sélectionner une assurance obligatoire avant de confirmer.", "warning");
            return;
        }
        const options = [];
        document.querySelectorAll(".option-checkbox:checked").forEach((cb) => {
            options.push({
                id_option: Number(cb.value),
                quantite: Number(document.getElementById(`qty-${cb.value}`).value) || 1,
            });
        });

        const res = await envoyerJSON("/locations", "POST", {
            id_client: Number(document.getElementById("loc-client").value),
            immatriculation: document.getElementById("loc-voiture").value,
            matricule_employe: document.getElementById("loc-employe").value,
            date_debut: document.getElementById("loc-debut").value,
            date_fin: document.getElementById("loc-fin").value,
            mode_paiement: document.getElementById("loc-paiement").value,
            id_assurance: Number(valeurAssurance),
            options,
        });
        if (!res.ok) {
            afficherMessage(`(${res.status}) ${res.erreur}`, res.status === 409 ? "warning" : "error");
            return;
        }
        afficherMessage(
            `Location ${res.donnees.reference} confirmée — ${res.donnees.duree} jour(s), total : ${formaterPrix(res.donnees.montant_total)}.`,
            "success"
        );
        await chargerLocationsTable();
    });
}

/* =====================================================================
   PAGE : ASSURANCES & OPTIONS
   ===================================================================== */
async function chargerAssurancesEtOptions() {
    const [resAss, resOpt] = await Promise.all([
        requeteAPI("/assurances"),
        requeteAPI("/options"),
    ]);

    if (resAss.ok) {
        const tbody = document.getElementById("tbody-assurances");
        tbody.replaceChildren();
        if (resAss.donnees.length === 0) {
            ajouterLigneVide(tbody, 4, "Aucune assurance enregistrée.");
        } else {
            for (const a of resAss.donnees) {
                const tr = document.createElement("tr");
                tr.appendChild(creerCellule(a.id_assurance));
                tr.appendChild(creerCellule(a.nom));
                tr.appendChild(creerCellule(formaterPrix(a.prix_journalier)));
                const tdAct = document.createElement("td");
                const grp = document.createElement("div");
                grp.className = "btn-group";
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "btn btn-secondary btn-sm";
                btn.textContent = "Modifier";
                btn.addEventListener("click", () => {
                    ouvrirModaleEdition(
                        `Modifier assurance #${a.id_assurance}`,
                        [
                            { name: "nom", label: "Nom", value: a.nom },
                            { name: "prix_journalier", label: "Prix / jour (DH)", type: "number", step: "0.01", min: 0, value: a.prix_journalier, cast: "number" },
                        ],
                        async (payload) => {
                            const r = await envoyerJSON(`/assurances/${a.id_assurance}`, "PUT", payload);
                            if (!r.ok) {
                                afficherMessage(`(${r.status}) ${r.erreur}`, "error");
                                return;
                            }
                            fermerModale();
                            afficherMessage(`Assurance #${a.id_assurance} mise à jour.`, "success");
                            await chargerAssurancesEtOptions();
                        }
                    );
                });
                grp.appendChild(btn);

                const btnDel = document.createElement("button");
                btnDel.type = "button";
                btnDel.className = "btn btn-danger btn-sm";
                btnDel.textContent = "Supprimer";
                btnDel.addEventListener("click", async () => {
                    if (!window.confirm(`Supprimer l'assurance "${a.nom}" ?`)) return;
                    const r = await requeteAPI(`/assurances/${a.id_assurance}`, { method: "DELETE" });
                    if (!r.ok) {
                        afficherMessage(`(${r.status}) ${r.erreur}`, r.status === 409 ? "warning" : "error");
                        return;
                    }
                    afficherMessage(`Assurance #${a.id_assurance} supprimée.`, "success");
                    await chargerAssurancesEtOptions();
                });
                grp.appendChild(btnDel);

                tdAct.appendChild(grp);
                tr.appendChild(tdAct);
                tbody.appendChild(tr);
            }
        }
    }

    if (resOpt.ok) {
        const tbody = document.getElementById("tbody-options");
        tbody.replaceChildren();
        if (resOpt.donnees.length === 0) {
            ajouterLigneVide(tbody, 5, "Aucune option enregistrée.");
        } else {
            for (const o of resOpt.donnees) {
                const tr = document.createElement("tr");
                tr.appendChild(creerCellule(o.id_option));
                tr.appendChild(creerCellule(o.nom));
                tr.appendChild(creerCellule(o.mode_tarification));
                tr.appendChild(creerCellule(formaterPrix(o.prix)));
                const tdAct = document.createElement("td");
                const grp = document.createElement("div");
                grp.className = "btn-group";
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "btn btn-secondary btn-sm";
                btn.textContent = "Modifier";
                btn.addEventListener("click", async () => {
                    const enums = await obtenirEnums();
                    if (!enums) return;
                    ouvrirModaleEdition(
                        `Modifier option #${o.id_option}`,
                        [
                            { name: "nom", label: "Nom", value: o.nom },
                            { name: "mode_tarification", label: "Mode de tarification", type: "select", options: enums.modes_tarification, value: o.mode_tarification },
                            { name: "prix", label: "Prix (DH)", type: "number", step: "0.01", min: 0, value: o.prix, cast: "number" },
                        ],
                        async (payload) => {
                            const r = await envoyerJSON(`/options/${o.id_option}`, "PUT", payload);
                            if (!r.ok) {
                                afficherMessage(`(${r.status}) ${r.erreur}`, "error");
                                return;
                            }
                            fermerModale();
                            afficherMessage(`Option #${o.id_option} mise à jour.`, "success");
                            await chargerAssurancesEtOptions();
                        }
                    );
                });
                grp.appendChild(btn);

                const btnDel = document.createElement("button");
                btnDel.type = "button";
                btnDel.className = "btn btn-danger btn-sm";
                btnDel.textContent = "Supprimer";
                btnDel.addEventListener("click", async () => {
                    if (!window.confirm(`Supprimer l'option "${o.nom}" ?`)) return;
                    const r = await requeteAPI(`/options/${o.id_option}`, { method: "DELETE" });
                    if (!r.ok) {
                        afficherMessage(`(${r.status}) ${r.erreur}`, r.status === 409 ? "warning" : "error");
                        return;
                    }
                    afficherMessage(`Option #${o.id_option} supprimée.`, "success");
                    await chargerAssurancesEtOptions();
                });
                grp.appendChild(btnDel);

                tdAct.appendChild(grp);
                tr.appendChild(tdAct);
                tbody.appendChild(tr);
            }
        }
    }
}

function initAssurancesOptions() {
    chargerAssurancesEtOptions();

    document.getElementById("form-assurance").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await envoyerJSON("/assurances", "POST", {
            nom: document.getElementById("a-nom").value,
            prix_journalier: Number(document.getElementById("a-prix").value),
        });
        if (!res.ok) {
            afficherMessage(`(${res.status}) ${res.erreur}`, "error");
            return;
        }
        afficherMessage(`Assurance ${res.donnees.nom} ajoutée.`, "success");
        e.target.reset();
        await chargerAssurancesEtOptions();
    });

    document.getElementById("form-option").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await envoyerJSON("/options", "POST", {
            nom: document.getElementById("o-nom").value,
            mode_tarification: document.getElementById("o-mode").value,
            prix: Number(document.getElementById("o-prix").value),
        });
        if (!res.ok) {
            afficherMessage(`(${res.status}) ${res.erreur}`, "error");
            return;
        }
        afficherMessage(`Option ${res.donnees.nom} ajoutée.`, "success");
        e.target.reset();
        await chargerAssurancesEtOptions();
    });
}

/* =====================================================================
   PAGE : RETOURS
   ===================================================================== */
async function chargerRetoursPage() {
    const [resLoc, resRet] = await Promise.all([
        requeteAPI("/locations?statut=ACTIVE"),
        requeteAPI("/retours"),
    ]);

    const sel = document.getElementById("r-location");
    sel.replaceChildren();
    if (resLoc.ok && resLoc.donnees.length > 0) {
        for (const loc of resLoc.donnees) {
            const opt = document.createElement("option");
            opt.value = loc.reference;
            opt.textContent = `${loc.reference} — ${loc.voiture.immatriculation} (${loc.client.nom_complet})`;
            sel.appendChild(opt);
        }
    } else {
        const opt = document.createElement("option");
        opt.value = "";
        opt.textContent = "Aucune location active";
        sel.appendChild(opt);
    }

    const tbody = document.getElementById("tbody-retours");
    tbody.replaceChildren();
    if (!resRet.ok || resRet.donnees.length === 0) {
        ajouterLigneVide(tbody, 5, "Aucun retour enregistré.");
        return;
    }
    for (const r of resRet.donnees) {
        const tr = document.createElement("tr");
        tr.appendChild(creerCellule(r.id_retour));
        tr.appendChild(creerCellule(r.reference_location));
        tr.appendChild(creerCellule(r.date_retour));
        tr.appendChild(creerCellule(r.etat_vehicule));
        tr.appendChild(creerCellule(r.observations || "—"));
        tbody.appendChild(tr);
    }
}

function initRetours() {
    document.getElementById("r-date").value = dateISO(0);
    chargerRetoursPage();

    document.getElementById("form-retour").addEventListener("submit", async (e) => {
        e.preventDefault();
        const ref = document.getElementById("r-location").value;
        if (!ref) {
            afficherMessage("Aucune location active sélectionnée.", "warning");
            return;
        }
        const res = await envoyerJSON(`/locations/${encodeURIComponent(ref)}/retour`, "POST", {
            date_retour: document.getElementById("r-date").value,
            etat_vehicule: document.getElementById("r-etat").value,
            observations: document.getElementById("r-obs").value,
        });
        if (!res.ok) {
            afficherMessage(`(${res.status}) ${res.erreur}`, res.status === 409 ? "warning" : "error");
            return;
        }
        afficherMessage(`Retour #${res.donnees.id_retour} enregistré pour ${ref}. Voiture libérée.`, "success");
        document.getElementById("r-obs").value = "";
        await chargerRetoursPage();
    });
}

/* =====================================================================
   PAGE : FACTURES
   ===================================================================== */
async function initFactures() {
    const res = await requeteAPI("/factures");
    if (!res.ok) {
        afficherMessage(res.erreur, "error");
        return;
    }

    const tbody = document.getElementById("tbody-factures");
    tbody.replaceChildren();
    if (res.donnees.length === 0) {
        ajouterLigneVide(tbody, 8, "Aucune facture générée.");
        return;
    }

    for (const f of res.donnees) {
        const tr = document.createElement("tr");
        tr.appendChild(creerCellule(f.numero));
        tr.appendChild(creerCellule(f.reference_location));
        tr.appendChild(creerCellule(f.date_emission));
        tr.appendChild(creerCellule(formaterPrix(f.montant_location)));
        tr.appendChild(creerCellule(formaterPrix(f.montant_assurance)));
        tr.appendChild(creerCellule(formaterPrix(f.montant_options)));
        tr.appendChild(creerCellule(formaterPrix(f.montant_total)));

        const tdBtn = document.createElement("td");
        const link = document.createElement("a");
        link.href = `/ui/factures/${encodeURIComponent(f.reference_location)}`;
        link.className = "btn btn-secondary btn-sm";
        link.textContent = "Consulter / Imprimer";
        tdBtn.appendChild(link);
        tr.appendChild(tdBtn);
        tbody.appendChild(tr);
    }
}

/* =====================================================================
   PAGE : HISTORIQUE
   ===================================================================== */
async function chargerHistorique() {
    const filtre = document.getElementById("filter-historique").value;
    const url = filtre ? `/locations?statut=${encodeURIComponent(filtre)}` : "/locations";
    const res = await requeteAPI(url);
    if (!res.ok) {
        afficherMessage(res.erreur, "error");
        return;
    }

    const tbody = document.getElementById("tbody-historique");
    tbody.replaceChildren();
    const liste = filtre ? res.donnees : res.donnees.filter((l) => l.statut !== "ACTIVE");
    if (liste.length === 0) {
        ajouterLigneVide(tbody, 9, "Aucune location archivée.");
        return;
    }

    for (const loc of liste) {
        const tr = document.createElement("tr");
        tr.appendChild(creerCellule(loc.reference));
        tr.appendChild(creerCellule(loc.client.nom_complet));
        tr.appendChild(creerCellule(loc.voiture.immatriculation));
        tr.appendChild(creerCellule(loc.employe.matricule));
        tr.appendChild(creerCellule(`${loc.date_debut} → ${loc.date_fin}`));
        tr.appendChild(creerCellule(loc.duree));
        tr.appendChild(creerCellule(formaterPrix(loc.montant_total)));
        const tdS = document.createElement("td");
        tdS.appendChild(badgeStatut(loc.statut));
        tr.appendChild(tdS);

        const tdDet = document.createElement("td");
        const grp = document.createElement("div");
        grp.className = "btn-group";
        if (loc.facture) {
            const lf = document.createElement("a");
            lf.href = `/ui/factures/${encodeURIComponent(loc.reference)}`;
            lf.className = "btn btn-secondary btn-sm";
            lf.textContent = "Facture";
            grp.appendChild(lf);
        }
        if (loc.retour) {
            const br = document.createElement("button");
            br.type = "button";
            br.className = "btn btn-ghost btn-sm";
            br.textContent = "Retour";
            br.addEventListener("click", () => {
                ouvrirModale(
                    `Retour #${loc.retour.id_retour}`,
                    creerListeDetails([
                        ["Location", loc.reference],
                        ["Date de retour", loc.retour.date_retour],
                        ["État véhicule", loc.retour.etat_vehicule],
                        ["Observations", loc.retour.observations || "Aucune"],
                    ])
                );
            });
            grp.appendChild(br);
        }
        tdDet.appendChild(grp);
        tr.appendChild(tdDet);
        tbody.appendChild(tr);
    }
}

function initHistorique() {
    chargerHistorique();
    document.getElementById("filter-historique").addEventListener("change", chargerHistorique);
}

/* ---------- Démarrage selon la page active ---------- */
const page = document.body.dataset.page;
if (page === "dashboard") initDashboard();
else if (page === "voitures") initVoitures();
else if (page === "clients") initClients();
else if (page === "employes") initEmployes();
else if (page === "locations") initLocations();
else if (page === "assurances_options") initAssurancesOptions();
else if (page === "retours") initRetours();
else if (page === "factures") initFactures();
else if (page === "historique") initHistorique();
