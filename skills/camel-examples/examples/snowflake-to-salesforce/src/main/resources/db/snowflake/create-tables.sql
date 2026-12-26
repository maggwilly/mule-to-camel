create table if not exists SYNC_STATE (
    NAME         varchar(64) not null primary key,
    WATERMARK    timestamp_tz not null,
    WATERMARK_ID varchar(64) not null
);

insert into SYNC_STATE (NAME, WATERMARK, WATERMARK_ID)
select 'salesforce-scores', '1970-01-01 00:00:00+00:00'::timestamp_tz, ''
where not exists (select 1 from SYNC_STATE where NAME = 'salesforce-scores');

create table if not exists SYNC_ERRORS (
    ID          integer autoincrement,
    TARGET      varchar(64) not null,
    RECORD_KEY  varchar(64),
    ERROR       varchar not null,
    RECORD      varchar,
    JOB_ID      varchar(32),
    CREATED_AT  timestamp_ltz default current_timestamp(),
    RESOLVED_AT timestamp_ltz
);
