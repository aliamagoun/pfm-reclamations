# Expose l'API locale (127.0.0.1:8000) sur Internet via un tunnel Cloudflare temporaire.
# Prérequis (une fois) : winget install --id Cloudflare.cloudflared
# L'URL https://xxxx.trycloudflare.com affichée change à CHAQUE lancement : la reporter dans
# la variable BACKEND_URL du projet Vercel, puis redéployer.
# Arrêt : Ctrl+C. Le PC n'est plus exposé dès que le tunnel est fermé.

$ErrorActionPreference = "Stop"
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Error "cloudflared introuvable : winget install --id Cloudflare.cloudflared"
}
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 3 | Out-Null
} catch {
    Write-Error "L'API ne répond pas sur 127.0.0.1:8000 : lancez d'abord uvicorn (voir docs/deploiement.md)."
}
Write-Host "Tunnel vers http://127.0.0.1:8000 ; repérez la ligne https://...trycloudflare.com"
cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8000
