#!/usr/bin/env bash
# Lance les quatre étapes dans l'ordre. Si une étape échoue, on s'arrête là
# (set -e) : l'étape suivante ne tourne jamais sur un résultat incomplet.
set -euo pipefail
cd "$(dirname "$0")/src"

for etape in 01_collecte 02_traitement 03_stockage 04_analyse; do
  echo
  echo "=================  $etape  ================="
  python "$etape.py"
done
