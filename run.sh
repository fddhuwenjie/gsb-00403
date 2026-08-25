#!/usr/bin/env bash
# ============================================================
# 学生成绩管理系统 - 跨平台一键运行脚本
# 兼容 macOS / Linux / Windows (Git Bash / MSYS2 / WSL)
# ============================================================

set -e

# ---- 颜色定义 ----
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# ---- 工具函数 ----
info()    { echo -e "${BLUE}[INFO]${NC}  $*"; }
success() { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*"; }

# ---- 检测操作系统 ----
detect_os() {
    case "$(uname -s)" in
        Darwin*)  OS="macOS"   ;;
        Linux*)   OS="Linux"   ;;
        MINGW*|MSYS*|CYGWIN*) OS="Windows" ;;
        *)        OS="Unknown" ;;
    esac
    info "检测到操作系统: ${CYAN}${OS}${NC}"
}

# ---- 检测并安装 Python ----
ensure_python() {
    # 尝试多种 Python 命令名
    if command -v python3 &>/dev/null; then
        PYTHON_CMD="python3"
    elif command -v python &>/dev/null; then
        PYTHON_CMD="python"
    elif command -v py &>/dev/null; then
        PYTHON_CMD="py"
    else
        PYTHON_CMD=""
    fi

    if [ -n "$PYTHON_CMD" ]; then
        PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
        success "Python 已安装: ${CYAN}${PYTHON_VERSION}${NC} (命令: ${PYTHON_CMD})"
        return 0
    fi

    warn "未检测到 Python，正在尝试自动安装..."

    case "$OS" in
        macOS)
            if command -v brew &>/dev/null; then
                info "使用 Homebrew 安装 Python..."
                brew install python3
                PYTHON_CMD="python3"
            else
                warn "未检测到 Homebrew，先安装 Homebrew..."
                /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
                brew install python3
                PYTHON_CMD="python3"
            fi
            ;;
        Linux)
            if command -v apt-get &>/dev/null; then
                info "使用 apt 安装 Python..."
                sudo apt-get update && sudo apt-get install -y python3 python3-pip python3-venv
                PYTHON_CMD="python3"
            elif command -v yum &>/dev/null; then
                info "使用 yum 安装 Python..."
                sudo yum install -y python3 python3-pip
                PYTHON_CMD="python3"
            elif command -v dnf &>/dev/null; then
                info "使用 dnf 安装 Python..."
                sudo dnf install -y python3 python3-pip
                PYTHON_CMD="python3"
            elif command -v pacman &>/dev/null; then
                info "使用 pacman 安装 Python..."
                sudo pacman -Sy --noconfirm python python-pip
                PYTHON_CMD="python3"
            else
                error "无法自动安装 Python，请手动安装后重试"
                exit 1
            fi
            ;;
        Windows)
            error "Windows 环境下请手动安装 Python:"
            echo "  下载地址: https://www.python.org/downloads/"
            echo "  安装时请勾选 'Add Python to PATH'"
            echo "  或使用 winget: winget install Python.Python.3.12"
            exit 1
            ;;
        *)
            error "不支持的操作系统，请手动安装 Python"
            exit 1
            ;;
    esac

    if command -v $PYTHON_CMD &>/dev/null; then
        success "Python 安装完成"
    else
        error "Python 安装失败，请手动安装"
        exit 1
    fi
}

# ---- 检测并安装 pip ----
ensure_pip() {
    if $PYTHON_CMD -m pip --version &>/dev/null; then
        success "pip 已就绪"
        return 0
    fi

    warn "pip 未安装，正在安装..."
    $PYTHON_CMD -m ensurepip --upgrade 2>/dev/null || {
        curl -sS https://bootstrap.pypa.io/get-pip.py | $PYTHON_CMD
    }
    success "pip 安装完成"
}

# ---- 安装项目依赖 ----
install_dependencies() {
    local REQ_FILE="$SCRIPT_DIR/backend/requirements.txt"
    if [ ! -f "$REQ_FILE" ]; then
        error "未找到 requirements.txt: $REQ_FILE"
        exit 1
    fi
    info "正在安装 Python 依赖..."
    $PYTHON_CMD -m pip install -r "$REQ_FILE" --quiet 2>/dev/null || \
    $PYTHON_CMD -m pip install -r "$REQ_FILE"
    success "依赖安装完成"
}

# ---- 检测 Docker ----
check_docker() {
    if command -v docker &>/dev/null && command -v docker-compose &>/dev/null; then
        return 0
    elif command -v docker &>/dev/null && docker compose version &>/dev/null 2>&1; then
        return 0
    fi
    return 1
}

# ---- Docker 模式运行 ----
run_docker() {
    info "正在以 Docker 模式启动..."
    cd "$SCRIPT_DIR"
    if docker compose version &>/dev/null 2>&1; then
        docker compose up --build -d
    else
        docker-compose up --build -d
    fi
    echo ""
    success "启动成功！请在浏览器中访问:"
    echo -e "  ${CYAN}http://localhost:8000${NC}"
    echo ""
}

# ---- 本地模式运行 ----
run_local() {
    info "正在以本地模式启动..."
    cd "$SCRIPT_DIR/backend"
    $PYTHON_CMD main.py
}

# ---- 显示菜单 ----
show_menu() {
    echo ""
    echo -e "${CYAN}========================================${NC}"
    echo -e "${CYAN}   学生成绩管理系统 - 启动菜单${NC}"
    echo -e "${CYAN}========================================${NC}"
    echo ""
    echo "  1) 本地直接运行 (推荐首次使用)"
    if check_docker; then
        echo "  2) Docker 容器运行"
    else
        echo -e "  2) Docker 容器运行 ${YELLOW}(未检测到 Docker)${NC}"
    fi
    echo "  3) 仅安装依赖"
    echo "  0) 退出"
    echo ""
    echo -n "请选择 [0-3]: "
}

# ============================================================
# 主流程
# ============================================================
main() {
    echo ""
    echo -e "${CYAN}╔══════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}║   学生成绩管理系统 - 一键运行脚本       ║${NC}"
    echo -e "${CYAN}╚══════════════════════════════════════════╝${NC}"
    echo ""

    # 获取脚本所在目录（兼容各种调用方式）
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

    # 步骤 1: 检测操作系统
    detect_os

    # 步骤 2: 检测 Python
    ensure_python

    # 步骤 3: 检测 pip
    ensure_pip

    # 步骤 4: 显示菜单
    show_menu
    read -r choice

    case "$choice" in
        1)
            install_dependencies
            echo ""
            run_local
            ;;
        2)
            if check_docker; then
                run_docker
            else
                error "Docker 未安装。请先安装 Docker:"
                case "$OS" in
                    macOS)  echo "  brew install --cask docker" ;;
                    Linux)  echo "  curl -fsSL https://get.docker.com | sh" ;;
                    Windows) echo "  下载: https://www.docker.com/products/docker-desktop/" ;;
                esac
                exit 1
            fi
            ;;
        3)
            install_dependencies
            success "依赖安装完成，可以运行了！"
            ;;
        0)
            info "已退出"
            exit 0
            ;;
        *)
            error "无效选项"
            exit 1
            ;;
    esac
}

main "$@"
