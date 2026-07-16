# Test Intelligence API
try {
    $r = Invoke-WebRequest -Uri 'http://localhost:8000/api/intelligence/status' -UseBasicParsing -TimeoutSec 10
    Write-Host "Intelligence Status: $($r.StatusCode)"
} catch {
    Write-Host "Intelligence Status Error: $($_.Exception.Response.StatusCode.value__)"
}

# Test Alerts from-log (correct path)
try {
    $r = Invoke-WebRequest -Uri 'http://localhost:8000/api/alerts/from-log' -UseBasicParsing -TimeoutSec 10
    Write-Host "Alerts from-log: $($r.StatusCode)"
} catch {
    Write-Host "Alerts from-log Error: $($_.Exception.Response.StatusCode.value__)"
}

# Test Data-lake summary (correct path)
try {
    $r = Invoke-WebRequest -Uri 'http://localhost:8000/api/data-lake/summary' -UseBasicParsing -TimeoutSec 10
    Write-Host "Data-lake summary: $($r.StatusCode)"
} catch {
    Write-Host "Data-lake summary Error: $($_.Exception.Response.StatusCode.value__)"
}

# Test Data-lake prices
try {
    $r = Invoke-WebRequest -Uri 'http://localhost:8000/api/data-lake/prices' -UseBasicParsing -TimeoutSec 10
    Write-Host "Data-lake prices: $($r.StatusCode)"
} catch {
    Write-Host "Data-lake prices Error: $($_.Exception.Response.StatusCode.value__)"
}
