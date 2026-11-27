# Diagramme de classes — BankServices

Ce diagramme correspond à la **Partie C (POO)** de la feuille de travail : les six classes minimales demandées, avec l'héritage `CompteCourant` / `CompteEpargne` → `CompteBancaire`.

```mermaid
classDiagram
    class Banque {
        +clients : list~Client~
        +comptes : list~CompteBancaire~
        +transactions : list~Transaction~
        +ajouter_client(client)
        +creer_compte(client, type)
        +virer(source, destination, montant)
    }

    class Client {
        +id
        +nom
        +prenom
        +email
        +comptes : list~CompteBancaire~
        +consulter_fiche()
    }

    class CompteBancaire {
        <<abstract>>
        +id
        -solde
        +client
        +operations : list~Transaction~
        +deposer(montant)
        +retirer(montant)
        +verifier_retrait(montant)*
        +consulter_solde()
    }

    class CompteCourant {
        +decouvert_autorise
        +verifier_retrait(montant)
    }

    class CompteEpargne {
        +taux_interet
        +verifier_retrait(montant)
    }

    class Transaction {
        +id
        +type
        +montant
        +date
        +compte_source
        +compte_destination
    }

    Banque "1" o-- "*" Client
    Banque "1" o-- "*" CompteBancaire
    Banque "1" o-- "*" Transaction
    Client "1" --> "1..*" CompteBancaire : possède
    CompteBancaire "1" --> "0..*" Transaction : historique
    CompteBancaire <|-- CompteCourant
    CompteBancaire <|-- CompteEpargne
```

## Justification des classes

| Classe | Rôle | Règle de conception |
|---|---|---|
| `Banque` | Coordonne clients, comptes et opérations | Seule classe qui connaît deux comptes à la fois : le virement y est atomique |
| `Client` | Représente un client | Peut posséder plusieurs comptes, identifiant unique |
| `CompteBancaire` | Classe mère abstraite | Le solde est encapsulé (`-solde`) : il ne change que par `deposer()` et `retirer()` |
| `CompteCourant` | Compte avec découvert | `verifier_retrait()` accepte un solde négatif jusqu'à `decouvert_autorise` |
| `CompteEpargne` | Compte avec intérêts | `verifier_retrait()` refuse tout solde négatif |
| `Transaction` | Ligne de l'historique | Montant strictement positif ; compte source et destination renseignés pour un virement |

## Héritage et polymorphisme

`CompteCourant` et `CompteEpargne` héritent de `CompteBancaire`. La méthode `retirer()` est écrite une seule fois dans la classe mère ; elle appelle `verifier_retrait()`, méthode abstraite que **chaque classe fille redéfinit** avec sa propre règle (découvert autorisé ou solde jamais négatif). Le code appelant écrit simplement `compte.retirer(montant)` sans connaître le type du compte : c'est le **polymorphisme** demandé par la feuille de travail.

## Architecture de l'application

```mermaid
flowchart LR
    A[Navigateur<br/>HTML / CSS / JS] -->|requêtes JSON| B[FastAPI<br/>main.py]
    B --> C[ServiceBancaire<br/>services.py]
    C --> D[Classes métier<br/>models.py]
    C --> E[Fonctions pures<br/>stats.py]
    C --> F[SqliteDepot<br/>database.py]
    F -->|requêtes SQL, transactions| G[(SQLite<br/>bankservices.db)]
```
