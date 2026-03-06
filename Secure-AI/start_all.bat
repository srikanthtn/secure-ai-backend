@echo off
echo 🚀 Starting LLM Red Team Lab (Unified Launcher)...

:: Kill existing processes
echo 🧹 Cleaning up ports 8081 and 5173...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8081 ^| findstr LISTENING') do taskkill /f /pid %%a 2>nul
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :5173 ^| findstr LISTENING') do taskkill /f /pid %%a 2>nul

:: Launch Backend
echo 📦 Launching Go Backend...
start "RedTeam-Backend" cmd /k "cd go-backend && set PORT=8081 && go run ."

:: Launch Frontend
echo 🎨 Launching React Frontend...
start "RedTeam-Frontend" cmd /k "cd frontend && npm run dev"

echo.
echo ✅ Environment is now ACTIVE!
echo 👉 Lab Dashboard: http://localhost:5173
echo.
echo Note: The DeepTeam scan will trigger automatically once you open the page.
pause
