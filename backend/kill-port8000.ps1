# Kill all Python processes on port 8000
$ErrorActionPreference = 'SilentlyContinue'
$pids = netstat -ano | Select-String ":8000.*LISTENING" | ForEach-Object { ($_ -split '\s+')[4] } | Sort-Object -Unique
foreach ($pid in $pids) {
    if ($pid -and $pid -ne '0') {
        Write-Host "Killing PID: $pid"
        Stop-Process -Id $pid -Force
    }
}
Write-Host "Done!"
