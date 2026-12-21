#!/usr/bin/env bash
# Użycie: scripts/nowa-aplikacja.sh moja-aplikacja
set -euo pipefail
nazwa="${1:?Podaj nazwę (małe litery, cyfry, myślniki)}"
echo "$nazwa" | grep -Eq '^[a-z][a-z0-9-]{1,30}$' || { echo "Zła nazwa"; exit 1; }
[ -e "apps/$nazwa" ] && { echo "apps/$nazwa już istnieje"; exit 1; }
cp -R apps/_szablon "apps/$nazwa"
sed -i.bak "s/^APP = \"szablon\"/APP = \"${nazwa//-/_}\"/" "apps/$nazwa/main.py" && rm "apps/$nazwa/main.py.bak"
echo "Utworzono apps/$nazwa"
