create table if not exists ORDERS_STAGING (
    BATCH_ID        varchar(64)  not null,
    TOPIC           varchar(255) not null,
    KAFKA_PARTITION integer      not null,
    KAFKA_OFFSET    integer      not null,
    RECORD_KEY      varchar(255),
    PAYLOAD         varchar      not null,
    STAGED_AT       timestamp_ltz default current_timestamp()
);

create table if not exists ORDERS (
    ORDER_ID       varchar(255) not null primary key,
    SOURCE         varchar(64),
    ORDER_NUMBER   varchar(64),
    STATUS         varchar(64),
    CURRENCY       varchar(3),
    GRAND_TOTAL    number(14, 2),
    CUSTOMER_EMAIL varchar(320),
    CREATED_AT     timestamp_tz,
    DOCUMENT       variant,
    KAFKA_OFFSET   integer,
    UPDATED_AT     timestamp_ltz
);
