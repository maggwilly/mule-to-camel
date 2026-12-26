create table order_lines (
  id          bigserial primary key,
  order_id    varchar(64)    not null,
  customer    varchar(255)   not null,
  sku         varchar(64)    not null,
  quantity    integer        not null check (quantity > 0),
  unit_price  numeric(12, 2) not null check (unit_price >= 0),
  amount      numeric(12, 2) not null,
  source_file varchar(255)   not null,
  loaded_at   timestamptz    not null default now(),
  unique (source_file, order_id, sku)
);

create index order_lines_order_id on order_lines (order_id);
