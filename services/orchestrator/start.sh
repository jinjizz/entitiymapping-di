#!/usr/bin/env bash
# Start Airflow with the password the PropDocs console knows, instead of one it makes up and prints to the log.
set -euo pipefail

if [[ -n "${PROPDOCS_AIRFLOW_PASSWORD:-}" ]]; then
  export AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_USERS="admin:admin"
  export AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE="${AIRFLOW_HOME}/propdocs_passwords.json"
  (umask 077 && python -c 'import json, os; print(json.dumps({"admin": os.environ["PROPDOCS_AIRFLOW_PASSWORD"]}))' \
    > "${AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE}")
fi
exec airflow standalone
