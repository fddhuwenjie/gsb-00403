FROM python:3.9-slim

# ============================================================
# 学生成绩管理系统 - Dockerfile
# 使用 Xvfb + x11vnc + noVNC 实现浏览器访问 Qt 桌面应用
# 支持 ARM64 和 X86_64 架构
# ============================================================

# 设置国内镜像源 (清华源)
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources 2>/dev/null || \
    sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list 2>/dev/null || true

# 安装系统依赖：Qt运行环境 + 虚拟显示 + VNC + noVNC
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Qt / X11 运行依赖
    libgl1 \
    libegl1 \
    libxcb-xinerama0 \
    libxcb-icccm4 \
    libxcb-image0 \
    libxcb-keysyms1 \
    libxcb-render-util0 \
    libxcb-xfixes0 \
    libxcb-shape0 \
    libxcb-cursor0 \
    libxkbcommon-x11-0 \
    libdbus-1-3 \
    libfontconfig1 \
    libglib2.0-0 \
    libxcb-xkb1 \
    # 虚拟显示与 VNC
    xvfb \
    x11vnc \
    # noVNC 及其依赖
    novnc \
    websockify \
    # 中文字体支持
    fonts-wqy-microhei \
    fonts-wqy-zenhei \
    # 工具
    curl \
    procps \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 先拷贝依赖文件，利用 Docker 缓存
COPY requirements.txt .

# 安装 Python 依赖 (使用清华镜像源)
RUN pip install --no-cache-dir -i https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple \
    --trusted-host mirrors.tuna.tsinghua.edu.cn \
    -r requirements.txt

# 拷贝应用代码
COPY . .

# 创建数据目录
RUN mkdir -p /app/data /app/exports

# 拷贝启动脚本并赋予执行权限
COPY start.sh /start.sh
RUN chmod +x /start.sh

# 暴露 noVNC 端口
EXPOSE 6080

# 设置环境变量
ENV DISPLAY=:99
ENV QT_QPA_PLATFORM=xcb
ENV PYTHONUNBUFFERED=1
ENV LC_ALL=C.UTF-8
ENV LANG=C.UTF-8

# 启动入口
CMD ["/start.sh"]
