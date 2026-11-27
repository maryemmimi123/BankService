---
title: "BankServices — Conception et réalisation d'une application Web de gestion des services bancaires"
subtitle: "Module Génie Logiciel – Paradigmes de programmation"
author: "Groupe : à compléter (noms des membres)"
date: "Remise : 28/11/2026"
---

# 1. Présentation de l'application

**BankServices** est un simulateur bancaire pédagogique (toutes les données sont fictives). Il permet de gérer des **clients**, des **comptes** (courant ou épargne), des **opérations** (dépôt, retrait, virement) et de consulter l'**historique** et des **statistiques**. L'objectif du TP n'est pas seulement de produire une application qui fonctionne, mais de montrer **six paradigmes de programmation** utilisés chacun là où il est le plus adapté.

| Module | Fonctionnalités |
|---|---|
| Clients | ajouter, modifier, rechercher, consulter la fiche (nombre de comptes, solde total) |
| Comptes | créer un compte courant (découvert autorisé 20 000 DA) ou épargne (taux 2,5 %), afficher les soldes |
| Opérations | dépôt, retrait (règle propre à chaque type de compte), virement atomique |
| Consultation | historique filtrable par type et par période, statistiques (total des dépôts et retraits, nombre d'opérations, frais simulés de 1 %) |

Données fictives : 4 clients, 5 comptes et 10 opérations (fichier `03_backend/sql/02_donnees_fictives.sql`).

# 2. Analyse et conception

![Diagramme de classes](captures/diagramme_classes.png){width=85%}

Le diagramme comprend les six classes demandées. `CompteBancaire` est une classe **abstraite** dont héritent `CompteCourant` et `CompteEpargne`.

| Classe | Rôle |
|---|---|
| `Banque` | coordonne clients, comptes et opérations ; le virement y est atomique |
| `Client` | identité du client, possède un ou plusieurs comptes |
| `CompteBancaire` | classe mère : solde encapsulé, `deposer()`, `retirer()`, `verifier_retrait()` abstraite |
| `CompteCourant` | accepte un solde négatif jusqu'au découvert autorisé |
| `CompteEpargne` | refuse tout solde négatif |
| `Transaction` | ligne de l'historique (type, montant, date, comptes source et destination) |

**Règles métier** : montant strictement positif avec au plus deux décimales ; retrait refusé si le solde disponible est insuffisant ; virement vers le même compte interdit ; un virement débite et crédite **ou ne fait rien** (atomicité) ; chaque opération est enregistrée dans l'historique.

# 3. Choix techniques

![Architecture](captures/architecture.png){width=95%}

| Composant | Technologie | Justification |
|---|---|---|
| Interface Web | HTML, CSS, JavaScript natif | aucune installation, paradigmes déclaratif et événementiel visibles directement |
| Backend | Python / FastAPI | syntaxe claire, validation automatique, documentation interactive `/docs` |
| Base de données | SQLite | vraie base relationnelle SQL dans un simple fichier : aucune installation ni compte, contraintes et transactions |
| Tests | Pytest | tests simples, rapides, indépendants de la base grâce à un dépôt en mémoire |
| Versionnement | Git / GitHub | historique du travail du groupe |

La page web ne parle **jamais** directement à la base : seul le backend lit et écrit le fichier `bankservices.db`, créé automatiquement au premier lancement à partir de `sql/01_schema.sql` (tables) et `sql/02_donnees_fictives.sql` (données fictives). Les montants sont stockés en centimes (entiers) pour éviter les erreurs d'arrondi.

# 4. Tableau des paradigmes (obligatoire)

| Paradigme | Fonctionnalité réalisée | Fichier / classe / fonction | Justification |
|---|---|---|---|
| Impératif | Solde de départ, test du retrait (conditions), totaux par boucle | `03_backend/app/partie_a_imperatif.py` | Suite d'instructions qui modifient directement des variables : idéal pour un calcul court et linéaire |
| Procédural | Calcul de solde, vérification de montant, dépôt, retrait, totaux | `03_backend/app/partie_b_procedural.py` : `calculerSolde`, `verifierMontant`, `effectuerDepot`, `effectuerRetrait`, `calculerTotalOperations` | Le problème est découpé en fonctions réutilisables avec paramètres et valeur de retour |
| Orienté objet | Clients, comptes, transactions, banque, règles de retrait par type de compte | `03_backend/app/models.py` : `Banque`, `Client`, `CompteBancaire`, `CompteCourant`, `CompteEpargne`, `Transaction` ; `services.py` | Les entités bancaires regroupent données et comportement : encapsulation du solde, héritage, polymorphisme de `verifier_retrait()` |
| Fonctionnel | Filtrer, transformer, cumuler les opérations ; frais simulés | `03_backend/app/stats.py` : `filtrer_par_type`, `vers_affichage` (map), `somme_montants` (reduce), `calculer_frais` | Fonctions pures sans effet de bord : résultats prévisibles et faciles à tester ; les données d'entrée ne sont jamais modifiées |
| Déclaratif | Affichage des tableaux, fiches, statistiques ; requêtes de sélection et d'agrégation | `02_frontend/index.html`, `02_frontend/js/app.js` (fonctions `vue…`), requêtes SQL de `03_backend/app/database.py` (`transactions`, `resume`) et `03_backend/sql/01_schema.sql` | On décrit **ce qu'on veut obtenir** (interface = fonction de l'état ; `SELECT … GROUP BY`) et non les étapes pour l'obtenir |
| Événementiel | Clics, soumission de formulaires, saisie de recherche, changement de filtre | `02_frontend/js/app.js` : section « gestionnaires d'événements » (`click`, `submit`, `input`, `change`) | L'application réagit aux actions de l'utilisateur au lieu de suivre un déroulement fixe |

## Détail des parties

**A — Impératif.** Le programme part d'un solde de 50 000 DA, teste le retrait de 12 000 DA avec des conditions (`if / elif / else`) puis parcourt l'historique avec une boucle `for` pour calculer les totaux. Résultat : solde 38 000,00 DA.

**B — Procédural.** Chaque calcul est une fonction avec des paramètres et un résultat (`effectuerRetrait(solde, montant, decouvert)` renvoie le nouveau solde et un message). La même logique est donc réutilisée sans copier-coller.

**C — Orienté objet.**

- *Encapsulation* : le solde est un attribut protégé `_solde`, lisible par la propriété `solde` mais modifiable uniquement par `deposer()`, `retirer()` ou un virement. Un test vérifie que `compte.solde = 999` est refusé.
- *Héritage* : `CompteCourant` et `CompteEpargne` réutilisent `deposer()` et `retirer()` de `CompteBancaire`.
- *Polymorphisme* : `retirer()` appelle `verifier_retrait()`, redéfinie dans chaque classe fille. Le code appelant écrit `compte.retirer(montant)` sans connaître le type du compte.
- Les montants sont des `Decimal` (jamais des `float`) pour éviter les erreurs d'arrondi.

**D — Fonctionnel.** `stats.py` ne contient que des fonctions pures : `filter` sélectionne les opérations d'un type ou d'une période, `map` les transforme en données d'affichage, `reduce` additionne les montants, `calculer_frais` donne 1 % d'un retrait. Aucune liste reçue n'est modifiée (testé).

**E — Déclaratif.** Côté page, chaque fonction `vue…(état)` renvoie le HTML correspondant à un état : on ne manipule pas la page élément par élément, on décrit le résultat attendu. Côté base, les requêtes `SELECT … WHERE` et `SELECT … GROUP BY` de `database.py` expriment la sélection et l'agrégation en SQL. L'API expose les statistiques calculées de deux façons (`/statistiques` en Python fonctionnel, `/statistiques/sql` en SQL) ; un test vérifie que les deux donnent le même résultat.

**F — Événementiel.** Le fichier `app.js` associe des gestionnaires aux événements : `submit` des formulaires, `click` des boutons Déposer, Retirer, Modifier et Historique (délégation d'événements sur les tableaux), `input` de la recherche de clients, `change` des filtres de l'historique.

# 5. Captures d'écran

![Gestion des clients : ajout d'un client et liste](captures/01_clients.png){width=90%}

![Erreur de saisie : adresse e-mail déjà utilisée](captures/02_client_erreur_email.png){width=90%}

![Comptes et opérations](captures/03_comptes.png){width=90%}

![Retrait refusé sur un compte épargne (règle propre au type de compte)](captures/04_retrait_refuse_epargne.png){width=90%}

![Dépôt accepté](captures/05_depot_ok.png){width=90%}

![Virement refusé : solde insuffisant sur le compte source](captures/07_virement_refuse.png){width=90%}

![Virement accepté](captures/08_virement_ok.png){width=90%}

![Historique et statistiques d'un compte](captures/09_historique_stats.png){width=90%}

![Historique filtré par type (retraits)](captures/10_historique_filtre_type.png){width=90%}

![Historique filtré par période](captures/11_historique_filtre_dates.png){width=90%}

# 6. Tests et gestion des erreurs

Les tests Pytest (`03_backend/tests/test_operations.py`, commande `python -m pytest -v`) couvrent les paradigmes B, C, D, le service et les routes HTTP :

- chaque test de règle métier est exécuté sur un dépôt en mémoire **et** sur une vraie base SQLite ;
- montants invalides : zéro, négatif, texte, vide, plus de deux décimales ;
- retrait sur compte courant (découvert exact autorisé, dépassement refusé) et sur compte épargne (jamais à découvert) ;
- virement : réussi, refusé sans aucune modification de solde, vers le même compte, compte inexistant ;
- clients : nom vide, e-mail invalide, e-mail déjà utilisé, client inexistant ;
- fonctions pures : mêmes entrées donnent mêmes sorties, listes d'entrée inchangées ;
- historique : filtres par type et période, statistiques identiques en Python et en SQL ;
- base SQLite : contraintes `CHECK` qui refusent un solde interdit, annulation complète d'un virement refusé, persistance dans le fichier, cohérence solde = somme de l'historique ;
- API : codes 200, 400 et 404 avec un message lisible `{"detail": "..."}`.

**Gestion des erreurs en trois couches** : (1) la page vérifie le format des champs ; (2) les classes Python lèvent des erreurs métier avec un message clair affiché à l'utilisateur ; (3) la base SQLite garde ses propres contraintes (`CHECK` sur le solde minimal, montant positif, e-mail unique) comme filet de sécurité, même si le code Python avait une erreur. Le virement est exécuté dans une seule transaction SQL (débit, crédit, historique) : si une étape échoue, tout est annulé (`ROLLBACK`).

# 7. Analyse comparative des paradigmes

| Paradigme | Avantages dans BankServices | Limites |
|---|---|---|
| Impératif | très simple, lisible pour un calcul court | l'état est modifié partout, difficile à maintenir à grande échelle |
| Procédural | fonctions réutilisables et testables | les données et les règles restent séparées : rien n'empêche d'appeler une fonction avec un mauvais solde |
| Orienté objet | règles du compte placées dans le compte, extension facile (nouveau type de compte) | plus de code de structure pour de petits calculs |
| Fonctionnel | statistiques prévisibles, sans effet de bord, très testables | ne convient pas pour représenter l'état d'un compte qui évolue |
| Déclaratif | interface et requêtes courtes, faciles à relire | on contrôle moins le détail de l'exécution |
| Événementiel | interface réactive, adaptée au Web | le flux du programme est plus difficile à suivre |

Les paradigmes sont **combinés** : un clic (événementiel) appelle l'API ; le service utilise des objets (POO) pour valider ; les statistiques sont calculées par des fonctions pures (fonctionnel) ou par SQL (déclaratif) ; la page est redessinée de façon déclarative.

# 8. Réponses aux questions de synthèse

1. **Quels paradigmes avez-vous utilisés dans votre application ?** Les six : impératif (partie A), procédural (B), orienté objet (C), fonctionnel (D), déclaratif (page web et SQL, E), événementiel (JavaScript, F). Le tableau de la section 4 indique où se trouve chacun.

2. **Est-il possible d'utiliser plusieurs paradigmes dans un même langage de programmation ?** Oui. Python est multi-paradigme : `partie_a` est impérative, `partie_b` procédurale, `models.py` orienté objet et `stats.py` fonctionnel (`filter`, `map`, `reduce`, fonctions pures), tous en Python. JavaScript mêle de la même façon événementiel, déclaratif et fonctionnel.

3. **Quelle partie se prête le mieux à la programmation orientée objet ? Pourquoi ?** Les comptes bancaires. Un compte a des données (solde, titulaire) et des règles (retrait). `CompteCourant` et `CompteEpargne` partagent le comportement commun de `CompteBancaire` et diffèrent seulement par `verifier_retrait()` ; ajouter un « compte jeune » ne demanderait qu'une nouvelle classe fille.

4. **Quelle est la différence entre programmation procédurale et programmation fonctionnelle ?** Une procédure décrit une suite d'étapes et peut modifier des variables ou un état. Une fonction pure renvoie un résultat qui ne dépend que de ses paramètres et ne modifie rien. Dans notre code, `calculerSolde` utilise une boucle et un accumulateur modifié, alors que `somme_montants` replie la liste avec `reduce` sans modifier aucune donnée.

5. **Pourquoi la programmation événementielle est-elle importante pour les applications Web ?** Une page web attend en permanence l'utilisateur : clics, saisies, envois de formulaire. Le programme ne suit pas un ordre fixé d'avance, il réagit à chaque événement, ce qui rend l'interface interactive sans recharger la page.

6. **Quels sont les avantages d'une interface déclarative ?** Le code décrit le résultat voulu (l'interface pour un état donné) au lieu de lister les modifications à faire. Il est plus court, plus lisible, moins sujet aux incohérences (la page affichée correspond toujours à l'état) et plus facile à modifier ou à tester.

7. **Quel paradigme facilite le plus la réutilisation du code ?** L'orienté objet : `deposer()` et `retirer()` sont écrites une seule fois dans `CompteBancaire` et réutilisées par les deux types de comptes. Les fonctions pures du paradigme fonctionnel (`filtrer_par_type`) sont aussi très réutilisables.

8. **Pourquoi une application bancaire réelle ne peut-elle pas être développée uniquement à partir de simples fonctions de calcul ?** Elle doit représenter des entités qui durent dans le temps (clients, comptes, historique), appliquer des règles différentes selon le type de compte, garantir la cohérence (virement atomique, soldes jamais incohérents), stocker les données dans une base, sécuriser les accès et réagir aux actions des utilisateurs. De simples fonctions de calcul ne gèrent ni l'état, ni la persistance, ni la sécurité, ni l'interface.

# 9. Conclusion

BankServices répond à l'ensemble du cahier des charges : gestion des clients, comptes, opérations, historique et statistiques, avec une architecture claire (page web, API FastAPI, base SQLite) et des tests automatiques. Le projet montre qu'aucun paradigme n'est meilleur dans l'absolu : chacun résout bien une partie du problème, et leur combinaison donne une application plus claire, plus sûre et plus facile à faire évoluer.

**Dépôt GitHub** : _à compléter (lien du dépôt)_.
