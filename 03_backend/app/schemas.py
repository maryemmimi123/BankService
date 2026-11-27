"""
Schémas Pydantic : forme des données reçues et renvoyées par l'API.

Ils décrivent le « contrat » avec la page web (et alimentent la documentation
automatique sur http://127.0.0.1:8000/docs). Les règles métier (montant positif,
e-mail valide...) ne sont PAS ici : elles sont dans models.py, pour avoir un seul
endroit où elles sont définies.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel


# --- Données reçues --------------------------------------------------------


class ClientIn(BaseModel):
    nom: str = ""
    prenom: str = ""
    email: str = ""


class CompteIn(BaseModel):
    client_id: int
    type: str


class MontantIn(BaseModel):
    montant: Any = None  # validé par models.convertir_montant (message lisible)


class VirementIn(BaseModel):
    source_id: int
    destination_id: int
    montant: Any = None


# --- Données renvoyées -----------------------------------------------------


class ClientOut(BaseModel):
    id: int
    nom: str
    prenom: str
    email: str


class CompteOut(BaseModel):
    id: int
    client_id: int
    type: str
    solde: float
    decouvert_autorise: Optional[float] = None  # comptes courants
    taux_interet: Optional[float] = None  # comptes épargne (en %)


class OperationOut(BaseModel):
    id: int
    compte_id: int
    type: str
    montant: float
    date: str
    compte_source: Optional[int] = None
    compte_destination: Optional[int] = None


class StatistiquesOut(BaseModel):
    total_depots: float
    total_retraits: float
    nombre_operations: int
    frais_simules: float


class VirementOut(BaseModel):
    message: str
    source: CompteOut
    destination: CompteOut
