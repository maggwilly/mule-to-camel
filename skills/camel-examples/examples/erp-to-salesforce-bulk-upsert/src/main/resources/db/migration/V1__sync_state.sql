create table if not exists sync_state (
    name         varchar(64) primary key,
    watermark    timestamptz not null,
    watermark_id varchar(64) not null
);

insert into sync_state (name, watermark, watermark_id)
values ('salesforce-accounts', timestamptz '1970-01-01 00:00:00+00', '')
on conflict (name) do nothing;

create table if not exists sync_errors (
    id          bigserial primary key,
    target      varchar(64) not null,
    record_key  varchar(64),
    error       text not null,
    record      text,
    job_id      varchar(32),
    created_at  timestamptz not null default now(),
    resolved_at timestamptz
);

create index if not exists sync_errors_open on sync_errors (target, created_at) where resolved_at is null;
