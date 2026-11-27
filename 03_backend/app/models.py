"""
Partie C - Programmation ORIENTEE OBJET (POO)

Paradigme : orienté objet.
Pourquoi : un système bancaire est fait d'entités réelles (clients, comptes, opérations).
Chaque classe regroupe ses données ET son comportement, et applique ses propres règles.

Les trois notions demandées par la feuille de travail :
  - Encapsulation : le solde (_solde) n'est modifié que par deposer() / retirer().
  - Héritage      : CompteCourant et CompteEpargne héritent de CompteBancaire.
  - Polymorphisme : verifier_retrait() est redéfinie dans chaque type de compte,
                    donc compte.retirer(montant) applique la bonne règle sans que
                    le code appelant connaisse le type du compte.

Les montants sont des Decimal (jamais des float) pour éviter les erreurs d'arrondi
comme 0.1 + 0.2 = 0.30000000000000004.

Ce fichier ne contient ni SQL ni HTTP : il ne fait que modéliser les règles métier.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

# ---------------------------------------------------------------------------
# Erreurs métier : leur message est affiché tel quel à l'utilisateur.
# ---------------------------------------------------------------------------


class ErreurBancaire(Exception):
    """Erreur de base de toutes les règles métier."""


class MontantInvalide(ErreurBancaire):
    """Montant non numérique, négatif, nul ou avec trop de décimales."""


class SoldeInsuffisant(ErreurBancaire):
    """Retrait ou virement refusé par la règle du type de compte."""


class OperationInvalide(ErreurBancaire):
    """Opération impossible (ex. virement vers le même compte)."""


class DonneesInvalides(ErreurBancaire):
    """Informations de client incorrectes."""


class ElementIntrouvable(ErreurBancaire):
    """Client ou compte inexistant."""


# ---------------------------------------------------------------------------
# Outils : montants
# ---------------------------------------------------------------------------

CENTIMES = Decimal("0.01")
DECOUVERT_PAR_DEFAUT = Decimal("20000")  # DA
TAUX_EPARGNE_PAR_DEFAUT = Decimal("2.5")  # en %


def convertir_montant(valeur) -> Decimal:
    """Valide un montant reçu (opération) et le convertit en Decimal.

    Règles : nombre fini, strictement positif, au plus deux décimales.
    """
    try:
        montant = Decimal(str(valeur))
        if not montant.is_finite():
            raise InvalidOperation
        positif = montant > 0
        deux_decimales = montant == montant.quantize(CENTIMES)
    except (InvalidOperation, ValueError, TypeError):
        raise MontantInvalide("Le montant doit être un nombre.") from None
    if not positif:
        raise MontantInvalide("Le montant doit être strictement positif.")
    if not deux_decimales:
        raise MontantInvalide("Le montant ne peut pas avoir plus de deux décimales.")
    return montant


def formater(montant: Decimal) -> str:
    """20000 -> '20 000,00 DA'"""
    texte = f"{montant:,.2f}".replace(",", " ").replace(".", ",")
    return f"{texte} DA"


# ---------------------------------------------------------------------------
# Transaction : une ligne de l'historique
# ---------------------------------------------------------------------------


@dataclass
class Transaction:
    type: str  # "depot" | "retrait" | "virement"
    montant: Decimal
    compte_id: int | str  # compte concerné (le compte source pour un virement)
    compte_source: int | str | None = None
    compte_destination: int | str | None = None
    date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    id: int | str | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "compte_id": self.compte_id,
            "type": self.type,
            "montant": float(self.montant),
            "date": self.date.isoformat(),
            "compte_source": self.compte_source,
            "compte_destination": self.compte_destination,
        }


# ---------------------------------------------------------------------------
# Comptes : classe mère + deux classes filles
# ---------------------------------------------------------------------------


class CompteBancaire(ABC):
    """Classe mère abstraite : ce qui est commun à tous les comptes."""

    TYPE = ""  # "courant" ou "epargne", défini dans les classes filles

    def __init__(self, id, client_id, solde=0):
        self.id = id
        self.client_id = client_id
        self._solde = Decimal(str(solde))  # encapsulé : lecture seule depuis l'extérieur
        self.operations: list[Transaction] = []

    # --- lecture -----------------------------------------------------------
    @property
    def solde(self) -> Decimal:
        return self._solde

    def consulter_solde(self) -> Decimal:
        return self._solde

    @property
    def solde_disponible(self) -> Decimal:
        """Montant maximal retirable. Redéfini dans CompteCourant (découvert)."""
        return self._solde

    # --- opérations --------------------------------------------------------
    def deposer(self, montant) -> Transaction:
        montant = convertir_montant(montant)
        self._solde += montant
        return self._enregistrer(Transaction("depot", montant, self.id))

    @abstractmethod
    def verifier_retrait(self, montant: Decimal) -> None:
        """Règle de retrait propre au type de compte.

        Lève SoldeInsuffisant si le retrait est refusé. C'est ICI qu'agit le
        polymorphisme : chaque classe fille applique sa propre règle.
        """

    def retirer(self, montant) -> Transaction:
        montant = convertir_montant(montant)
        self.verifier_retrait(montant)  # règle spécifique au type de compte
        self._solde -= montant
        return self._enregistrer(Transaction("retrait", montant, self.id))

    # --- utilisés par Banque.virer() --------------------------------------
    def emettre_virement(self, montant: Decimal, transaction: Transaction) -> None:
        self.verifier_retrait(montant)
        self._solde -= montant
        self._enregistrer(transaction)

    def recevoir_virement(self, montant: Decimal, transaction: Transaction) -> None:
        self._solde += montant
        self._enregistrer(transaction)

    def _enregistrer(self, transaction: Transaction) -> Transaction:
        self.operations.append(transaction)
        return transaction

    # --- export pour l'API -------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "client_id": self.client_id,
            "type": self.TYPE,
            "solde": float(self._solde),
        }


class CompteCourant(CompteBancaire):
    """Compte courant : le solde peut descendre jusqu'au découvert autorisé."""

    TYPE = "courant"

    def __init__(self, id, client_id, solde=0, decouvert_autorise=DECOUVERT_PAR_DEFAUT):
        super().__init__(id, client_id, solde)
        self.decouvert_autorise = Decimal(str(decouvert_autorise))

    @property
    def solde_disponible(self) -> Decimal:
        return self._solde + self.decouvert_autorise

    def verifier_retrait(self, montant: Decimal) -> None:
        if self._solde - montant < -self.decouvert_autorise:
            raise SoldeInsuffisant(
                f"Retrait refusé : le découvert autorisé ({formater(self.decouvert_autorise)}) "
                f"serait dépassé. Montant disponible : {formater(self.solde_disponible)}."
            )

    def to_dict(self) -> dict:
        return {**super().to_dict(), "decouvert_autorise": float(self.decouvert_autorise)}


class CompteEpargne(CompteBancaire):
    """Compte épargne : aucun découvert, le solde ne peut jamais être négatif."""

    TYPE = "epargne"

    def __init__(self, id, client_id, solde=0, taux_interet=TAUX_EPARGNE_PAR_DEFAUT):
        super().__init__(id, client_id, solde)
        self.taux_interet = Decimal(str(taux_interet))

    def verifier_retrait(self, montant: Decimal) -> None:
        if montant > self._solde:
            raise SoldeInsuffisant(
                "Retrait refusé : un compte épargne ne peut pas être à découvert "
                f"(solde disponible : {formater(self._solde)})."
            )

    def to_dict(self) -> dict:
        return {**super().to_dict(), "taux_interet": float(self.taux_interet)}


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

_MOTIF_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _valider_identite(nom, prenom, email) -> tuple[str, str, str]:
    nom, prenom, email = (str(v or "").strip() for v in (nom, prenom, email))
    if not nom or not prenom:
        raise DonneesInvalides("Le nom et le prénom sont obligatoires.")
    if not _MOTIF_EMAIL.match(email):
        raise DonneesInvalides("L'adresse e-mail est invalide.")
    return nom, prenom, email


class Client:
    def __init__(self, id, nom, prenom, email):
        self.id = id
        self.nom, self.prenom, self.email = _valider_identite(nom, prenom, email)
        self.comptes: list[CompteBancaire] = []  # un client peut avoir plusieurs comptes

    def modifier(self, nom, prenom, email) -> None:
        self.nom, self.prenom, self.email = _valider_identite(nom, prenom, email)

    def ajouter_compte(self, compte: CompteBancaire) -> None:
        self.comptes.append(compte)

    @property
    def solde_total(self) -> Decimal:
        return sum((c.solde for c in self.comptes), Decimal("0"))

    def consulter_fiche(self) -> dict:
        return {
            **self.to_dict(),
            "nombre_comptes": len(self.comptes),
            "solde_total": float(self.solde_total),
            "comptes": [c.to_dict() for c in self.comptes],
        }

    def to_dict(self) -> dict:
        return {"id": self.id, "nom": self.nom, "prenom": self.prenom, "email": self.email}


# ---------------------------------------------------------------------------
# Banque : coordonne clients, comptes et opérations
# ---------------------------------------------------------------------------


class Banque:
    TYPES_COMPTE = {"courant": CompteCourant, "epargne": CompteEpargne}

    def __init__(self):
        self.clients: dict = {}
        self.comptes: dict = {}
        self.transactions: list[Transaction] = []
        self._compteurs = {"client": 1, "compte": 1, "transaction": 1}

    def _nouvel_id(self, genre: str, id=None):
        if id is not None:
            return id
        valeur = self._compteurs[genre]
        self._compteurs[genre] += 1
        return valeur

    # --- clients -----------------------------------------------------------
    def ajouter_client(self, nom, prenom, email, id=None) -> Client:
        client = Client(self._nouvel_id("client", id), nom, prenom, email)
        self.clients[client.id] = client
        return client

    def trouver_client(self, id) -> Client:
        if id not in self.clients:
            raise ElementIntrouvable("Client introuvable.")
        return self.clients[id]

    def modifier_client(self, id, nom, prenom, email) -> Client:
        client = self.trouver_client(id)
        client.modifier(nom, prenom, email)
        return client

    def rechercher_clients(self, texte: str = "") -> list[Client]:
        texte = texte.strip().lower()
        return [
            c for c in self.clients.values()
            if texte in f"{c.nom} {c.prenom} {c.email}".lower()
        ]

    # --- comptes -----------------------------------------------------------
    def creer_compte(self, client_id, type_compte: str, id=None, solde=0, **options) -> CompteBancaire:
        client = self.trouver_client(client_id)
        classe = self.TYPES_COMPTE.get(type_compte)
        if classe is None:
            raise OperationInvalide("Type de compte inconnu : choisissez courant ou épargne.")
        compte = classe(self._nouvel_id("compte", id), client.id, solde, **options)
        self.comptes[compte.id] = compte
        client.ajouter_compte(compte)
        return compte

    def trouver_compte(self, id) -> CompteBancaire:
        if id not in self.comptes:
            raise ElementIntrouvable("Compte introuvable.")
        return self.comptes[id]

    # --- opérations --------------------------------------------------------
    def _archiver(self, transaction: Transaction) -> Transaction:
        transaction.id = self._nouvel_id("transaction", transaction.id)
        self.transactions.append(transaction)
        return transaction

    def deposer(self, compte_id, montant) -> Transaction:
        return self._archiver(self.trouver_compte(compte_id).deposer(montant))

    def retirer(self, compte_id, montant) -> Transaction:
        return self._archiver(self.trouver_compte(compte_id).retirer(montant))

    def virer(self, source_id, destination_id, montant) -> Transaction:
        """Virement ATOMIQUE : le débit et le crédit réussissent ensemble ou pas du tout.

        Toutes les vérifications sont faites AVANT de modifier le moindre solde ;
        les deux modifications qui suivent ne peuvent donc plus échouer.
        """
        montant = convertir_montant(montant)
        if source_id == destination_id:
            raise OperationInvalide("Les deux comptes doivent être distincts.")
        source = self.trouver_compte(source_id)
        destination = self.trouver_compte(destination_id)
        source.verifier_retrait(montant)  # lève SoldeInsuffisant : rien n'a encore changé

        transaction = Transaction(
            "virement", montant, source.id,
            compte_source=source.id, compte_destination=destination.id,
        )
        source.emettre_virement(montant, transaction)
        destination.recevoir_virement(montant, transaction)
        return self._archiver(transaction)

    def operations_du_compte(self, compte_id) -> list[Transaction]:
        return list(self.trouver_compte(compte_id).operations)
