create table sync_state (
  name         varchar(64) primary key,
  watermark    timestamptz not null,
  watermark_id bigint      not null
);

insert into sync_state (name, watermark, watermark_id) values ('contacts', 'epoch', 0);

create table sync_errors (
  id          bigserial    primary key,
  external_id varchar(64)  not null,
  reason      text         not null,
  payload     jsonb,
  failed_at   timestamptz  not null default now(),
  resolved_at timestamptz
);
