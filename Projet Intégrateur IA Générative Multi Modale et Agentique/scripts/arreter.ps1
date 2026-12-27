# Arrête l'interface, l'API, le serveur MCP et les bots lancés par demarrer.ps1, puis les bases.
#   powershell -ExecutionPolicy Bypass -File scripts\arreter.ps1
param([switch]$SansBases)
Set-Location (Split-Path $PSScriptRoot -Parent)
if (Test-Path journaux\pids.txt) {
    foreach ($ligne in Get-Content journaux\pids.txt) {
        $id = [int]($ligne.Split("=")[1])
        $p = Get-Process -Id $id -ErrorAction SilentlyContinue
        # Un numéro peut avoir été repris par un autre programme : on vérifie que c'est bien Python
        if ($p -and $p.ProcessName -eq "python") { taskkill /PID $id /T /F | Out-Null }
    }
    Remove-Item journaux\pids.txt
}
if (-not $SansBases) { docker compose stop }
