"""
Partie D - Programmation FONCTIONNELLE

Paradigme : fonctionnel.
Pourquoi : les statistiques sont de purs calculs sur des listes d'opérations. Des fonctions
pures (même entrée -> même sortie, aucune modification de l'extérieur) sont faciles à
comprendre, à réutiliser et à tester.

Ce que demande la feuille de travail :
  - filter()  pour sélectionner les opérations d'un type donné     -> filtrer_par_type, filtrer_par_periode
  - map()     pour transformer les opérations en données d'affichage -> vers_affichage
  - reduce()  pour calculer les montants cumulés                    -> somme_montants
  - une fonction pure pour des frais bancaires simulés              -> calculer_frais
  - ne jamais modifier directement les données d'entrée             -> chaque fonction renvoie une NOUVELLE liste

Aucune fonction de ce fichier ne modifie un compte, ne lit une base de données ou ne fait
d'affichage : elles reçoivent des données et renvoient un résultat.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from functools import reduce
from typing import Callable, Iterable

from .models import CENTIMES, Transaction

TAUX_FRAIS_RETRAIT = Decimal("0.01")  # 1 % du montant retiré (simulation pédagogique)
ZERO = Decimal("0")


# ---------------------------------------------------------------------------
# Fonction pure : frais bancaires simulés
# ---------------------------------------------------------------------------


def calculer_frais(montant: Decimal) -> Decimal:
    """Frais simulés d'un retrait : 1 % du montant, arrondi au centime.

    Fonction PURE : le résultat ne dépend que du paramètre, et rien n'est modifié.
    Exemple : calculer_frais(Decimal("5000")) -> Decimal("50.00")
    """
    return (montant * TAUX_FRAIS_RETRAIT).quantize(CENTIMES, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# filter() : sélectionner des opérations
# ---------------------------------------------------------------------------


def filtrer_par_type(operations: Iterable[Transaction], type_operation: str | None) -> list[Transaction]:
    """Garde uniquement les opérations du type demandé ("depot", "retrait", "virement").

    Sans type (None ou chaîne vide), toutes les opérations sont gardées.
    """
    if not type_operation:
        return list(operations)
    return list(filter(lambda operation: operation.type == type_operation, operations))


def dans_periode(debut: date | None, fin: date | None) -> Callable[[Transaction], bool]:
    """Renvoie une CONDITION (fonction d'ordre supérieur) : l'opération est-elle dans la période ?"""

    def condition(operation: Transaction) -> bool:
        jour = operation.date.date()
        return (debut is None or jour >= debut) and (fin is None or jour <= fin)

    return condition


def filtrer_par_periode(
    operations: Iterable[Transaction], debut: date | None = None, fin: date | None = None
) -> list[Transaction]:
    return list(filter(dans_periode(debut, fin), operations))


def trier_recentes_d_abord(operations: Iterable[Transaction]) -> list[Transaction]:
    """sorted() renvoie une nouvelle liste : la liste d'origine n'est pas modifiée."""
    return sorted(operations, key=lambda operation: operation.date, reverse=True)


# ---------------------------------------------------------------------------
# map() : transformer des opérations en données d'affichage
# ---------------------------------------------------------------------------


def vers_affichage(operations: Iterable[Transaction]) -> list[dict]:
    """Chaque opération (objet) devient un dictionnaire simple, prêt à être envoyé à la page."""
    return list(map(lambda operation: operation.to_dict(), operations))


# ---------------------------------------------------------------------------
# reduce() : calculer des montants cumulés
# ---------------------------------------------------------------------------


def somme_montants(operations: Iterable[Transaction]) -> Decimal:
    """Additionne les montants : reduce() replie la liste en une seule valeur."""
    return reduce(lambda total, operation: total + operation.montant, operations, ZERO)


def total_depots(operations: Iterable[Transaction]) -> Decimal:
    return somme_montants(filtrer_par_type(operations, "depot"))


def total_retraits(operations: Iterable[Transaction]) -> Decimal:
    return somme_montants(filtrer_par_type(operations, "retrait"))


def total_frais_simules(operations: Iterable[Transaction]) -> Decimal:
    """Somme des frais de chaque retrait : filter -> map -> reduce enchaînés."""
    retraits = filtrer_par_type(operations, "retrait")
    frais_par_retrait = map(lambda operation: calculer_frais(operation.montant), retraits)
    return reduce(lambda total, frais: total + frais, frais_par_retrait, ZERO)


def statistiques(operations: Iterable[Transaction]) -> dict:
    """Résumé affiché dans la page « Historique et statistiques ».

    `operations` : les opérations d'UN compte (éventuellement déjà filtrées par période).
    """
    operations = list(operations)  # copie : l'entrée n'est jamais modifiée
    return {
        "total_depots": float(total_depots(operations)),
        "total_retraits": float(total_retraits(operations)),
        "nombre_operations": len(operations),
        "frais_simules": float(total_frais_simules(operations)),
    }
