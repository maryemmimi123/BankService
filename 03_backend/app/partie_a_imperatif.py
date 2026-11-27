"""
Partie A - Programmation impérative
Objectif : manipuler variables, conditions et boucles.
Exemple du sujet : solde 50 000 DA, retrait de 12 000 DA.
Lancer : python partie_a_imperatif.py
"""

# Variables : l'état du programme
solde = 50000.0
montant_retrait = 12000.0

# Historique simple : liste de tuples (type, montant)
operations = [
    ("depot", 20000.0),
    ("retrait", 5000.0),
    ("depot", 7500.0),
    ("retrait", 3000.0),
]

# Conditions : accepter ou refuser le retrait
if montant_retrait <= 0:
    print("Refusé : le montant doit être strictement positif.")
elif montant_retrait > solde:
    print("Refusé : solde insuffisant.")
else:
    solde = solde - montant_retrait  # on modifie directement la variable
    operations.append(("retrait", montant_retrait))
    print(f"Retrait accepté. Nouveau solde : {solde:.2f} DA")

# Boucle : parcourir les opérations pour calculer les totaux
total_depots = 0.0
total_retraits = 0.0
for type_op, montant in operations:
    if type_op == "depot":
        total_depots += montant
    elif type_op == "retrait":
        total_retraits += montant

print(f"Total des dépôts   : {total_depots:.2f} DA")
print(f"Total des retraits : {total_retraits:.2f} DA")
