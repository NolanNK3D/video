# start_n8n.ps1 - lance n8n avec la configuration du projet video-factory.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File n8n\start_n8n.ps1            (fenetre visible)
#   powershell -NoProfile -ExecutionPolicy Bypass -File n8n\start_n8n.ps1 -Import    (importe workflow.json avant)
#
# - n8n 2.x desactive le noeud Execute Command par defaut (NODES_EXCLUDE). On le reactive en
#   n'excluant plus que localFileTrigger.
# - Ecoute uniquement sur 127.0.0.1 : Execute Command permet de lancer des commandes, n8n ne doit
#   pas etre joignable depuis le reseau.
# Fichier en ASCII (PowerShell 5.1).

param([switch]$Import)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot

$env:NODES_EXCLUDE = '["n8n-nodes-base.localFileTrigger"]'
$env:N8N_LISTEN_ADDRESS = '127.0.0.1'
$env:N8N_HOST = 'localhost'
$env:N8N_PORT = '5678'
$env:GENERIC_TIMEZONE = 'Europe/Paris'
$env:TZ = 'Europe/Paris'
$env:N8N_DIAGNOSTICS_ENABLED = 'false'
$env:N8N_PERSONALIZATION_ENABLED = 'false'
$env:EXECUTIONS_DATA_PRUNE = 'true'
$env:EXECUTIONS_DATA_MAX_AGE = '336'   # garde 14 jours d'historique
$env:PYTHONUTF8 = '1'
$env:N8N_PYTHON_ENABLED = 'false'     # pas de noeud Code en Python ici (evite l'avertissement du task runner)

$n8n = Join-Path $env:APPDATA 'npm\n8n.cmd'
if (-not (Test-Path $n8n)) { throw "n8n introuvable ($n8n). Installe-le : npm install -g n8n" }

if ($Import) {
    & $n8n import:workflow "--input=$(Join-Path $Root 'n8n\workflow.json')"
    if ($LASTEXITCODE -ne 0) { throw "import du workflow echoue" }
}

Write-Host "n8n demarre sur http://localhost:5678 (Ctrl+C pour arreter)"
& $n8n start
