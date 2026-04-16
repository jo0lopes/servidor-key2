CREATE TABLE IF NOT EXISTS licenses (
    license_key TEXT PRIMARY KEY,
    expires_at TIMESTAMPTZ,
    bound_hwid TEXT,
    disabled BOOLEAN NOT NULL DEFAULT FALSE,
    platforms JSONB NOT NULL DEFAULT '[]'::jsonb,
    days_remaining INTEGER NOT NULL DEFAULT 0,
    activated_at TIMESTAMPTZ,
    first_app TEXT,
    activation_count INTEGER NOT NULL DEFAULT 0,
    last_seen_at TIMESTAMPTZ,
    last_app TEXT
);

CREATE INDEX IF NOT EXISTS licenses_bound_hwid_idx ON licenses (bound_hwid);

INSERT INTO licenses (
    license_key,
    expires_at,
    bound_hwid,
    disabled,
    platforms,
    days_remaining
)
VALUES (
    'DCPY-DCPY-DCPY-DCPY',
    '2027-12-31T23:59:59+00:00',
    NULL,
    FALSE,
    '["default"]'::jsonb,
    625
)
ON CONFLICT (license_key) DO NOTHING;
