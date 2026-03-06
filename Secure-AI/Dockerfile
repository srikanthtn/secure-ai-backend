# Stage 1: Build Frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# Stage 2: Build Go binaries
FROM golang:1.22-bullseye AS go-builder
WORKDIR /app
COPY go-backend /app/go-backend
COPY llm-watermarking /app/llm-watermarking
COPY social-analyzer /app/social-analyzer

WORKDIR /app/go-backend
RUN go build -o secure_ai_server main.go hf_client.go ollama_client.go prompt_builder.go payload_resolver.go

WORKDIR /app/llm-watermarking/server
# Some Go projects might lack go.mod, use GOPATH/modules loosely
RUN go mod init watermark || true
RUN go mod tidy || true
RUN go build -o watermark_server main.go

WORKDIR /app/social-analyzer
RUN go build -o social_analyzer_server .

# Stage 3: Final Environment
FROM python:3.12-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    nginx \
    supervisor \
    curl \
    gettext-base \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy all directories to preserve exact relative paths
COPY python-redteam /app/python-redteam
COPY dEFENCE-sYSTEM /app/dEFENCE-sYSTEM
COPY agent_discovery /app/agent_discovery
COPY System-Prompt /app/System-Prompt
COPY Prompts /app/Prompts
COPY Plutonium-Attacker /app/Plutonium-Attacker
COPY go-backend /app/go-backend
COPY llm-watermarking /app/llm-watermarking
COPY social-analyzer /app/social-analyzer
COPY *.json *.csv ./

# Install Python requirements cleanly
RUN pip install --no-cache-dir requests fastapi uvicorn pydantic python-dotenv flask transformers torch torchvision torchaudio
RUN pip install --no-cache-dir -r /app/dEFENCE-sYSTEM/security-service/requirements.txt || true
RUN pip install --no-cache-dir -r /app/agent_discovery/requirements.txt || true
RUN pip install --no-cache-dir -r /app/python-redteam/requirements.txt || true

# Copy compiled Go Binaries
COPY --from=go-builder /app/go-backend/secure_ai_server /app/go-backend/secure_ai_server
COPY --from=go-builder /app/llm-watermarking/server/watermark_server /app/llm-watermarking/server/watermark_server
COPY --from=go-builder /app/social-analyzer/social_analyzer_server /app/social-analyzer/social_analyzer_server
RUN chmod +x /app/go-backend/secure_ai_server /app/llm-watermarking/server/watermark_server /app/social-analyzer/social_analyzer_server

# Copy Frontend Dist
COPY --from=frontend-builder /app/frontend/dist /usr/share/nginx/html

# Setup Nginx, Supervisor, and Start Script
COPY nginx.conf.template /etc/nginx/nginx.conf.template
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY start_render.sh /app/start_render.sh
RUN chmod +x /app/start_render.sh

# Provide dummy env var if local inference doesn't start
ENV BACKEND_PORT=8086

CMD ["/app/start_render.sh"]
