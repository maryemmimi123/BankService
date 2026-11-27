/*
  Logique de la page BankServices.

  Deux paradigmes sont illustres ici :

  1) DECLARATIF (partie E) : l'affichage est DECRIT par des fonctions de rendu pures
     ("vue...") qui transforment l'etat en HTML. On ne dit jamais "ajoute cette ligne",
     on decrit ce que la page doit montrer pour un etat donne : interface = f(etat).

  2) EVENEMENTIEL (partie F) : le programme n'avance pas ligne par ligne ; il attend des
     evenements de l'utilisateur (click, submit, input, change) et reagit par une fonction.

  Aucune regle metier ici : le backend decide (solde suffisant, montant positif, virement atomique).
*/

const Api = ApiHttp;

/* ====================================================================
   1. ETAT UNIQUE DE L'APPLICATION
   ==================================================================== */
const etat = {
  vue: 'clients',
  clients: [],
  comptes: [],
  operations: [],
  stats: null,
  recherche: '',
  ficheClientId: null,
  compteHistorique: '',
  filtreType: '',
  dateDebut: '',
  dateFin: '',
};

function majEtat(modifications) {
  Object.assign(etat, modifications);
  rendre();
}

/* ====================================================================
   2. OUTILS
   ==================================================================== */
const $ = (selecteur, racine = document) => racine.querySelector(selecteur);
const $$ = (selecteur, racine = document) => [...racine.querySelectorAll(selecteur)];

// Protege contre l'injection de HTML : toute donnee affichee passe par esc().
const esc = (valeur) =>
  String(valeur ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const formatMontant = (n) =>
  `${new Intl.NumberFormat('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(n))} DA`;

const formatDate = (iso) => new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' });

const LIBELLE_COMPTE = { courant: 'Courant', epargne: 'Épargne' };
const LIBELLE_OPERATION = { depot: 'Dépôt', retrait: 'Retrait', virement: 'Virement' };

const memeId = (a, b) => String(a) === String(b);
const clientParId = (id) => etat.clients.find((c) => memeId(c.id, id));
const compteParId = (id) => etat.comptes.find((c) => memeId(c.id, id));
const comptesDuClient = (id) => etat.comptes.filter((c) => memeId(c.client_id, id));

function nomTitulaire(compte) {
  const client = clientParId(compte.client_id);
  return client ? `${client.prenom} ${client.nom}` : `Client n°${compte.client_id}`;
}
const libelleCompte = (compte) =>
  `n°${compte.id} · ${nomTitulaire(compte)} · ${LIBELLE_COMPTE[compte.type] ?? compte.type} · ${formatMontant(compte.solde)}`;

/* ====================================================================
   3. FONCTIONS DE RENDU DECLARATIVES (etat -> HTML)
   ==================================================================== */
function vueTableauClients(e) {
  const recherche = e.recherche.trim().toLowerCase();
  const visibles = e.clients.filter((c) => `${c.nom} ${c.prenom} ${c.email}`.toLowerCase().includes(recherche));

  if (!visibles.length) return '<p class="vide">Aucun client trouvé.</p>';

  const lignes = visibles
    .map(
      (c) => `
      <tr>
        <td>${esc(c.id)}</td>
        <td>${esc(c.nom)}</td>
        <td>${esc(c.prenom)}</td>
        <td>${esc(c.email)}</td>
        <td>${comptesDuClient(c.id).length}</td>
        <td class="actions">
          <button type="button" class="bouton bouton--petit" data-action="fiche" data-id="${esc(c.id)}">Fiche</button>
          <button type="button" class="bouton bouton--petit" data-action="modifier" data-id="${esc(c.id)}">Modifier</button>
        </td>
      </tr>`
    )
    .join('');

  return `
    <table>
      <thead><tr><th>N°</th><th>Nom</th><th>Prénom</th><th>E-mail</th><th>Comptes</th><th></th></tr></thead>
      <tbody>${lignes}</tbody>
    </table>`;
}

function vueFicheClient(e) {
  const client = e.ficheClientId ? clientParId(e.ficheClientId) : null;
  if (!client) return '';
  const comptes = comptesDuClient(client.id);
  const total = comptes.reduce((somme, c) => somme + Number(c.solde), 0);

  const liste = comptes.length
    ? `<ul class="fiche__liste">${comptes
        .map((c) => `<li>Compte n°${esc(c.id)} (${esc(LIBELLE_COMPTE[c.type] ?? c.type)}) : ${formatMontant(c.solde)}</li>`)
        .join('')}</ul>`
    : '<p class="vide">Ce client n\'a pas encore de compte.</p>';

  return `
    <article class="carte">
      <h3 class="carte__titre">Fiche de ${esc(client.prenom)} ${esc(client.nom)}</h3>
      <p>E-mail : ${esc(client.email)}<br>Nombre de comptes : ${comptes.length} · Solde total : <strong>${formatMontant(total)}</strong></p>
      ${liste}
      <div class="formulaire__actions">
        <button type="button" class="bouton bouton--petit" data-action="fermer-fiche">Fermer</button>
      </div>
    </article>`;
}

function vueTableauComptes(e) {
  if (!e.comptes.length) return '<p class="vide">Aucun compte pour le moment.</p>';

  const lignes = e.comptes
    .map(
      (c) => `
      <tr>
        <td>${esc(c.id)}</td>
        <td>${esc(nomTitulaire(c))}</td>
        <td><span class="badge ${c.type === 'epargne' ? 'badge--epargne' : ''}">${esc(LIBELLE_COMPTE[c.type] ?? c.type)}</span></td>
        <td class="montant ${Number(c.solde) < 0 ? 'negatif' : ''}">${formatMontant(c.solde)}</td>
        <td><button type="button" class="bouton bouton--petit" data-action="historique" data-id="${esc(c.id)}">Historique</button></td>
      </tr>`
    )
    .join('');

  return `
    <table>
      <thead><tr><th>N°</th><th>Titulaire</th><th>Type</th><th class="montant">Solde</th><th></th></tr></thead>
      <tbody>${lignes}</tbody>
    </table>`;
}

const vueOptionsComptes = (e) =>
  '<option value="" disabled selected>Choisir un compte…</option>' +
  e.comptes.map((c) => `<option value="${esc(c.id)}">${esc(libelleCompte(c))}</option>`).join('');

const vueOptionsClients = (e) =>
  '<option value="" disabled selected>Choisir un client…</option>' +
  e.clients.map((c) => `<option value="${esc(c.id)}">${esc(c.prenom)} ${esc(c.nom)}</option>`).join('');

function vueTableauOperations(e) {
  if (!e.compteHistorique) return '<p class="vide">Choisissez un compte pour consulter son historique.</p>';
  if (!e.operations.length) return '<p class="vide">Aucune opération pour ce filtre.</p>';

  const lignes = [...e.operations]
    .sort((a, b) => new Date(b.date) - new Date(a.date))
    .map((op) => {
      const sortant =
        op.type === 'retrait' || (op.type === 'virement' && memeId(op.compte_source, e.compteHistorique));
      const detail = op.type === 'virement' ? `Compte n°${esc(op.compte_source)} → compte n°${esc(op.compte_destination)}` : '';
      return `
        <tr>
          <td>${esc(formatDate(op.date))}</td>
          <td>${esc(LIBELLE_OPERATION[op.type] ?? op.type)}</td>
          <td class="montant ${sortant ? 'negatif' : 'positif'}">${sortant ? '−' : '+'} ${formatMontant(op.montant)}</td>
          <td>${detail}</td>
        </tr>`;
    })
    .join('');

  return `
    <table>
      <thead><tr><th>Date</th><th>Type</th><th class="montant">Montant</th><th>Détail</th></tr></thead>
      <tbody>${lignes}</tbody>
    </table>`;
}

function vueStatistiques(e) {
  if (!e.compteHistorique || !e.stats) return '';
  const cartes = [
    ['Total des dépôts', formatMontant(e.stats.total_depots)],
    ['Total des retraits', formatMontant(e.stats.total_retraits)],
    ['Nombre d\'opérations', String(e.stats.nombre_operations)],
    ['Frais bancaires simulés', formatMontant(e.stats.frais_simules)],
  ];
  return cartes
    .map(([libelle, valeur]) => `<div class="stat"><span class="stat__valeur">${esc(valeur)}</span><span class="stat__libelle">${esc(libelle)}</span></div>`)
    .join('');
}

// Informations du compte consulte (type, titulaire, solde, decouvert ou taux d'interet).
function vueInfoCompte(e) {
  const compte = e.compteHistorique ? compteParId(e.compteHistorique) : null;
  if (!compte) return '';
  const infos = [
    ['Titulaire', nomTitulaire(compte)],
    ['Type de compte', LIBELLE_COMPTE[compte.type] ?? compte.type],
    ['Solde', formatMontant(compte.solde)],
  ];
  if (compte.decouvert_autorise != null) infos.push(['Découvert autorisé', formatMontant(compte.decouvert_autorise)]);
  if (compte.taux_interet != null) infos.push(["Taux d'intérêt", `${compte.taux_interet} %`]);
  return `<div class="info-compte">${infos
    .map(([libelle, valeur]) => `<div class="info"><span class="info__libelle">${esc(libelle)}</span><span class="info__valeur">${esc(valeur)}</span></div>`)
    .join('')}</div>`;
}

// Petit graphique en barres : depots contre retraits (largeur proportionnelle au plus grand total).
function vueGraphique(e) {
  if (!e.compteHistorique || !e.stats) return '';
  const depots = Number(e.stats.total_depots) || 0;
  const retraits = Number(e.stats.total_retraits) || 0;
  const maximum = Math.max(depots, retraits, 1);
  const barre = (libelle, valeur, classe) => `
    <div class="barre">
      <span class="barre__libelle">${libelle}</span>
      <div class="barre__piste"><div class="barre__remplissage ${classe}" style="width:${((valeur / maximum) * 100).toFixed(1)}%"></div></div>
      <span class="barre__valeur">${formatMontant(valeur)}</span>
    </div>`;
  return `
    <div class="graphique" role="img" aria-label="Comparaison des dépôts et des retraits">
      <h4 class="graphique__titre">Dépôts et retraits</h4>
      ${barre('Dépôts', depots, 'barre__remplissage--depot')}
      ${barre('Retraits', retraits, 'barre__remplissage--retrait')}
    </div>`;
}

/* ====================================================================
   4. APPLICATION DU RENDU AU DOM
   ==================================================================== */
// Remplace les options d'un <select> en conservant la valeur choisie si elle existe encore.
function remplirSelect(selecteur, html) {
  const select = $(selecteur);
  const valeur = select.value;
  select.innerHTML = html;
  if ([...select.options].some((o) => o.value === valeur)) select.value = valeur;
}

function rendre() {
  $$('.vue').forEach((section) => { section.hidden = section.id !== `vue-${etat.vue}`; });
  $$('.nav__bouton').forEach((bouton) => {
    const actif = bouton.dataset.vue === etat.vue;
    bouton.classList.toggle('actif', actif);
    bouton.setAttribute('aria-current', actif ? 'page' : 'false');
  });

  $('#tableau-clients').innerHTML = vueTableauClients(etat);
  $('#fiche-client').innerHTML = vueFicheClient(etat);
  $('#tableau-comptes').innerHTML = vueTableauComptes(etat);
  $('#tableau-operations').innerHTML = vueTableauOperations(etat);
  $('#info-compte').innerHTML = vueInfoCompte(etat);
  $('#statistiques').innerHTML = vueStatistiques(etat);
  $('#graphique-stats').innerHTML = vueGraphique(etat);

  remplirSelect('#select-client-compte', vueOptionsClients(etat));
  ['#select-compte-operation', '#select-source', '#select-destination', '#select-compte-historique'].forEach((s) =>
    remplirSelect(s, vueOptionsComptes(etat))
  );

  // Solde du compte choisi : se met a jour apres chaque operation.
  const compte = compteParId($('#select-compte-operation').value);
  const disponible = compte && compte.decouvert_autorise != null
    ? ` · Disponible pour retrait : ${formatMontant(Number(compte.solde) + Number(compte.decouvert_autorise))}`
    : '';
  $('#solde-selectionne').textContent = compte
    ? `Solde actuel : ${formatMontant(compte.solde)}${disponible}`
    : 'Choisissez un compte pour voir son solde.';
}

/* ====================================================================
   5. MESSAGES DE RETOUR (operation reussie ou refusee)
   ==================================================================== */
let minuterieMessage;
function afficherMessage(texte, genre = 'succes') {
  const zone = $('#message');
  zone.textContent = texte;
  zone.className = `message message--${genre}`;
  zone.hidden = false;
  clearTimeout(minuterieMessage);
  minuterieMessage = setTimeout(() => { zone.hidden = true; }, 6000);
}

// Desactive les boutons pendant l'appel au serveur (evite le double clic).
async function avecVerrou(conteneur, tache) {
  const boutons = $$('button', conteneur);
  boutons.forEach((b) => { b.disabled = true; });
  try {
    await tache();
  } finally {
    boutons.forEach((b) => { b.disabled = false; });
  }
}

/* ====================================================================
   6. CHARGEMENT DES DONNEES
   ==================================================================== */
async function chargerHistorique() {
  if (!etat.compteHistorique) {
    majEtat({ operations: [], stats: null });
    return;
  }
  try {
    const filtres = { type: etat.filtreType, dateDebut: etat.dateDebut, dateFin: etat.dateFin };
    const [operations, stats] = await Promise.all([
      Api.listerOperations(etat.compteHistorique, filtres),
      Api.statistiques(etat.compteHistorique, filtres),
    ]);
    majEtat({ operations, stats });
  } catch (erreur) {
    afficherMessage(erreur.message, 'erreur');
  }
}

async function rafraichir() {
  const [clients, comptes] = await Promise.all([Api.listerClients(), Api.listerComptes()]);
  Object.assign(etat, { clients, comptes });
  await chargerHistorique(); // re-affiche aussi tout le reste
}

/* ====================================================================
   7. GESTIONNAIRES D'EVENEMENTS (partie F)
   ==================================================================== */

/* --- Clients : ajout et modification --- */
function quitterEdition() {
  const form = $('#form-client');
  form.reset();
  form.elements.identifiant.value = '';
  $('#titre-form-client').textContent = 'Ajouter un client';
  $('#bouton-client').textContent = 'Ajouter';
  $('#annuler-edition').hidden = true;
}

function demarrerEdition(id) {
  const client = clientParId(id);
  if (!client) return;
  const form = $('#form-client');
  form.elements.identifiant.value = client.id;
  form.elements.nom.value = client.nom;
  form.elements.prenom.value = client.prenom;
  form.elements.email.value = client.email;
  $('#titre-form-client').textContent = `Modifier le client n°${client.id}`;
  $('#bouton-client').textContent = 'Enregistrer';
  $('#annuler-edition').hidden = false;
  form.elements.nom.focus();
}

async function soumettreClient(evenement) {
  evenement.preventDefault();
  const form = evenement.currentTarget;
  const champs = form.elements;
  const donnees = { nom: champs.nom.value.trim(), prenom: champs.prenom.value.trim(), email: champs.email.value.trim() };
  const id = champs.identifiant.value;

  await avecVerrou(form, async () => {
    try {
      if (id) {
        await Api.modifierClient(id, donnees);
        afficherMessage('Informations du client mises à jour.');
      } else {
        await Api.creerClient(donnees);
        afficherMessage('Client ajouté avec succès.');
      }
      quitterEdition();
      await rafraichir();
    } catch (erreur) {
      afficherMessage(erreur.message, 'erreur');
    }
  });
}

/* --- Comptes : creation --- */
async function soumettreCompte(evenement) {
  evenement.preventDefault();
  const form = evenement.currentTarget;
  await avecVerrou(form, async () => {
    try {
      await Api.creerCompte(form.elements.client.value, form.elements.type.value);
      afficherMessage('Compte créé et associé au client.');
      await rafraichir();
    } catch (erreur) {
      afficherMessage(erreur.message, 'erreur');
    }
  });
}

/* --- Depot / retrait : clic sur "Deposer" ou "Retirer" --- */
async function executerOperation(type) {
  const form = $('#form-operation');
  const compteId = form.elements.compte.value;
  const montant = Number(form.elements.montant.value);

  if (!compteId) return afficherMessage('Choisissez un compte.', 'erreur');
  if (!(montant > 0)) return afficherMessage('Le montant doit être strictement positif.', 'erreur');

  return avecVerrou(form, async () => {
    try {
      const compte = type === 'depot' ? await Api.deposer(compteId, montant) : await Api.retirer(compteId, montant);
      const verbe = type === 'depot' ? 'Dépôt' : 'Retrait';
      afficherMessage(`${verbe} de ${formatMontant(montant)} effectué. Nouveau solde : ${formatMontant(compte.solde)}.`);
      form.elements.montant.value = '';
      await rafraichir(); // le solde affiche est actualise
    } catch (erreur) {
      afficherMessage(erreur.message, 'erreur');
    }
  });
}

/* --- Virement : soumission du formulaire --- */
async function soumettreVirement(evenement) {
  evenement.preventDefault();
  const form = evenement.currentTarget;
  const { source, destination, montant } = form.elements;
  const valeur = Number(montant.value);

  if (!source.value || !destination.value) return afficherMessage('Choisissez le compte source et le compte destinataire.', 'erreur');
  if (memeId(source.value, destination.value)) return afficherMessage('Les deux comptes doivent être distincts.', 'erreur');
  if (!(valeur > 0)) return afficherMessage('Le montant doit être strictement positif.', 'erreur');

  return avecVerrou(form, async () => {
    try {
      await Api.virer(source.value, destination.value, valeur);
      afficherMessage(`Virement de ${formatMontant(valeur)} effectué.`);
      montant.value = '';
      await rafraichir();
    } catch (erreur) {
      afficherMessage(erreur.message, 'erreur');
    }
  });
}

/* --- Boutons des tableaux (delegation d'evenements : un seul ecouteur pour tous) --- */
const actionsTableaux = {
  fiche: (id) => majEtat({ ficheClientId: id }),
  'fermer-fiche': () => majEtat({ ficheClientId: null }),
  modifier: (id) => demarrerEdition(id),
  historique: (id) => {
    majEtat({ vue: 'historique' });
    $('#select-compte-historique').value = id;
    etat.compteHistorique = id;
    chargerHistorique();
  },
};

// Filtre par periode : refuse une date de debut posterieure a la date de fin.
function appliquerFiltreDates(modifications) {
  const prochain = { ...etat, ...modifications };
  if (prochain.dateDebut && prochain.dateFin && prochain.dateDebut > prochain.dateFin) {
    afficherMessage('La date de début doit précéder la date de fin.', 'erreur');
    $('#filtre-date-debut').value = etat.dateDebut;
    $('#filtre-date-fin').value = etat.dateFin;
    return;
  }
  Object.assign(etat, modifications);
  chargerHistorique();
}

function brancherEvenements() {
  // Navigation
  $('.nav').addEventListener('click', (e) => {
    const bouton = e.target.closest('[data-vue]');
    if (bouton) majEtat({ vue: bouton.dataset.vue });
  });

  // Recherche d'un client : reagit a chaque frappe
  $('#recherche-client').addEventListener('input', (e) => majEtat({ recherche: e.target.value }));

  // Formulaires
  $('#form-client').addEventListener('submit', soumettreClient);
  $('#annuler-edition').addEventListener('click', quitterEdition);
  $('#form-compte').addEventListener('submit', soumettreCompte);
  $('#form-virement').addEventListener('submit', soumettreVirement);

  // Depot / retrait : clic sur les boutons (la touche Entree ne recharge pas la page)
  $('#form-operation').addEventListener('submit', (e) => e.preventDefault());
  $('#bouton-deposer').addEventListener('click', () => executerOperation('depot'));
  $('#bouton-retirer').addEventListener('click', () => executerOperation('retrait'));
  $('#select-compte-operation').addEventListener('change', rendre);

  // Historique : filtrage par compte et par type
  $('#select-compte-historique').addEventListener('change', (e) => {
    etat.compteHistorique = e.target.value;
    chargerHistorique();
  });
  $('#filtre-type').addEventListener('change', (e) => {
    etat.filtreType = e.target.value;
    chargerHistorique();
  });
  $('#filtre-date-debut').addEventListener('change', (e) => appliquerFiltreDates({ dateDebut: e.target.value }));
  $('#filtre-date-fin').addEventListener('change', (e) => appliquerFiltreDates({ dateFin: e.target.value }));
  $('#reinitialiser-filtres').addEventListener('click', () => {
    Object.assign(etat, { filtreType: '', dateDebut: '', dateFin: '' });
    $('#filtre-type').value = '';
    $('#filtre-date-debut').value = '';
    $('#filtre-date-fin').value = '';
    chargerHistorique();
  });

  // Boutons generes dans les tableaux
  document.addEventListener('click', (e) => {
    const bouton = e.target.closest('[data-action]');
    if (bouton) actionsTableaux[bouton.dataset.action]?.(bouton.dataset.id);
  });
}

/* ====================================================================
   8. DEMARRAGE
   ==================================================================== */
async function demarrer() {
  brancherEvenements();
  rendre();
  try {
    await rafraichir();
  } catch (erreur) {
    afficherMessage(erreur.message, 'erreur');
  }
}

document.addEventListener('DOMContentLoaded', demarrer);
