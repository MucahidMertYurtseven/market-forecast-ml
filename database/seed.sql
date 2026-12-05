-- Idempotent starter assets used for demos and smoke tests.
-- BIST100 is reviewed quarterly; keep this list aligned with backend/market_universe.py.

-- Remove the retired non-BIST demo assets (cascades to their bars and predictions).
DELETE FROM assets WHERE symbol IN ('AAPL', 'BTC-USD', 'GC=F');

-- Seed only the dashboard quick picks. The remaining BIST100 constituents are
-- created on demand the first time they are synced.
INSERT INTO assets (symbol, name, asset_type) VALUES
    ('XU100.IS', 'BIST 100 Index',   'index'),
    ('ASELS.IS', 'Aselsan',          'stock'),
    ('TUPRS.IS', 'Tupras',           'stock'),
    ('BIMAS.IS', 'BIM',              'stock'),
    ('THYAO.IS', 'Turkish Airlines', 'stock'),
    ('AKBNK.IS', 'Akbank',           'stock'),
    ('KCHOL.IS', 'Koc Holding',      'stock'),
    ('YKBNK.IS', 'Yapi Kredi',       'stock'),
    ('EREGL.IS', 'Erdemir',          'stock')
ON CONFLICT (symbol) DO NOTHING;
