@echo off
setlocal enabledelayedexpansion

echo ##################################################################
echo #                                                                #
echo #          SECURE AI: COMPLETE INTEGRATED SUITE                  #
echo #                                                                #
echo ##################################################################
echo.
echo PORT ASSIGNMENTS:
echo   :5173  -- Frontend (Vite)
echo   :8086  -- Secure AI Go Backend
echo   :8083  -- Local Inference Server (TinyLlama)
echo   :8084  -- LLM Watermarking Server
echo   :8085  -- Watermarking Python Backend
echo   :8088  -- Social Analyzer
echo   :8091  -- dEFENCE Security Service
echo   :8090  -- Agent Discovery Engine
echo.

pushd "%~dp0"

:: Load .env variables if present
if exist .env (
    echo Loading environment variables from .env...
    for /f "usebackq tokens=*" %%a in (".env") do (
        set "line=%%a"
        if "!line:~0,1!" neq "#" if "!line!" neq "" (
            set "%%a"
        )
    )
)

:: Cleanup: Run the PowerShell cleanup script (handles IPv4 + IPv6 port bindings)
echo Cleaning up existing services...
%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0cleanup_ports.ps1"
echo Waiting for ports to be released...
timeout /t 5 >nul


:: 1. Start Local Inference Server (Port 8083)
echo Starting Local Model Inference Server (Port 8083)...
start "Local-Inference" cmd /k "cd /d "%~dp0go-backend" && python local_inference_server.py"
timeout /t 5 >nul

:: 2. Start Secure AI Go Backend (Port 8081)
echo Starting Secure AI Go Backend (Port 8081)...
if "!BACKEND_PORT!"=="" set "BACKEND_PORT=8086"
start "SecureAI-Backend" cmd /k "cd /d "%~dp0go-backend" && go build -o secure_ai_server.exe main.go hf_client.go ollama_client.go prompt_builder.go payload_resolver.go && secure_ai_server.exe"

:: 3. Start LLM Watermarking Server (Port 8084)
echo Starting LLM Watermarking Go Server (Port 8084)...
start "Watermark-Go" cmd /k "cd /d "%~dp0llm-watermarking\server" && go run main.go"

:: 4. Start dEFENCE Security Service (Port 8091)
echo Starting dEFENCE Security Service (Port 8091)...
start "Defense-Service" cmd /k "cd /d "%~dp0dEFENCE-sYSTEM\security-service" && C:\Users\Hp\AppData\Local\Programs\Python\Python312\python.exe main.py"
timeout /t 2 >nul

:: 5. Start Social Analyzer (Port 8088)
echo Starting Social Analyzer (Port 8088)...
start "Social-Analyzer" cmd /k "cd /d "%~dp0social-analyzer" && go run ."
timeout /t 1 >nul

:: 6. Start Secure AI Frontend (Port 5173)
echo Starting Secure AI Frontend (Port 5173)...
start "SecureAI-Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

:: 7. Start Agent Discovery Engine (Port 8090)
echo Starting Agent Discovery Engine (Port 8090)...
start "Agent-Discovery" cmd /k "cd /d "%~dp0agent_discovery" && set DISCOVERY_PORT=8090 && python antimony_facade.py"

popd

echo.
echo ==================================================================
echo   SYSTEM IS NOW ONLINE!
echo.
echo   DASHBOARD  : http://localhost:5173
echo   API        : http://localhost:8086
echo   INFERENCE  : http://localhost:8083
echo   WATERMARK  : http://localhost:8084
echo   SOCIAL     : http://localhost:8088
echo   DEFENCE    : http://localhost:8091
echo   DISCOVERY  : http://localhost:8090
echo ==================================================================
echo.
pause

