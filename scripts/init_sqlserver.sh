#!/usr/bin/env bash
# Initialize SQL Server schema and stored procedure after docker-compose is up.
set -euo pipefail

SA_PASSWORD="${SA_PASSWORD:-YourStrong!Passw0rd}"
HOST="${SQL_HOST:-localhost}"
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)/sql"

echo "Waiting for SQL Server..."
sleep 15

for f in 01_create_database.sql 02_create_schema.sql 03_stored_procedure_daily_export.sql; do
  echo "Running $f ..."
  docker exec -i invoice_sqlserver /opt/mssql-tools18/bin/sqlcmd \
    -S "$HOST" -U sa -P "$SA_PASSWORD" -C -i "/docker-entrypoint-initdb.d/$(basename "$f")" \
    || sqlcmd -S "$HOST,1433" -U sa -P "$SA_PASSWORD" -C -i "$SCRIPT_DIR/$f"
done

echo "SQL Server initialization complete."
