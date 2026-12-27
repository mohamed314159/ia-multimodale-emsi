# Démarre les bases, le serveur MCP, l'API et l'interface (Windows PowerShell 5.1).
#   powershell -ExecutionPolicy Bypass -File scripts\demarrer.ps1
# Ajouter -Bots pour lancer aussi les bots dont le jeton est dans .env.
param([switch]$Bots)
$racine = Split-Path $PSScriptRoot -Parent
Set-Location $racine
New-Item -ItemType Directory -Force journaux | Out-Null
docker compose up -d
if ($LASTEXITCODE -ne 0) { Write-Host "Docker ne répond pas : ouvrez Docker Desktop puis relancez."; exit 1 }

function Start-Service2($nom, $arguments) {
    $p = Start-Process -FilePath ".venv\Scripts\python.exe" -ArgumentList $arguments -WorkingDirectory $racine -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "journaux\$nom.log" -RedirectStandardError "journaux\$nom.err.log"
    "$nom=$($p.Id)" | Add-Content journaux\pids.txt
}
function Wait-Url($url) {
    foreach ($i in 1..90) {
        try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 2 | Out-Null; return $true } catch { Start-Sleep 1 }
    }
    return $false
}

& "$PSScriptRoot\arreter.ps1" -SansBases
if (-not (Wait-Url "http://127.0.0.1:6333/readyz")) { Write-Host "Qdrant ne répond pas."; exit 1 }
Start-Service2 "mcp" "serveur_mcp.py"
Start-Service2 "api" "-m uvicorn api:app --port 8000"
if (-not (Wait-Url "http://127.0.0.1:8000/sante")) { Write-Host "L'API ne répond pas, voir journaux\api.err.log"; exit 1 }
Start-Service2 "web" "-m streamlit run app.py --server.port 8501 --server.address 127.0.0.1"
if ($Bots) {
    Start-Service2 "telegram" "-m bots.telegram_bot"
    Start-Service2 "discord" "-m bots.discord_bot"
}
if (-not (Wait-Url "http://127.0.0.1:8501")) { Write-Host "L'interface ne répond pas, voir journaux\web.err.log"; exit 1 }
Write-Host "MaintiDoc est prêt : http://localhost:8501   (API : http://localhost:8000/docs)"
