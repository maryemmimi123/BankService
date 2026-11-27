-- =====================================================================
-- BankServices : schema de la base SQLite (fichier bankservices.db)
-- Execute automatiquement par le backend si la base n'existe pas encore.
-- Les montants sont stockes en CENTIMES (entiers) : 12 500,50 DA = 1250050.
-- Cela evite les erreurs d'arrondi des nombres a virgule.
-- =====================================================================

CREATE TABLE IF NOT EXISTS clients (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  nom    TEXT NOT NULL CHECK (length(trim(nom)) > 0),
  prenom TEXT NOT NULL CHECK (length(trim(prenom)) > 0),
  email  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS comptes (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id     INTEGER NOT NULL REFERENCES clients (id),
  type          TEXT NOT NULL CHECK (type IN ('courant', 'epargne')),
  solde_cts     INTEGER NOT NULL DEFAULT 0,
  decouvert_cts INTEGER,   -- uniquement pour un compte courant
  taux_interet  REAL,      -- uniquement pour un compte epargne (en %)

  -- coherence entre le type et ses attributs
  CONSTRAINT compte_courant_valide CHECK (
    type <> 'courant' OR (decouvert_cts IS NOT NULL AND decouvert_cts >= 0 AND taux_interet IS NULL)),
  CONSTRAINT compte_epargne_valide CHECK (
    type <> 'epargne' OR (taux_interet IS NOT NULL AND taux_interet >= 0 AND decouvert_cts IS NULL)),

  -- regles de solde : filet de securite, meme si le code Python se trompait
  CONSTRAINT solde_courant CHECK (type <> 'courant' OR solde_cts >= -decouvert_cts),
  CONSTRAINT solde_epargne CHECK (type <> 'epargne' OR solde_cts >= 0)
);

CREATE TABLE IF NOT EXISTS transactions (
  id                 INTEGER PRIMARY KEY AUTOINCREMENT,
  compte_id          INTEGER NOT NULL REFERENCES comptes (id),  -- compte concerne (la source pour un virement)
  type               TEXT NOT NULL CHECK (type IN ('depot', 'retrait', 'virement')),
  montant_cts        INTEGER NOT NULL CHECK (montant_cts > 0),
  date               TEXT NOT NULL,                             -- ISO 8601 UTC : 2026-11-05T14:40:00+00:00
  compte_source      INTEGER REFERENCES comptes (id),
  compte_destination INTEGER REFERENCES comptes (id),

  CONSTRAINT virement_valide CHECK (
    (type = 'virement'
       AND compte_source IS NOT NULL AND compte_destination IS NOT NULL
       AND compte_source <> compte_destination
       AND compte_id = compte_source)
    OR
    (type <> 'virement' AND compte_source IS NULL AND compte_destination IS NULL)
  )
);

CREATE INDEX IF NOT EXISTS idx_comptes_client ON comptes (client_id);
CREATE INDEX IF NOT EXISTS idx_transactions_compte ON transactions (compte_id, date);
CREATE INDEX IF NOT EXISTS idx_transactions_destination ON transactions (compte_destination);

-- Controle : le solde de chaque compte doit etre egal a la somme de son historique
CREATE VIEW IF NOT EXISTS v_controle_soldes AS
SELECT
  c.id AS compte_id,
  c.solde_cts,
  COALESCE(SUM(CASE
    WHEN t.type = 'depot'                                      THEN  t.montant_cts
    WHEN t.type = 'retrait'                                    THEN -t.montant_cts
    WHEN t.type = 'virement' AND t.compte_source = c.id        THEN -t.montant_cts
    WHEN t.type = 'virement' AND t.compte_destination = c.id   THEN  t.montant_cts
  END), 0) AS solde_historique_cts
FROM comptes c
LEFT JOIN transactions t ON t.compte_id = c.id OR t.compte_destination = c.id
GROUP BY c.id, c.solde_cts;
