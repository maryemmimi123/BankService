"""
Partie B - Programmation procédurale
Objectif : décomposer un problème en fonctions réutilisables.
Chaque fonction a des paramètres définis et retourne un résultat exploitable.
Lancer : python partie_b_procedural.py
"""


def calculerSolde(operations):
    """Calcule le solde à partir d'une liste d'opérations (type, montant)."""
    solde = 0.0
    for type_op, montant in operations:
        if type_op == "depot":
            solde += montant
        elif type_op == "retrait":
            solde -= montant
    return solde


def verifierMontant(montant):
    """Retourne (True, '') si le montant est valide, sinon (False, message)."""
    if not isinstance(montant, (int, float)):
        return False, "Le montant doit être un nombre."
    if montant <= 0:
        return False, "Le montant doit être strictement positif."
    return True, ""


def effectuerDepot(solde, montant):
    """Retourne (nouveau_solde, message). Ne modifie rien en dehors."""
    valide, erreur = verifierMontant(montant)
    if not valide:
        return solde, erreur
    return solde + montant, "Dépôt effectué."


def effectuerRetrait(solde, montant, decouvert_autorise=0.0):
    """Retourne (nouveau_solde, message). Règle : solde - montant >= -découvert."""
    valide, erreur = verifierMontant(montant)
    if not valide:
        return solde, erreur
    if solde - montant < -decouvert_autorise:
        return solde, "Solde insuffisant."
    return solde - montant, "Retrait effectué."


def calculerTotalOperations(operations, type_voulu):
    """Somme des montants d'un type donné ('depot' ou 'retrait')."""
    total = 0.0
    for type_op, montant in operations:
        if type_op == type_voulu:
            total += montant
    return total


if __name__ == "__main__":
    ops = [("depot", 50000.0)]
    solde = calculerSolde(ops)
    print("Solde initial :", solde)

    solde, msg = effectuerRetrait(solde, 12000.0)
    print(msg, "->", solde)

    solde, msg = effectuerDepot(solde, -50.0)
    print(msg, "->", solde)

    solde, msg = effectuerRetrait(solde, 100000.0)
    print(msg, "->", solde)

    print("Total dépôts :", calculerTotalOperations(ops, "depot"))
