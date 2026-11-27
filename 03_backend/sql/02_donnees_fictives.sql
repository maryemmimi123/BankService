-- =====================================================================
-- BankServices : donnees FICTIVES pour tester l'application
-- Executees automatiquement a la creation de la base (voir app/database.py).
-- Montants en centimes : 5000000 = 50 000,00 DA.
-- =====================================================================

INSERT INTO clients (nom, prenom, email) VALUES
  ('Benali',  'Amine',  'amine.benali@exemple.dz'),    -- id 1
  ('Khelifi', 'Sara',   'sara.khelifi@exemple.dz'),    -- id 2
  ('Merabet', 'Yacine', 'yacine.merabet@exemple.dz'),  -- id 3
  ('Haddad',  'Lina',   'lina.haddad@exemple.dz');     -- id 4

-- Les soldes sont recalcules plus bas a partir de l'historique.
INSERT INTO comptes (client_id, type, solde_cts, decouvert_cts, taux_interet) VALUES
  (1, 'courant', 0, 2000000, NULL),   -- compte 1 : Amine, courant
  (1, 'epargne', 0, NULL,    2.5),    -- compte 2 : Amine, epargne
  (2, 'courant', 0, 2000000, NULL),   -- compte 3 : Sara, courant
  (3, 'epargne', 0, NULL,    3.0),    -- compte 4 : Yacine, epargne
  (4, 'courant', 0, 2000000, NULL);   -- compte 5 : Lina, courant

INSERT INTO transactions (compte_id, type, montant_cts, date, compte_source, compte_destination) VALUES
  (1, 'depot',    5000000, '2026-11-01T09:00:00+00:00', NULL, NULL),
  (2, 'depot',   12000000, '2026-11-01T09:30:00+00:00', NULL, NULL),
  (3, 'depot',    3000000, '2026-11-02T10:00:00+00:00', NULL, NULL),
  (4, 'depot',    8000000, '2026-11-02T10:30:00+00:00', NULL, NULL),
  (5, 'depot',    1500000, '2026-11-03T11:00:00+00:00', NULL, NULL),
  (1, 'retrait',   500000, '2026-11-05T14:40:00+00:00', NULL, NULL),
  (1, 'depot',     750000, '2026-11-09T11:05:00+00:00', NULL, NULL),
  (3, 'retrait',   300000, '2026-11-10T16:20:00+00:00', NULL, NULL),
  (1, 'virement', 1000000, '2026-11-12T10:00:00+00:00', 1, 3),
  (5, 'retrait',  2000000, '2026-11-13T15:30:00+00:00', NULL, NULL);  -- Lina passe a -5 000 DA (decouvert autorise)

-- Solde de chaque compte = somme de son historique
UPDATE comptes
SET solde_cts = (SELECT solde_historique_cts FROM v_controle_soldes v WHERE v.compte_id = comptes.id);
