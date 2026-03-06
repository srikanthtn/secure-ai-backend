# Red Team Lab — Unified Startup Script
# This script launches the Go Backend, Python Attacker, and Vite Frontend.

Write-Host "🚀 Starting LLM Red Team Lab..." -ForegroundColor Cyan

# Use LiteralPath to handle hyphens and spaces correctly
$root = (Get-Item -LiteralPath ".").FullName

# 1. Kill any existing processes on ports 8081 and 5173
Write-Host "🧹 Cleaning up existing processes..." -ForegroundColor Gray
$ports = @(8081, 5173)
foreach ($port in $ports) {
    try {
        $procId = (netstat -ano | Select-String ":$port" | Where-Object { $_ -match "LISTENING" } | ForEach-Object { ($_ -split '\s+')[-1] } | Select-Object -First 1)
        if ($procId) {
            Stop-Process -Id $procId -Force
            Write-Host "   Stopped process on port $port (PID: $procId)"
        }
    } catch {}
}

# 2. Start Go Backend in a new window
Write-Host "📦 Launching Go Backend..." -ForegroundColor Green
$goPath = Join-Path $root "go-backend"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location -LiteralPath '$goPath'; `$env:PORT='8081'; go run ." -WindowStyle Normal

# 3. Start Vite Frontend in a new window
Write-Host "🎨 Launching React Frontend..." -ForegroundColor Blue
$fePath = Join-Path $root "frontend"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location -LiteralPath '$fePath'; npm run dev" -WindowStyle Normal

Write-Host "✅ Environment is now LIVE!" -ForegroundColor Yellow
Write-Host "👉 Lab: http://localhost:5173"
Write-Host "👉 API: http://localhost:8081"
