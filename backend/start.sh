#!/bin/bash
# ============================================================
# 学生成绩管理系统 - Docker 容器启动脚本
# 启动虚拟显示 -> VNC -> noVNC -> Qt应用
# ============================================================

set -e

echo "=========================================="
echo "  学生成绩管理系统 - 启动中..."
echo "=========================================="

# 1. 启动 Xvfb 虚拟显示 (分辨率 1280x800, 24位色深)
echo "[1/4] 启动虚拟显示 Xvfb..."
Xvfb :99 -screen 0 1280x800x24 -ac +extension GLX +render -noreset &
sleep 2

# 2. 启动 x11vnc (无密码, 监听 5900 端口)
echo "[2/4] 启动 VNC 服务 x11vnc..."
x11vnc -display :99 -nopw -listen 0.0.0.0 -xkb -ncache 10 -forever -shared &
sleep 1

# 3. 启动 noVNC (websockify 代理 VNC, 监听 6080 端口)
echo "[3/4] 启动 noVNC Web 代理..."
websockify --web /usr/share/novnc/ 6080 localhost:5900 &
sleep 1

# 4. 启动 Qt 应用
echo "[4/4] 启动学生成绩管理系统..."
echo "=========================================="
echo "  浏览器访问: http://localhost:6080"
echo "=========================================="

# 设置显示环境变量
export DISPLAY=:99
export QT_QPA_PLATFORM=xcb

# 启动应用 (前台运行，保持容器不退出)
cd /app
exec python main.py
