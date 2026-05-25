#!/usr/bin/env bash
# End-to-end API test script (requires FastAPI + Celery worker running)
set -euo pipefail
BASE="${BASE_URL:-http://localhost:8000}"

echo "=== 1. Health ==="
curl -sf "$BASE/health" | python3 -m json.tool

echo -e "\n=== 2. Trigger invoice processing ==="
TASK=$(curl -sf -X POST "$BASE/api/process-invoices" | python3 -c "import sys,json; print(json.load(sys.stdin)['task_id'])")
echo "Task ID: $TASK"

echo -e "\n=== 3. Wait for task (up to 30s) ==="
for i in $(seq 1 15); do
  STATUS=$(curl -sf "$BASE/api/tasks/$TASK" | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])")
  echo "  Status: $STATUS"
  if [ "$STATUS" = "SUCCESS" ] || [ "$STATUS" = "FAILURE" ]; then
    curl -sf "$BASE/api/tasks/$TASK" | python3 -m json.tool
    break
  fi
  sleep 2
done

echo -e "\n=== 4. Processed invoices ==="
curl -sf "$BASE/api/invoices?status=processed" | python3 -m json.tool

echo -e "\n=== 5. Daily export (sync) ==="
curl -sf -X POST "$BASE/api/export/daily?sync=true" \
  -H "Content-Type: application/json" \
  -d '{"format":"csv"}' | python3 -m json.tool

echo -e "\n=== 6. Export file ==="
ls -la exports/processed_invoices_*.csv 2>/dev/null | tail -1
tail -3 exports/processed_invoices_*.csv 2>/dev/null | tail -3

echo -e "\nAll tests finished."
