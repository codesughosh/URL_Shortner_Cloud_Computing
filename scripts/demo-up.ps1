# Opens everything needed for the demo. Run from the project folder:
#
#   .\scripts\demo-up.ps1
#
# Five windows appear: the app, Grafana, ArgoCD, a live pod list, and a load
# generator. Leave them all open. Close them when you are done.

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $PSScriptRoot

function Start-Window($title, $command) {
    Start-Process powershell -ArgumentList @(
        "-NoExit", "-Command",
        "`$host.UI.RawUI.WindowTitle = '$title'; $command"
    )
}

Start-Window "APP  :8080"     "kubectl port-forward -n url-shortener svc/url-shortener 8080:80"
Start-Window "GRAFANA  :3000" "kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80"
Start-Window "ARGOCD  :8081"  "kubectl port-forward -n argocd svc/argocd-server 8081:443"
Start-Window "PODS"           "kubectl get pods -n url-shortener -w"
Start-Window "LOAD"           "cd '$here'; .\scripts\loadgen.ps1 -BaseUrl http://localhost:8080"

Start-Sleep -Seconds 5

Write-Host ""
Write-Host "ArgoCD password (also copied to your clipboard):" -ForegroundColor Cyan
$pw = kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}"
$pw = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($pw))
$pw | Set-Clipboard
Write-Host "  $pw"

Write-Host ""
Write-Host "Checking the app..." -ForegroundColor Cyan
try {
    $health = Invoke-RestMethod http://localhost:8080/health -TimeoutSec 5
    Write-Host "  version $($health.version)" -ForegroundColor Green
    $short = Invoke-RestMethod http://localhost:8080/shorten -Method Post `
        -ContentType "application/json" `
        -Body '{"url":"https://www.wikipedia.org/wiki/Kubernetes"}'
    $code = curl.exe -s -o NUL -w "%{http_code}" $short.short_url
    if ($code -eq "302") {
        Write-Host "  shorten + redirect OK -> $($short.short_url)" -ForegroundColor Green
    } else {
        Write-Host "  redirect returned $code, expected 302" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  app not reachable yet - wait a few seconds and try http://localhost:8080" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Now open these tabs:" -ForegroundColor Cyan
Write-Host "  1  http://localhost:8080"
Write-Host "  2  http://localhost:3000                  admin / admin"
Write-Host "  3  https://localhost:8081                 admin / paste clipboard"
Write-Host "  4  https://github.com/codesughosh/URL_Shortner_Cloud_Computing/actions"
Write-Host "  5  https://github.com/codesughosh/URL_Shortner_Cloud_Computing-config/commits/main"
Write-Host ""
