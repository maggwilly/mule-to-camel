create table orders (
  order_id        uuid         primary key default gen_random_uuid(),
  idempotency_key varchar(64)  not null unique,
  customer_id     varchar(64)  not null,
  payload         jsonb        not null,
  status          varchar(32)  not null default 'ACCEPTED',
  received_at     timestamptz  not null default now()
);

create table outbox (
  id           bigserial    primary key,
  aggregate_id uuid         not null,
  event_type   varchar(64)  not null,
  payload      jsonb        not null,
  created_at   timestamptz  not null default now(),
  published_at timestamptz
);

create index outbox_unpublished on outbox (id) where published_at is null;
