"""
Couche « service » : applique les règles métier (programmation orientée objet)
puis demande au dépôt de données de sauvegarder.

Déroulement d'une opération, par exemple un retrait :
  1. on lit la ligne du compte dans la base ;
  2. on la transforme en OBJET (CompteCourant ou CompteEpargne) ;
  3. l'objet applique sa propre règle (polymorphisme) et refuse avec un message clair ;
  4. si c'est accepté, la base exécute l'opération de façon atomique.
La base de données garde en plus ses propres contraintes (CHECK) comme filet de sécurité.

`depot` est un objet qui sait lire/écrire les données : SqliteDepot (réel)
ou MemoireDepot (démo et tests). Le service ne sait pas lequel il utilise.
"""

from __future__ import annotations

from datetime import date

from . import stats
from .models import (
    Client,
    CompteBancaire,
    CompteCourant,
    CompteEpargne,
    DonneesInvalides,
    ElementIntrouvable,
    OperationInvalide,
    convertir_montant,
)


def construire_compte(ligne: dict) -> CompteBancaire:
    """Fabrique : une ligne de la table `comptes` devient un objet du bon type."""
    if ligne["type"] == "courant":
        return CompteCourant(ligne["id"], ligne["client_id"], ligne["solde"], ligne["decouvert_autorise"])
    return CompteEpargne(ligne["id"], ligne["client_id"], ligne["solde"], ligne["taux_interet"])


class ServiceBancaire:
    def __init__(self, depot):
        self.depot = depot

    # --- clients -----------------------------------------------------------
    def lister_clients(self) -> list[dict]:
        return self.depot.clients()

    def creer_client(self, nom, prenom, email) -> dict:
        client = Client(None, nom, prenom, email)  # valide les données
        return self.depot.ajouter_client(client.nom, client.prenom, client.email)

    def modifier_client(self, client_id: int, nom, prenom, email) -> dict:
        if self.depot.client(client_id) is None:
            raise ElementIntrouvable("Client introuvable.")
        client = Client(client_id, nom, prenom, email)
        return self.depot.modifier_client(client_id, client.nom, client.prenom, client.email)

    # --- comptes -----------------------------------------------------------
    def lister_comptes(self) -> list[dict]:
        return [construire_compte(ligne).to_dict() for ligne in self.depot.comptes()]

    def _compte(self, compte_id: int) -> CompteBancaire:
        ligne = self.depot.compte(compte_id)
        if ligne is None:
            raise ElementIntrouvable("Compte introuvable.")
        return construire_compte(ligne)

    def creer_compte(self, client_id: int, type_compte: str) -> dict:
        if self.depot.client(client_id) is None:
            raise ElementIntrouvable("Client introuvable.")
        if type_compte not in ("courant", "epargne"):
            raise OperationInvalide("Type de compte inconnu : choisissez courant ou épargne.")
        ligne = self.depot.ajouter_compte(client_id, type_compte)
        return construire_compte(ligne).to_dict()

    # --- opérations --------------------------------------------------------
    def deposer(self, compte_id: int, montant) -> dict:
        compte = self._compte(compte_id)
        montant = convertir_montant(montant)
        compte.deposer(montant)  # l'objet valide l'opération
        return construire_compte(self.depot.deposer(compte_id, montant)).to_dict()

    def retirer(self, compte_id: int, montant) -> dict:
        compte = self._compte(compte_id)
        montant = convertir_montant(montant)
        compte.retirer(montant)  # polymorphisme : règle du compte courant OU épargne
        return construire_compte(self.depot.retirer(compte_id, montant)).to_dict()

    def virer(self, source_id: int, destination_id: int, montant) -> dict:
        montant = convertir_montant(montant)
        if source_id == destination_id:
            raise OperationInvalide("Les deux comptes doivent être distincts.")
        source = self._compte(source_id)
        destination = self._compte(destination_id)
        source.verifier_retrait(montant)  # rien n'est encore modifié si c'est refusé
        self.depot.virer(source_id, destination_id, montant)  # atomique dans la base
        return {
            "message": "Virement effectué.",
            "source": construire_compte(self.depot.compte(source_id)).to_dict(),
            "destination": construire_compte(self.depot.compte(destination_id)).to_dict(),
        }

    # --- historique et statistiques ---------------------------------------
    @staticmethod
    def _verifier_periode(debut: date | None, fin: date | None) -> None:
        if debut and fin and debut > fin:
            raise OperationInvalide("La date de début doit précéder la date de fin.")

    def operations(self, compte_id: int, type_operation=None, debut=None, fin=None) -> list[dict]:
        self._compte(compte_id)
        self._verifier_periode(debut, fin)
        if type_operation and type_operation not in ("depot", "retrait", "virement"):
            raise OperationInvalide("Type d'opération inconnu.")
        operations = self.depot.transactions(compte_id)
        # Partie D (fonctionnel) : filter, tri sans modifier l'entrée, puis map.
        operations = stats.filtrer_par_type(operations, type_operation)
        operations = stats.filtrer_par_periode(operations, debut, fin)
        return stats.vers_affichage(stats.trier_recentes_d_abord(operations))

    def statistiques(self, compte_id: int, debut=None, fin=None) -> dict:
        self._compte(compte_id)
        self._verifier_periode(debut, fin)
        operations = stats.filtrer_par_periode(self.depot.transactions(compte_id), debut, fin)
        return stats.statistiques(operations)  # fonctions pures : filter / map / reduce

    def statistiques_sql(self, compte_id: int, debut=None, fin=None) -> dict:
        """Mêmes statistiques calculées par la base (SQL déclaratif) : sert à comparer
        les deux paradigmes dans le rapport. Le résultat doit être identique."""
        self._compte(compte_id)
        self._verifier_periode(debut, fin)
        par_type = {ligne["type"]: ligne for ligne in self.depot.resume(compte_id, debut, fin)}
        retraits = par_type.get("retrait", {"nombre": 0, "total": 0})
        depots = par_type.get("depot", {"nombre": 0, "total": 0})
        return {
            "total_depots": float(depots["total"]),
            "total_retraits": float(retraits["total"]),
            "nombre_operations": sum(int(ligne["nombre"]) for ligne in par_type.values()),
            "frais_simules": float(stats.calculer_frais(_decimal(retraits["total"]))),
        }


def _decimal(valeur):
    from decimal import Decimal

    return Decimal(str(valeur))
