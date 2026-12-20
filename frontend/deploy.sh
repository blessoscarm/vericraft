#!/usr/bin/env bash
# Build the VeriCraft SPA for production, pointing it at the live Render backend.
#
# Usage (macOS/Linux):
#   ./deploy.sh https://vericraft-api.onrender.com
#
# Or pass the URL via env (handy for CI / Windows PowerShell):
#   VITE_API_BASE=https://vericraft-api.onrender.com npm run build
#
# Windows (PowerShell):
#   $env:VITE_API_BASE="https://vericraft-api.onrender.com"; npm run build
# Windows (cmd):
#   set VITE_API_BASE=https://vericraft-api.onrender.com && npm run build
set -euo pipefail

API_BASE="${1:-${VITE_API_BASE:-}}"
if [ -z "$API_BASE" ]; then
  echo "ERROR: Render API URL not provided." >&2
  echo "Usage: ./deploy.sh https://vericraft-api.onrender.com" >&2
  exit 1
fi

cd "$(dirname "$0")"

echo ">> Building SPA with VITE_API_BASE=$API_BASE"
VITE_API_BASE="$API_BASE" npm run build

echo ">> Build complete -> dist/"
echo "Upload the dist/ folder to your static host:"
echo "   - Netlify / Vercel: drag-and-drop dist/ (or connect the repo)"
echo "   - Supabase Storage: enable 'Host site' on a bucket and upload dist/ contents"
echo "Then set the SPA's CORS/redirect to call: $API_BASE/api"
