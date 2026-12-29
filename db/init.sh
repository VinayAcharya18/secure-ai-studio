#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
 -v api="$API_DB_PASSWORD" -v worker="$WORKER_DB_PASSWORD" -v observer="$OBSERVER_DB_PASSWORD" <<'SQL'
CREATE ROLE studio_api LOGIN PASSWORD :'api';
CREATE ROLE studio_worker LOGIN PASSWORD :'worker';
CREATE ROLE studio_observer LOGIN PASSWORD :'observer';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f /schema.sql
