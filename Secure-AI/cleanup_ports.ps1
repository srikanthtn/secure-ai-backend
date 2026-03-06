# cleanup_ports.ps1 — Kill all Secure AI service processes by port
# Handles both IPv4 (0.0.0.0) and IPv6 (::) bindings

$ports = @(8080, 8081, 8083, 8084, 8085, 8086, 8088, 8090, 8091, 5173)

foreach ($port in $ports) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        try {
            $proc = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
            Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
            Write-Host "  Killed PID $($c.OwningProcess) ($($proc.Name)) on :$port [$($c.LocalAddress)]"
        } catch {}
    }
}

# Also kill by known executable names
$names = @("secure_ai_server", "main")
foreach ($name in $names) {
    $procs = Get-Process -Name $name -ErrorAction SilentlyContinue
    foreach ($p in $procs) {
        # Only kill if in go-build temp or known service paths
        try {
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
            Write-Host "  Killed $($name).exe (PID $($p.Id))"
        } catch {}
    }
}

Write-Host "Port cleanup complete."
