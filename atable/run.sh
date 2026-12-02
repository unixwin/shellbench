#!/bin/bash
# A-table runner wrapper. Usage:
#   ./run.sh <subject-shell> <oracle-shell> [extra run.py args...]
# Example (captain smoke, 2026-12-02):
#   ./run.sh ~/workspace/unixwin_patrol/release-verify-1.5.3/linux-rubash/rubash \
#            ~/workspace/unixwin_patrol/release-verify-1.5.3/oracle/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
subject=${1:?subject shell binary}
oracle=${2:?oracle shell binary}
shift 2
exec python3 run.py --subject "$subject" --oracle "$oracle" "$@"
