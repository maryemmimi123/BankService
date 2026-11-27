/*
  Communication avec l'API FastAPI (backend).
  Ce fichier ne contient aucune regle metier : il envoie des requetes et
  renvoie les reponses. Les regles (solde, virement atomique...) sont dans le backend.

  Contrat de l'API (a respecter cote backend) :
    GET    /clients                          -> [{id, nom, prenom, email}]
    POST   /clients                          corps {nom, prenom, email}
    PUT    /clients/{id}                     corps {nom, prenom, email}
    GET    /comptes                          -> [{id, client_id, type, solde, decouvert_autorise?, taux_interet?}]
                                                (decouvert_autorise : comptes courants ; taux_interet en % : comptes epargne)
    POST   /comptes                          corps {client_id, type}   (type: "courant" | "epargne")
    POST   /comptes/{id}/depot               corps {montant}           -> compte mis a jour
    POST   /comptes/{id}/retrait             corps {montant}           -> compte mis a jour
    POST   /virements                        corps {source_id, destination_id, montant}
    GET    /comptes/{id}/operations?type=&date_debut=&date_fin=
                                             -> [{id, compte_id, type, montant, date, compte_source, compte_destination}]
    GET    /comptes/{id}/statistiques?date_debut=&date_fin=
                                             -> {total_depots, total_retraits, nombre_operations, frais_simules}
  Les dates sont au format AAAA-MM-JJ ; les parametres sont tous facultatifs.
  En cas d'erreur : statut 4xx avec {"detail": "message lisible"} (format FastAPI).
*/

const CONFIG = {
  API_URL: 'http://127.0.0.1:8000', // adresse du backend FastAPI (uvicorn)
};

function messageErreur(donnees, statut) {
  const detail = donnees && donnees.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length) return detail.map((e) => e.msg).join(' ; ');
  return `Erreur du serveur (${statut}).`;
}

async function appelerApi(chemin, { methode = 'GET', corps } = {}) {
  let reponse;
  try {
    reponse = await fetch(`${CONFIG.API_URL}${chemin}`, {
      method: methode,
      headers: corps ? { 'Content-Type': 'application/json' } : undefined,
      body: corps ? JSON.stringify(corps) : undefined,
    });
  } catch (erreurReseau) {
    throw new Error("Impossible de joindre le serveur. Vérifiez que l'API est lancée.");
  }

  let donnees = null;
  try {
    donnees = await reponse.json();
  } catch (_) {
    donnees = null;
  }

  if (!reponse.ok) throw new Error(messageErreur(donnees, reponse.status));
  return donnees;
}

// Construit la partie "?type=...&date_debut=...&date_fin=..." de l'adresse.
function chaineRequete(filtres = {}) {
  const parametres = new URLSearchParams();
  if (filtres.type) parametres.set('type', filtres.type);
  if (filtres.dateDebut) parametres.set('date_debut', filtres.dateDebut);
  if (filtres.dateFin) parametres.set('date_fin', filtres.dateFin);
  const texte = parametres.toString();
  return texte ? `?${texte}` : '';
}

const ApiHttp = {
  listerClients: () => appelerApi('/clients'),
  creerClient: (donnees) => appelerApi('/clients', { methode: 'POST', corps: donnees }),
  modifierClient: (id, donnees) => appelerApi(`/clients/${id}`, { methode: 'PUT', corps: donnees }),

  listerComptes: () => appelerApi('/comptes'),
  creerCompte: (clientId, type) =>
    appelerApi('/comptes', { methode: 'POST', corps: { client_id: clientId, type } }),

  deposer: (compteId, montant) =>
    appelerApi(`/comptes/${compteId}/depot`, { methode: 'POST', corps: { montant } }),
  retirer: (compteId, montant) =>
    appelerApi(`/comptes/${compteId}/retrait`, { methode: 'POST', corps: { montant } }),
  virer: (sourceId, destinationId, montant) =>
    appelerApi('/virements', {
      methode: 'POST',
      corps: { source_id: sourceId, destination_id: destinationId, montant },
    }),

  listerOperations: (compteId, filtres) =>
    appelerApi(`/comptes/${compteId}/operations${chaineRequete(filtres)}`),
  statistiques: (compteId, filtres = {}) =>
    appelerApi(`/comptes/${compteId}/statistiques${chaineRequete({ dateDebut: filtres.dateDebut, dateFin: filtres.dateFin })}`),
};
