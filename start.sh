#!/usr/bin/env bash
# 生产启动脚本（Railway / 云服务器通用）
set -e
PORT="${PORT:-5000}"
echo "Starting MGBX on port $PORT ..."
exec gunicorn -b 0.0.0.0:"$PORT" --threads 4 --access-logfile - app:app
