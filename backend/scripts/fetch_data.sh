#!/usr/bin/env sh
# Download the official HPO release used to build backend/app/kb/kb.json.gz
set -e
mkdir -p data/raw
curl -sSL -o data/raw/hp.json https://purl.obolibrary.org/obo/hp.json
curl -sSL -o data/raw/phenotype.hpoa https://purl.obolibrary.org/obo/hp/hpoa/phenotype.hpoa
python backend/scripts/build_kb.py
