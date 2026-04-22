#!/bin/bash

# ========================================================================================
# Python 应用 Docker 部署脚本
#
# 使用方法:
#   sh deploy.sh start         - 构建镜像并启动容器
#   sh deploy.sh stop          - 停止并移除容器
#   sh deploy.sh healthcheck   - 检查应用健康状况
#   sh deploy.sh clear         - 清理本地项目和Docker的无用文件
# ========================================================================================

## --- 配置 ---
# 请根据你的项目修改这些变量
DOCKER_IMAGE_NAME="spotter-aegis-perf"
DOCKER_IMAGE_TAG=$(date "+%Y%m%d%H%M%S")
CONTAINER_NAME="spotter-aegis-perf"

# 端口映射: 将主机的端口映射到容器的端口
HOST_PORT="8091"
CONTAINER_PORT="8091" # 此端口必须与 Dockerfile 中的 EXPOSE 一致

# 本地日志目录
LOG_DIR="logs"


## --- 函数 ---

# 构建 Docker 镜像
build_image() {
    echo "=> 正在构建 Docker 镜像: ${DOCKER_IMAGE_NAME}:${DOCKER_IMAGE_TAG}..."
    docker build -t "${DOCKER_IMAGE_NAME}:${DOCKER_IMAGE_TAG}" .
    # $? 用于检查上一条命令的退出状态，0 表示成功
    if [ $? -ne 0 ]; then
        echo "❌ Docker 镜像构建失败。"
        exit 1
    fi
}

# 启动容器
start_container() {
    # 启动前，先检查并移除已存在的同名容器，避免冲突
    echo "=> 正在检查是否存在旧的容器..."
    EXISTING_CONTAINER=$(docker ps -aq -f name=^/${CONTAINER_NAME}$)
    if [ ! -z "$EXISTING_CONTAINER" ]; then
        echo "=> 发现旧容器，正在停止并移除..."
        docker stop $CONTAINER_NAME
        docker rm $CONTAINER_NAME
    fi

    # 构建最新的 Docker 镜像
    build_image

    echo "=> 正在以主机网络模式启动新容器: ${CONTAINER_NAME}..."
    # 使用 -d 在后台运行容器
    docker run -d \
        --name ${CONTAINER_NAME} \
        --net=host \
        "${DOCKER_IMAGE_NAME}:${DOCKER_IMAGE_TAG}"

    echo "✅ 容器启动成功！"
    echo "   服务直接监听在主机端口: http://localhost:${CONTAINER_PORT} (主机模式)"
    echo "   使用 'sh deploy.sh healthcheck' 来检查应用状态。"
}

# 停止并删除容器
stop_container() {
    echo "=> 正在查找容器: ${CONTAINER_NAME}..."
    EXISTING_CONTAINER=$(docker ps -aq -f name=^/${CONTAINER_NAME}$)
    if [ -z "$EXISTING_CONTAINER" ]; then
        echo "=> 容器 ${CONTAINER_NAME} 未运行。"
        return
    fi

    echo "=> 正在停止容器..."
    docker stop ${CONTAINER_NAME}
    echo "=> 正在移除容器..."
    docker rm ${CONTAINER_NAME}
    echo "✅ 容器已成功停止并移除。"
}

# 健康检查
health_check() {
    echo "=> 正在对 http://localhost:${HOST_PORT} 执行健康检查..."
    # 注意: 此功能假设你的 Python 应用 (如 Flask/FastAPI) 提供了一个 '/health' 路由
    # 该路由在应用正常时返回 200 状态码
    STATUS_CODE=$(curl -s -o /dev/null -w "%{http_code}" -m 5 http://localhost:${HOST_PORT}/)
    
    if [ "$STATUS_CODE" -ne "000" ]; then
        echo "✅ 健康检查通过 (HTTP 200)。服务在端口 ${HOST_PORT} 上已启动并响应。"
    else
        echo "❌ 健康检查失败 (HTTP ${STATUS_CODE})。服务未在端口 ${HOST_PORT} 上启动或无响应。"
    fi
}

# 清理无用文件
clear_artifacts() {
    echo "=> 正在清理本地项目文件..."
    # 1. 清理本地日志文件
    if [ -d "$LOG_DIR" ]; then
        rm -rf "$LOG_DIR"
        echo "  - 已删除日志目录: ${LOG_DIR}"
    fi

    # 2. 清理 Python 缓存文件
    find . -type d -name "__pycache__" -exec rm -r {} +
    echo "  - 已删除所有 __pycache__ 目录。"

    echo "=> 正在清理无用的 Docker 镜像..."
    # 3. 清理悬空 (dangling) 的 Docker 镜像，这些镜像是构建过程中产生的无用中间层
    docker image prune -f
    echo "✅ 清理完成。"
}


## --- 主逻辑 ---
# 解析用户输入的命令
case "$1" in
    start)
        start_container
        ;;
    stop)
        stop_container
        ;;
    healthcheck)
        health_check
        ;;
    clear)
        clear_artifacts
        ;;
    *)
        echo "用法: $0 {start|stop|healthcheck|clear}"
        exit 1
        ;;
esac

exit 0