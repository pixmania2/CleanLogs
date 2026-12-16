CREATE TABLE orders (
    id            uuid PRIMARY KEY,
    customer_id   text        NOT NULL,
    restaurant_id text        NOT NULL,
    total_cents   bigint      NOT NULL CHECK (total_cents > 0),
    status        text        NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);
