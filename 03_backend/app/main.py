"""
API FastAPI de BankServices.

Lancer (depuis le dossier 03_backend) :   uvicorn app.main:app --reload
Documentation interactive automatique :   http://127.0.0.1:8000/docs   (test sans Postman)

Chaque route fait trois choses seulement : recevoir la requête, appeler le service,
renvoyer le résultat. Les règles métier sont dans services.py et models.py.
"""

from __future__ import annotations

import os
from datetime import date
from functools import lru_cache
from typing import Optional

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .database import ErreurBaseDeDonnees
from .models import ElementIntrouvable, ErreurBancaire, OperationInvalide
from .schemas import (
    ClientIn,
    ClientOut,
    CompteIn,
    CompteOut,
    MontantIn,
    OperationOut,
    StatistiquesOut,
    VirementIn,
    VirementOut,
)
from .services import ServiceBancaire

app = FastAPI(title="BankServices API", version="1.0")

# La page web (ouverte depuis un autre port ou depuis un fichier) a le droit d'appeler l'API.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# --- Service (base SQLite ou mode démo en mémoire) ---------------------------------------


@lru_cache
def obtenir_service() -> ServiceBancaire:
    if os.getenv("BANK_MODE", "").lower() == "memoire":  # mode démo : données en mémoire, rien n'est enregistré
        from .memoire import depot_de_demonstration

        return ServiceBancaire(depot_de_demonstration())
    from .database import SqliteDepot

    return ServiceBancaire(SqliteDepot())


Service = Depends(obtenir_service)


# --- Erreurs : toujours {"detail": "message lisible"} ------------------------


@app.exception_handler(ElementIntrouvable)
async def _introuvable(_: Request, erreur: ElementIntrouvable):
    return JSONResponse(status_code=404, content={"detail": str(erreur)})


@app.exception_handler(ErreurBancaire)
async def _erreur_metier(_: Request, erreur: ErreurBancaire):
    return JSONResponse(status_code=400, content={"detail": str(erreur)})


@app.exception_handler(ErreurBaseDeDonnees)
async def _erreur_base(_: Request, erreur: ErreurBaseDeDonnees):
    return JSONResponse(status_code=503, content={"detail": str(erreur)})


@app.exception_handler(RequestValidationError)
async def _donnees_invalides(_: Request, erreur: RequestValidationError):
    return JSONResponse(status_code=400, content={"detail": "Données de la requête invalides."})


def _date(valeur: Optional[str], nom: str) -> Optional[date]:
    if not valeur:
        return None
    try:
        return date.fromisoformat(valeur)
    except ValueError:
        raise OperationInvalide(f"{nom} invalide : utilisez le format AAAA-MM-JJ.") from None


# --- Clients ------------------------------------------------------------------


@app.get("/clients", response_model=list[ClientOut])
def lister_clients(service: ServiceBancaire = Service):
    return service.lister_clients()


@app.post("/clients", response_model=ClientOut, status_code=201)
def creer_client(donnees: ClientIn, service: ServiceBancaire = Service):
    return service.creer_client(donnees.nom, donnees.prenom, donnees.email)


@app.put("/clients/{client_id}", response_model=ClientOut)
def modifier_client(client_id: int, donnees: ClientIn, service: ServiceBancaire = Service):
    return service.modifier_client(client_id, donnees.nom, donnees.prenom, donnees.email)


# --- Comptes ------------------------------------------------------------------


@app.get("/comptes", response_model=list[CompteOut], response_model_exclude_none=True)
def lister_comptes(service: ServiceBancaire = Service):
    return service.lister_comptes()


@app.post("/comptes", response_model=CompteOut, response_model_exclude_none=True, status_code=201)
def creer_compte(donnees: CompteIn, service: ServiceBancaire = Service):
    return service.creer_compte(donnees.client_id, donnees.type)


@app.post("/comptes/{compte_id}/depot", response_model=CompteOut, response_model_exclude_none=True)
def deposer(compte_id: int, donnees: MontantIn, service: ServiceBancaire = Service):
    return service.deposer(compte_id, donnees.montant)


@app.post("/comptes/{compte_id}/retrait", response_model=CompteOut, response_model_exclude_none=True)
def retirer(compte_id: int, donnees: MontantIn, service: ServiceBancaire = Service):
    return service.retirer(compte_id, donnees.montant)


@app.post("/virements", response_model=VirementOut, response_model_exclude_none=True)
def virer(donnees: VirementIn, service: ServiceBancaire = Service):
    return service.virer(donnees.source_id, donnees.destination_id, donnees.montant)


# --- Historique et statistiques ----------------------------------------------


@app.get("/comptes/{compte_id}/operations", response_model=list[OperationOut])
def operations(
    compte_id: int,
    type: Optional[str] = Query(None),
    date_debut: Optional[str] = Query(None),
    date_fin: Optional[str] = Query(None),
    service: ServiceBancaire = Service,
):
    return service.operations(compte_id, type, _date(date_debut, "Date de début"), _date(date_fin, "Date de fin"))


@app.get("/comptes/{compte_id}/statistiques", response_model=StatistiquesOut)
def statistiques(
    compte_id: int,
    date_debut: Optional[str] = Query(None),
    date_fin: Optional[str] = Query(None),
    service: ServiceBancaire = Service,
):
    return service.statistiques(compte_id, _date(date_debut, "Date de début"), _date(date_fin, "Date de fin"))


@app.get("/comptes/{compte_id}/statistiques/sql", response_model=StatistiquesOut)
def statistiques_sql(
    compte_id: int,
    date_debut: Optional[str] = Query(None),
    date_fin: Optional[str] = Query(None),
    service: ServiceBancaire = Service,
):
    """Mêmes statistiques, calculées en SQL : comparaison fonctionnel / déclaratif."""
    return service.statistiques_sql(compte_id, _date(date_debut, "Date de début"), _date(date_fin, "Date de fin"))
