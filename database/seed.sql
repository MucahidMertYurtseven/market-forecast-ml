-- Starter BIST100 assets for demos and smoke tests.
-- The full 101-symbol universe is inserted from backend/market_universe.py
-- when the application starts, so watchlist references always resolve.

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
