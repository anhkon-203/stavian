# Test Intelligence API with full response
$r = Invoke-WebRequest -Uri 'http://localhost:8000/api/intelligence/status' -UseBasicParsing -TimeoutSec 10
Write-Host "Intelligence Status Response:"
Write-Host $r.Content
Write-Host ""
Write-Host "Status Code: $($r.StatusCode)"

Write-Host ""
Write-Host "---"
Write-Host ""

$r2 = Invoke-WebRequest -Uri 'http://localhost:8000/api/data-lake/summary' -UseBasicParsing -TimeoutSec 10
Write-Host "Data-lake Summary Response:"
Write-Host $r2.Content
