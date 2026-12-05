-- Idempotent starter assets used for demos and smoke tests.
INSERT INTO assets (symbol, name, asset_type) VALUES
    ('AAPL',     'Apple Inc.',        'stock'),
    ('BTC-USD',  'Bitcoin USD',       'crypto'),
    ('THYAO.IS', 'Turkish Airlines',  'stock'),
    ('GC=F',     'Gold Futures',      'commodity')
ON CONFLICT (symbol) DO NOTHING;
