"""
Dépôt de données EN MÉMOIRE : même interface que SqliteDepot, sans internet ni base.

Utilisé par les tests Pytest (rapides, indépendants du fichier de base) et par le mode démo
(BANK_MODE=memoire). Il reproduit les contraintes de la base : e-mail unique,
solde minimal selon le type de compte, virement atomique.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from .models import (
    DECOUVERT_PAR_DEFAUT,
    TAUX_EPARGNE_PAR_DEFAUT,
    DonneesInvalides,
    ElementIntrouvable,
    SoldeInsuffisant,
    Transaction,
)


class MemoireDepot:
    def __init__(self):
        self._clients: dict[int, dict] = {}
        self._comptes: dict[int, dict] = {}
        self._transactions: list[Transaction] = []
        self._suivants = {"client": 1, "compte": 1, "transaction": 1}

    def _id(self, genre: str) -> int:
        valeur = self._suivants[genre]
        self._suivants[genre] += 1
        return valeur

    # --- clients -----------------------------------------------------------
    def clients(self) -> list[dict]:
        return [dict(c) for c in self._clients.values()]

    def client(self, client_id: int):
        c = self._clients.get(client_id)
        return dict(c) if c else None

    def _email_libre(self, email: str, sauf_id=None) -> None:
        if any(c["email"] == email and c["id"] != sauf_id for c in self._clients.values()):
            raise DonneesInvalides("Cette adresse e-mail est déjà utilisée.")

    def ajouter_client(self, nom, prenom, email) -> dict:
        self._email_libre(email)
        c = {"id": self._id("client"), "nom": nom, "prenom": prenom, "email": email}
        self._clients[c["id"]] = c
        return dict(c)

    def modifier_client(self, client_id, nom, prenom, email) -> dict:
        self._email_libre(email, sauf_id=client_id)
        self._clients[client_id].update(nom=nom, prenom=prenom, email=email)
        return dict(self._clients[client_id])

    # --- comptes -----------------------------------------------------------
    def comptes(self) -> list[dict]:
        return [dict(c) for c in self._comptes.values()]

    def compte(self, compte_id: int):
        c = self._comptes.get(compte_id)
        return dict(c) if c else None

    def ajouter_compte(self, client_id, type_compte, solde=0) -> dict:
        c = {
            "id": self._id("compte"),
            "client_id": client_id,
            "type": type_compte,
            "solde": Decimal(str(solde)),
            "decouvert_autorise": DECOUVERT_PAR_DEFAUT if type_compte == "courant" else None,
            "taux_interet": TAUX_EPARGNE_PAR_DEFAUT if type_compte == "epargne" else None,
        }
        self._comptes[c["id"]] = c
        return dict(c)

    def _plancher(self, c: dict) -> Decimal:
        return -c["decouvert_autorise"] if c["type"] == "courant" else Decimal("0")

    # --- opérations --------------------------------------------------------
    def _noter(self, type_op, montant, compte_id, source=None, destination=None, date=None):
        self._transactions.append(
            Transaction(
                type_op, montant, compte_id, source, destination,
                date or datetime.now(timezone.utc), self._id("transaction"),
            )
        )

    def deposer(self, compte_id, montant: Decimal) -> dict:
        c = self._comptes[compte_id]
        c["solde"] += montant
        self._noter("depot", montant, compte_id)
        return dict(c)

    def retirer(self, compte_id, montant: Decimal) -> dict:
        c = self._comptes[compte_id]
        if c["solde"] - montant < self._plancher(c):
            raise SoldeInsuffisant("Retrait refusé : solde insuffisant pour ce type de compte.")
        c["solde"] -= montant
        self._noter("retrait", montant, compte_id)
        return dict(c)

    def virer(self, source_id, destination_id, montant: Decimal) -> None:
        source, destination = self._comptes[source_id], self._comptes[destination_id]
        if source["solde"] - montant < self._plancher(source):
            raise SoldeInsuffisant("Virement refusé : solde insuffisant sur le compte source.")
        source["solde"] -= montant
        destination["solde"] += montant
        self._noter("virement", montant, source_id, source_id, destination_id)

    def ajouter_transaction_datee(self, type_op, montant, compte_id, date, source=None, destination=None):
        """Aide pour les tests et les données de démonstration (date choisie)."""
        self._noter(type_op, Decimal(str(montant)), compte_id, source, destination, date)

    # --- lecture des opérations -------------------------------------------
    def transactions(self, compte_id) -> list[Transaction]:
        return [
            t for t in self._transactions
            if compte_id in (t.compte_id, t.compte_source, t.compte_destination)
        ]

    def resume(self, compte_id, debut=None, fin=None) -> list[dict]:
        resultat: dict[str, dict] = {}
        for t in self.transactions(compte_id):
            jour = t.date.date()
            if (debut and jour < debut) or (fin and jour > fin):
                continue
            ligne = resultat.setdefault(t.type, {"type": t.type, "nombre": 0, "total": Decimal("0")})
            ligne["nombre"] += 1
            ligne["total"] += t.montant
        return list(resultat.values())


def depot_de_demonstration() -> MemoireDepot:
    """Mêmes données fictives que sql/02_donnees_fictives.sql."""
    d = MemoireDepot()
    for nom, prenom, email in [
        ("Benali", "Amine", "amine.benali@exemple.dz"),
        ("Khelifi", "Sara", "sara.khelifi@exemple.dz"),
        ("Merabet", "Yacine", "yacine.merabet@exemple.dz"),
        ("Haddad", "Lina", "lina.haddad@exemple.dz"),
    ]:
        d.ajouter_client(nom, prenom, email)
    for client_id, type_compte in [(1, "courant"), (1, "epargne"), (2, "courant"), (3, "epargne"), (4, "courant")]:
        d.ajouter_compte(client_id, type_compte)
    d._comptes[2]["taux_interet"] = Decimal("2.5")
    d._comptes[4]["taux_interet"] = Decimal("3.0")

    def t(jour, heure, *args, **kw):
        d.ajouter_transaction_datee(*args, date=datetime.fromisoformat(f"2026-11-{jour}T{heure}:00+00:00"), **kw)

    t("01", "09:00", "depot", 50000, 1)
    t("01", "09:30", "depot", 120000, 2)
    t("02", "10:00", "depot", 30000, 3)
    t("02", "10:30", "depot", 80000, 4)
    t("03", "11:00", "depot", 15000, 5)
    t("05", "14:40", "retrait", 5000, 1)
    t("09", "11:05", "depot", 7500, 1)
    t("10", "16:20", "retrait", 3000, 3)
    t("12", "10:00", "virement", 10000, 1, source=1, destination=3)
    t("13", "15:30", "retrait", 20000, 5)
    # soldes = somme de l'historique
    for tr in d._transactions:
        if tr.type == "depot":
            d._comptes[tr.compte_id]["solde"] += tr.montant
        elif tr.type == "retrait":
            d._comptes[tr.compte_id]["solde"] -= tr.montant
        else:
            d._comptes[tr.compte_source]["solde"] -= tr.montant
            d._comptes[tr.compte_destination]["solde"] += tr.montant
    return d
