#!/usr/bin/env bash
# Render build for ONE web service: Python API + the React app it serves.
# Node and npm are preinstalled in every Render native runtime (including Python).
set -o errexit
set -o nounset
set -o pipefail

echo "Python $(python --version 2>&1 | cut -d' ' -f2), Node $(node --version), npm $(npm --version)"

pip install --upgrade pip
pip install -r backend/requirements.txt

cd frontend
npm ci              # exact versions from package-lock.json (dev tools are needed to build)
npm run build       # type check + Vite build -> frontend/dist, served by Django via WhiteNoise
cd ..

test -f frontend/dist/index.html || { echo "frontend/dist/index.html missing"; exit 1; }
# No collectstatic and no migrate: WhiteNoise serves frontend/dist directly, and there is no database.
