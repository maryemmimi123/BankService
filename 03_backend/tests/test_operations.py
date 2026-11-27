"""
Tests Pytest de BankServices.

Lancer (depuis 03_backend) :  python -m pytest -v
Les tests utilisent MemoireDepot : les règles sont testées sur le dépôt en mémoire ET sur une vraie base SQLite (en mémoire).
"""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app import stats
from app.database import SqliteDepot
from app.memoire import MemoireDepot, depot_de_demonstration
from app.models import (
    Banque,
    CompteCourant,
    CompteEpargne,
    DonneesInvalides,
    ElementIntrouvable,
    MontantInvalide,
    OperationInvalide,
    SoldeInsuffisant,
    Transaction,
    convertir_montant,
)
from app.partie_b_procedural import (
    calculerSolde,
    calculerTotalOperations,
    effectuerDepot,
    effectuerRetrait,
    verifierMontant,
)
from app.services import ServiceBancaire


def _depot_vide(nom):
    return MemoireDepot() if nom == "memoire" else SqliteDepot(":memory:", donnees_fictives=False)


@pytest.fixture(params=["memoire", "sqlite"])
def service(request):
    """Service avec 2 clients et 3 comptes : 1 courant (1000), 2 épargne (500), 3 courant (0).
    Chaque test est exécuté deux fois : dépôt en mémoire, puis vraie base SQLite."""
    depot = _depot_vide(request.param)
    s = ServiceBancaire(depot)
    s.creer_client("Benali", "Amine", "amine@exemple.dz")
    s.creer_client("Khelifi", "Sara", "sara@exemple.dz")
    s.creer_compte(1, "courant")
    s.creer_compte(1, "epargne")
    s.creer_compte(2, "courant")
    s.deposer(1, 1000)
    s.deposer(2, 500)
    return s


# =========================== Partie B : procédural ===========================


def test_procedural_solde_et_totaux():
    ops = [("depot", 100.0), ("retrait", 30.0), ("depot", 50.0)]
    assert calculerSolde(ops) == 120.0
    assert calculerTotalOperations(ops, "depot") == 150.0


def test_procedural_verifier_montant():
    assert verifierMontant(10) == (True, "")
    assert verifierMontant(-5)[0] is False
    assert verifierMontant("abc")[0] is False


def test_procedural_retrait_et_depot():
    assert effectuerDepot(100.0, 50.0)[0] == 150.0
    assert effectuerRetrait(100.0, 150.0)[0] == 100.0  # refusé : solde inchangé
    assert effectuerRetrait(100.0, 150.0, decouvert_autorise=100.0)[0] == -50.0


# =========================== Partie C : orienté objet =========================


def test_montants_invalides():
    for mauvais in (0, -5, "abc", None, 10.123, float("nan")):
        with pytest.raises(MontantInvalide):
            convertir_montant(mauvais)
    assert convertir_montant("12.50") == Decimal("12.50")


def test_polymorphisme_retrait():
    courant = CompteCourant(1, 1, 0, 1000)
    epargne = CompteEpargne(2, 1, 0)
    courant.retirer(800)  # découvert autorisé
    assert courant.solde == Decimal("-800")
    with pytest.raises(SoldeInsuffisant):
        courant.retirer(300)  # dépasserait -1000
    with pytest.raises(SoldeInsuffisant):
        epargne.retirer(1)  # jamais à découvert


def test_encapsulation_solde_en_lecture_seule():
    compte = CompteEpargne(1, 1, 100)
    with pytest.raises(AttributeError):
        compte.solde = 999


def test_virement_atomique_en_cas_de_refus():
    banque = Banque()
    c = banque.ajouter_client("A", "B", "a@b.dz")
    source = banque.creer_compte(c.id, "epargne", solde=100)
    dest = banque.creer_compte(c.id, "courant", solde=0)
    with pytest.raises(SoldeInsuffisant):
        banque.virer(source.id, dest.id, 500)
    assert (source.solde, dest.solde) == (Decimal("100"), Decimal("0"))
    assert banque.transactions == []
    banque.virer(source.id, dest.id, 40)
    assert (source.solde, dest.solde) == (Decimal("60"), Decimal("40"))


def test_client_donnees_invalides():
    banque = Banque()
    with pytest.raises(DonneesInvalides):
        banque.ajouter_client("", "Amine", "a@b.dz")
    with pytest.raises(DonneesInvalides):
        banque.ajouter_client("A", "B", "pas-un-email")


# =========================== Partie D : fonctionnel ===========================


def _ops():
    def t(type_op, montant, jour):
        return Transaction(type_op, Decimal(montant), 1, date=datetime(2026, 11, jour, 12, tzinfo=timezone.utc))

    return [t("depot", "100", 1), t("retrait", "40", 5), t("depot", "60", 9), t("retrait", "10", 12)]


def test_fonctionnel_statistiques():
    resultat = stats.statistiques(_ops())
    assert resultat == {
        "total_depots": 160.0,
        "total_retraits": 50.0,
        "nombre_operations": 4,
        "frais_simules": 0.5,
    }


def test_fonctionnel_calculer_frais_est_pure():
    assert stats.calculer_frais(Decimal("5000")) == Decimal("50.00")
    assert stats.calculer_frais(Decimal("5000")) == Decimal("50.00")  # même entrée, même sortie


def test_fonctionnel_ne_modifie_pas_l_entree():
    ops = _ops()
    copie = list(ops)
    stats.filtrer_par_type(ops, "depot")
    stats.trier_recentes_d_abord(ops)
    stats.statistiques(ops)
    assert ops == copie


def test_fonctionnel_periode():
    ops = _ops()
    assert len(stats.filtrer_par_periode(ops, date(2026, 11, 5), date(2026, 11, 9))) == 2
    assert len(stats.filtrer_par_periode(ops, None, date(2026, 11, 1))) == 1


# ====================== Service : règles + persistance ========================


def test_depot_et_retrait(service):
    assert service.deposer(1, "250.50")["solde"] == 1250.5
    assert service.retirer(1, 250.5)["solde"] == 1000.0


@pytest.mark.parametrize("montant", [0, -10, "abc", None, 1.234])
def test_depot_refuse_montants_invalides(service, montant):
    with pytest.raises(MontantInvalide):
        service.deposer(1, montant)
    assert service.lister_comptes()[0]["solde"] == 1000.0


def test_retrait_compte_courant_utilise_le_decouvert(service):
    assert service.retirer(1, 21000)["solde"] == -20000.0  # limite exacte
    with pytest.raises(SoldeInsuffisant):
        service.retirer(1, 1)


def test_retrait_compte_epargne_refuse_le_decouvert(service):
    with pytest.raises(SoldeInsuffisant):
        service.retirer(2, 500.01)
    assert service.retirer(2, 500)["solde"] == 0


def test_virement_ok_et_historique(service):
    resultat = service.virer(1, 3, 300)
    assert resultat["source"]["solde"] == 700.0
    assert resultat["destination"]["solde"] == 300.0
    types_compte_3 = [o["type"] for o in service.operations(3)]
    assert types_compte_3 == ["virement"]  # le compte destinataire voit le virement reçu


def test_virement_refuse_ne_change_rien(service):
    with pytest.raises(SoldeInsuffisant):
        service.virer(2, 1, 600)  # épargne : 500 seulement
    soldes = {c["id"]: c["solde"] for c in service.lister_comptes()}
    assert soldes == {1: 1000.0, 2: 500.0, 3: 0.0}


def test_virement_vers_le_meme_compte(service):
    with pytest.raises(OperationInvalide):
        service.virer(1, 1, 10)


def test_comptes_introuvables(service):
    with pytest.raises(ElementIntrouvable):
        service.deposer(99, 10)
    with pytest.raises(ElementIntrouvable):
        service.virer(1, 99, 10)
    with pytest.raises(ElementIntrouvable):
        service.creer_compte(99, "courant")


def test_type_de_compte_inconnu(service):
    with pytest.raises(OperationInvalide):
        service.creer_compte(1, "premium")


def test_clients_creation_modification_email_unique(service):
    with pytest.raises(DonneesInvalides):
        service.creer_client("X", "Y", "amine@exemple.dz")  # e-mail déjà pris
    with pytest.raises(DonneesInvalides):
        service.creer_client("", "Y", "y@exemple.dz")
    modifie = service.modifier_client(2, "Khelifi", "Sarah", "sara@exemple.dz")
    assert modifie["prenom"] == "Sarah"
    with pytest.raises(ElementIntrouvable):
        service.modifier_client(99, "A", "B", "a@b.dz")


@pytest.fixture(params=["memoire", "sqlite"])
def demo(request):
    """Service avec les données fictives (mémoire ou fichier SQL réel)."""
    depot = depot_de_demonstration() if request.param == "memoire" else SqliteDepot(":memory:")
    return ServiceBancaire(depot)


def test_historique_filtre_et_tri(demo):
    s = demo
    ops = s.operations(1)
    assert [o["id"] for o in ops] == sorted([o["id"] for o in ops], reverse=True) or ops[0]["date"] >= ops[-1]["date"]
    assert {o["type"] for o in s.operations(1, "retrait")} == {"retrait"}
    periode = s.operations(1, debut=date(2026, 11, 5), fin=date(2026, 11, 9))
    assert len(periode) == 2
    with pytest.raises(OperationInvalide):
        s.operations(1, debut=date(2026, 12, 1), fin=date(2026, 11, 1))
    with pytest.raises(OperationInvalide):
        s.operations(1, type_operation="inconnu")


def test_statistiques_demo_et_comparaison_sql(demo):
    s = demo
    fonctionnel = s.statistiques(1)
    assert fonctionnel == {
        "total_depots": 57500.0,
        "total_retraits": 5000.0,
        "nombre_operations": 4,
        "frais_simules": 50.0,
    }
    assert s.statistiques_sql(1) == fonctionnel  # les deux paradigmes donnent le même résultat


def test_soldes_de_demonstration(demo):
    soldes = {c["id"]: c["solde"] for c in demo.lister_comptes()}
    assert soldes == {1: 42500.0, 2: 120000.0, 3: 37000.0, 4: 80000.0, 5: -5000.0}


def test_sqlite_contraintes_filet_de_securite():
    """Même si le code Python se trompait, la base refuse un solde interdit."""
    import sqlite3

    depot = SqliteDepot(":memory:")
    with pytest.raises(SoldeInsuffisant):
        depot.retirer(2, Decimal("999999"))  # compte épargne : solde ne peut pas être négatif
    with pytest.raises(SoldeInsuffisant):
        depot.virer(2, 1, Decimal("999999"))
    assert depot.compte(2)["solde"] == Decimal("120000")  # rien n'a changé (transaction annulée)
    assert len(depot.transactions(2)) == 1
    with pytest.raises(DonneesInvalides):
        depot.ajouter_client("A", "B", "amine.benali@exemple.dz")


def test_sqlite_persistance_dans_un_fichier(tmp_path):
    fichier = tmp_path / "test.db"
    s = ServiceBancaire(SqliteDepot(fichier))
    s.deposer(1, 100)
    s2 = ServiceBancaire(SqliteDepot(fichier))  # on rouvre le fichier
    assert s2.lister_comptes()[0]["solde"] == 42600.0
    assert len(s2.lister_clients()) == 4  # les données fictives ne sont pas ajoutées deux fois


def test_sqlite_controle_soldes_egaux_historique():
    depot = SqliteDepot(":memory:")
    with depot._connexion() as c:
        lignes = c.execute("SELECT solde_cts = solde_historique_cts AS ok FROM v_controle_soldes").fetchall()
    assert len(lignes) == 5 and all(l["ok"] for l in lignes)


# ============================== Routes HTTP ===================================


def _client_http():
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from app.main import app, obtenir_service

    service = ServiceBancaire(SqliteDepot(":memory:"))
    app.dependency_overrides[obtenir_service] = lambda: service
    return TestClient(app), app


def test_api_lecture():
    http, app = _client_http()
    try:
        assert len(http.get("/clients").json()) == 4
        comptes = http.get("/comptes").json()
        assert comptes[0]["decouvert_autorise"] == 20000.0 and "taux_interet" not in comptes[0]
        assert comptes[1]["taux_interet"] == 2.5 and "decouvert_autorise" not in comptes[1]
    finally:
        app.dependency_overrides.clear()


def test_api_operations_et_erreurs():
    http, app = _client_http()
    try:
        r = http.post("/comptes/1/depot", json={"montant": 500})
        assert r.status_code == 200 and r.json()["solde"] == 43000.0
        r = http.post("/comptes/1/depot", json={"montant": -5})
        assert r.status_code == 400 and r.json()["detail"] == "Le montant doit être strictement positif."
        r = http.post("/comptes/2/retrait", json={"montant": 999999})
        assert r.status_code == 400 and "épargne" in r.json()["detail"]
        assert http.post("/comptes/99/depot", json={"montant": 5}).status_code == 404
        r = http.post("/virements", json={"source_id": 1, "destination_id": 1, "montant": 5})
        assert r.status_code == 400
        r = http.post("/virements", json={"source_id": 1, "destination_id": 3, "montant": 1000})
        assert r.status_code == 200 and r.json()["destination"]["solde"] == 38000.0
        assert http.post("/comptes", json={"type": "courant"}).status_code == 400  # client_id manquant
    finally:
        app.dependency_overrides.clear()


def test_api_historique_et_statistiques():
    http, app = _client_http()
    try:
        ops = http.get("/comptes/1/operations", params={"type": "retrait"}).json()
        assert len(ops) == 1 and ops[0]["montant"] == 5000.0
        assert http.get("/comptes/1/operations", params={"date_debut": "pas-une-date"}).status_code == 400
        assert http.get("/comptes/1/statistiques").json()["nombre_operations"] == 4
        assert http.get("/comptes/1/statistiques/sql").json() == http.get("/comptes/1/statistiques").json()
    finally:
        app.dependency_overrides.clear()
