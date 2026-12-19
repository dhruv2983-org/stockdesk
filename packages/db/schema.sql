CREATE TABLE IF NOT EXISTS users (
    id               BIGSERIAL PRIMARY KEY,
    provider         TEXT NOT NULL,
    provider_user_id TEXT NOT NULL,
    name             TEXT NOT NULL DEFAULT '',
    email            TEXT NOT NULL DEFAULT '',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (provider, provider_user_id)
);

CREATE TABLE IF NOT EXISTS instruments (
    instrument_key TEXT PRIMARY KEY,
    exchange       TEXT NOT NULL,
    segment        TEXT NOT NULL,
    symbol         TEXT NOT NULL,
    name           TEXT NOT NULL DEFAULT '',
    isin           TEXT
);
CREATE INDEX IF NOT EXISTS instruments_symbol_idx ON instruments (symbol);
CREATE INDEX IF NOT EXISTS instruments_isin_idx ON instruments (isin);

-- A saved, user-owned list of stocks. `position` is the local rank (1 = top).
CREATE TABLE IF NOT EXISTS views (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    source     TEXT NOT NULL DEFAULT '',        -- e.g. "NIFTY 50" when imported from an index
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, name)
);

CREATE TABLE IF NOT EXISTS view_stocks (
    view_id        BIGINT NOT NULL REFERENCES views(id) ON DELETE CASCADE,
    instrument_key TEXT   NOT NULL REFERENCES instruments(instrument_key) ON DELETE CASCADE,
    position       INT    NOT NULL,
    PRIMARY KEY (view_id, instrument_key)
);
CREATE INDEX IF NOT EXISTS view_stocks_pos_idx ON view_stocks (view_id, position);

-- Daily-bar derived values, shared by every user (they depend only on the instrument).
CREATE TABLE IF NOT EXISTS ma_metrics (
    instrument_key TEXT PRIMARY KEY REFERENCES instruments(instrument_key) ON DELETE CASCADE,
    status         TEXT NOT NULL,               -- ok | error
    as_of          DATE,                        -- last daily bar used
    ma5 NUMERIC, ma20 NUMERIC, ma50 NUMERIC, ma200 NUMERIC,
    crosses        JSONB NOT NULL DEFAULT '{}', -- {short|mid|long: {type, bars_ago} | null}
    computed_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS orders (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    mode            TEXT NOT NULL,              -- paper | live
    broker_order_id TEXT,
    instrument_key  TEXT NOT NULL REFERENCES instruments(instrument_key),
    symbol          TEXT NOT NULL,
    side            TEXT NOT NULL,              -- BUY | SELL
    order_type      TEXT NOT NULL,              -- MARKET | LIMIT
    product         TEXT NOT NULL,              -- D (delivery) | I (intraday)
    quantity        INT  NOT NULL,
    price           NUMERIC NOT NULL DEFAULT 0,
    fill_price      NUMERIC,
    status          TEXT NOT NULL,              -- FILLED | PLACED | REJECTED (live: broker status)
    message         TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS orders_user_inst_idx ON orders (user_id, instrument_key, created_at DESC);
