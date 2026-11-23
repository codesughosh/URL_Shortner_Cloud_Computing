# Continuous traffic generator (Windows / PowerShell).
# Run in a spare terminal during the demo so the Grafana graphs stay alive.
#
#   .\scripts\loadgen.ps1 -BaseUrl http://localhost:8000 -ErrorPercent 10

param(
    [string]$BaseUrl = "http://localhost:8000",
    [int]$ErrorPercent = 10
)

Write-Host "Seeding a URL at $BaseUrl ..."
$body = @{ url = "https://example.com/demo" } | ConvertTo-Json
$resp = Invoke-RestMethod -Uri "$BaseUrl/shorten" -Method Post -Body $body -ContentType "application/json"
$code = $resp.code

Write-Host "Short code: $code"
Write-Host "Generating load ($ErrorPercent% errors). Ctrl-C to stop."

while ($true) {
    $target = if ((Get-Random -Maximum 100) -lt $ErrorPercent) { "$BaseUrl/nosuch" } else { "$BaseUrl/$code" }
    try {
        Invoke-WebRequest -Uri $target -MaximumRedirection 0 -ErrorAction SilentlyContinue | Out-Null
    } catch { }
    try {
        Invoke-WebRequest -Uri "$BaseUrl/health" -ErrorAction SilentlyContinue | Out-Null
    } catch { }
    Start-Sleep -Milliseconds 200
}
