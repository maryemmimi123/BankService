"""
Accès à la base SQLite (fichier bankservices.db dans le dossier 03_backend).

Ce fichier est le SEUL à connaître SQLite : il lit et écrit des lignes (dictionnaires).
Au premier lancement, la base est créée à partir de sql/01_schema.sql, puis remplie avec
les données fictives de sql/02_donnees_fictives.sql.

Les montants sont stockés en centimes (entiers) et rendus en Decimal : aucune erreur d'arrondi.
Chaque opération s'exécute dans UNE transaction : si une étape échoue, tout est annulé
(c'est ce qui rend le virement atomique). Les contraintes CHECK de la base servent de
filet de sécurité en plus des règles des classes Python.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from .models import (
    DECOUVERT_PAR_DEFAUT,
    TAUX_EPARGNE_PAR_DEFAUT,
    DonneesInvalides,
    ElementIntrouvable,
    SoldeInsuffisant,
    Transaction,
)

DOSSIER_BACKEND = Path(__file__).resolve().parent.parent
DOSSIER_SQL = DOSSIER_BACKEND / "sql"
FICHIER_BASE = DOSSIER_BACKEND / "bankservices.db"


class ErreurBaseDeDonnees(Exception):
    """Problème technique avec la base de données."""


def en_centimes(montant: Decimal) -> int:
    return int(Decimal(str(montant)) * 100)


def en_decimal(centimes) -> Decimal | None:
    return None if centimes is None else Decimal(centimes) / 100


def _traduire(erreur: sqlite3.Error) -> Exception:
    """Transforme une erreur SQLite en erreur métier lisible."""
    texte = str(erreur)
    if "UNIQUE constraint failed: clients.email" in texte:
        return DonneesInvalides("Cette adresse e-mail est déjà utilisée.")
    if "solde_courant" in texte or "solde_epargne" in texte:
        return SoldeInsuffisant("Opération refusée : solde insuffisant pour ce type de compte.")
    if "FOREIGN KEY" in texte:
        return ElementIntrouvable("Élément introuvable.")
    if "CHECK constraint failed" in texte or "NOT NULL" in texte:
        return DonneesInvalides("Données refusées par les règles de la base de données.")
    return ErreurBaseDeDonnees(f"Erreur de la base de données : {texte}")


def _ligne_compte(r: sqlite3.Row) -> dict:
    return {
        "id": r["id"],
        "client_id": r["client_id"],
        "type": r["type"],
        "solde": en_decimal(r["solde_cts"]),
        "decouvert_autorise": en_decimal(r["decouvert_cts"]),
        "taux_interet": None if r["taux_interet"] is None else Decimal(str(r["taux_interet"])),
    }


class SqliteDepot:
    def __init__(self, chemin: str | os.PathLike | None = None, donnees_fictives: bool = True):
        self.chemin = str(chemin or os.getenv("BANK_DB") or FICHIER_BASE)
        nouvelle = self.chemin == ":memory:" or not os.path.exists(self.chemin)
        if self.chemin == ":memory:":  # une base en mémoire disparaît à la fermeture : on garde 1 connexion
            self._permanente = sqlite3.connect(":memory:", check_same_thread=False)
            self._permanente.row_factory = sqlite3.Row
            self._permanente.execute("PRAGMA foreign_keys = ON")
        else:
            self._permanente = None
        with self._connexion() as c:
            c.executescript((DOSSIER_SQL / "01_schema.sql").read_text(encoding="utf-8"))
            if nouvelle and donnees_fictives:
                c.executescript((DOSSIER_SQL / "02_donnees_fictives.sql").read_text(encoding="utf-8"))

    # --- outil : une connexion = une transaction ---------------------------
    @contextmanager
    def _connexion(self):
        if self._permanente is not None:
            connexion, fermer = self._permanente, False
        else:
            connexion, fermer = sqlite3.connect(self.chemin, timeout=10), True
            connexion.row_factory = sqlite3.Row
            connexion.execute("PRAGMA foreign_keys = ON")
        try:
            yield connexion
            connexion.commit()
        except sqlite3.Error as erreur:
            connexion.rollback()  # tout est annulé
            raise _traduire(erreur) from erreur
        except Exception:
            connexion.rollback()
            raise
        finally:
            if fermer:
                connexion.close()

    # --- clients -----------------------------------------------------------
    def clients(self) -> list[dict]:
        with self._connexion() as c:
            return [dict(r) for r in c.execute("SELECT id, nom, prenom, email FROM clients ORDER BY id")]

    def client(self, client_id: int):
        with self._connexion() as c:
            r = c.execute("SELECT id, nom, prenom, email FROM clients WHERE id = ?", (client_id,)).fetchone()
            return dict(r) if r else None

    def ajouter_client(self, nom, prenom, email) -> dict:
        with self._connexion() as c:
            curseur = c.execute("INSERT INTO clients (nom, prenom, email) VALUES (?, ?, ?)", (nom, prenom, email))
            return {"id": curseur.lastrowid, "nom": nom, "prenom": prenom, "email": email}

    def modifier_client(self, client_id, nom, prenom, email) -> dict:
        with self._connexion() as c:
            c.execute("UPDATE clients SET nom = ?, prenom = ?, email = ? WHERE id = ?", (nom, prenom, email, client_id))
        return {"id": client_id, "nom": nom, "prenom": prenom, "email": email}

    # --- comptes -----------------------------------------------------------
    def comptes(self) -> list[dict]:
        with self._connexion() as c:
            return [_ligne_compte(r) for r in c.execute("SELECT * FROM comptes ORDER BY id")]

    def compte(self, compte_id: int):
        with self._connexion() as c:
            r = c.execute("SELECT * FROM comptes WHERE id = ?", (compte_id,)).fetchone()
            return _ligne_compte(r) if r else None

    def ajouter_compte(self, client_id, type_compte, solde=0) -> dict:
        decouvert = en_centimes(DECOUVERT_PAR_DEFAUT) if type_compte == "courant" else None
        taux = float(TAUX_EPARGNE_PAR_DEFAUT) if type_compte == "epargne" else None
        with self._connexion() as c:
            curseur = c.execute(
                "INSERT INTO comptes (client_id, type, solde_cts, decouvert_cts, taux_interet) VALUES (?, ?, ?, ?, ?)",
                (client_id, type_compte, en_centimes(solde), decouvert, taux),
            )
            r = c.execute("SELECT * FROM comptes WHERE id = ?", (curseur.lastrowid,)).fetchone()
            return _ligne_compte(r)

    # --- opérations atomiques ---------------------------------------------
    @staticmethod
    def _maintenant() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def _modifier_solde(self, c, compte_id: int, delta_cts: int) -> None:
        curseur = c.execute("UPDATE comptes SET solde_cts = solde_cts + ? WHERE id = ?", (delta_cts, compte_id))
        if curseur.rowcount == 0:
            raise ElementIntrouvable("Compte introuvable.")

    def deposer(self, compte_id, montant: Decimal) -> dict:
        cts = en_centimes(montant)
        with self._connexion() as c:
            self._modifier_solde(c, compte_id, cts)
            c.execute(
                "INSERT INTO transactions (compte_id, type, montant_cts, date) VALUES (?, 'depot', ?, ?)",
                (compte_id, cts, self._maintenant()),
            )
            return _ligne_compte(c.execute("SELECT * FROM comptes WHERE id = ?", (compte_id,)).fetchone())

    def retirer(self, compte_id, montant: Decimal) -> dict:
        cts = en_centimes(montant)
        with self._connexion() as c:
            self._modifier_solde(c, compte_id, -cts)  # la contrainte CHECK refuse un solde interdit
            c.execute(
                "INSERT INTO transactions (compte_id, type, montant_cts, date) VALUES (?, 'retrait', ?, ?)",
                (compte_id, cts, self._maintenant()),
            )
            return _ligne_compte(c.execute("SELECT * FROM comptes WHERE id = ?", (compte_id,)).fetchone())

    def virer(self, source_id, destination_id, montant: Decimal) -> None:
        cts = en_centimes(montant)
        with self._connexion() as c:  # une seule transaction : débit + crédit + historique, ou rien
            self._modifier_solde(c, source_id, -cts)
            self._modifier_solde(c, destination_id, cts)
            c.execute(
                "INSERT INTO transactions (compte_id, type, montant_cts, date, compte_source, compte_destination) "
                "VALUES (?, 'virement', ?, ?, ?, ?)",
                (source_id, cts, self._maintenant(), source_id, destination_id),
            )

    # --- lecture des opérations (requêtes déclaratives) -------------------
    def transactions(self, compte_id) -> list[Transaction]:
        with self._connexion() as c:
            lignes = c.execute(
                "SELECT * FROM transactions "
                "WHERE compte_id = :c OR compte_source = :c OR compte_destination = :c "
                "ORDER BY date DESC, id DESC",
                {"c": compte_id},
            ).fetchall()
        return [
            Transaction(
                type=l["type"],
                montant=en_decimal(l["montant_cts"]),
                compte_id=l["compte_id"],
                compte_source=l["compte_source"],
                compte_destination=l["compte_destination"],
                date=datetime.fromisoformat(l["date"]),
                id=l["id"],
            )
            for l in lignes
        ]

    def resume(self, compte_id, debut: date | None = None, fin: date | None = None) -> list[dict]:
        """Agrégation en SQL : nombre et total des opérations par type, sur une période."""
        with self._connexion() as c:
            lignes = c.execute(
                "SELECT type, COUNT(*) AS nombre, COALESCE(SUM(montant_cts), 0) AS total_cts "
                "FROM transactions "
                "WHERE (compte_id = :c OR compte_source = :c OR compte_destination = :c) "
                "  AND (:debut IS NULL OR substr(date, 1, 10) >= :debut) "
                "  AND (:fin   IS NULL OR substr(date, 1, 10) <= :fin) "
                "GROUP BY type",
                {"c": compte_id, "debut": debut.isoformat() if debut else None, "fin": fin.isoformat() if fin else None},
            ).fetchall()
        return [{"type": l["type"], "nombre": l["nombre"], "total": en_decimal(l["total_cts"])} for l in lignes]
