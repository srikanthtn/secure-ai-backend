#!/bin/bash
set -e

# Render.com provides a dynamic PORT environment variable. We substitute it in the nginx config
export PORT="${PORT:-10000}"
envsubst '${PORT}' < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf

echo "Starting all Secure-AI integrated services internally via Supervisord (exposing port ${PORT})..."
/usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf
