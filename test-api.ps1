$r = Invoke-WebRequest -Uri 'http://localhost:8000/api/intelligence/status' -UseBasicParsing -TimeoutSec 10
Write-Host "Intelligence Status: $($r.StatusCode)"

$r2 = Invoke-WebRequest -Uri 'http://localhost:8000/api/alerts/from-log' -UseBasicParsing -TimeoutSec 10
Write-Host "Alerts from-log: $($r2.StatusCode)"

$r3 = Invoke-WebRequest -Uri 'http://localhost:8000/api/data-lake/summary' -UseBasicParsing -TimeoutSec 10
Write-Host "Data-lake summary: $($r3.StatusCode)"
