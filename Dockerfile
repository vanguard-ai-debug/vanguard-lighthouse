# 使用一个包含 Python 的官方镜像作为基础
FROM registry.cn-hangzhou.aliyuncs.com/spotter/python:3.11.10_qa_perf

# 设置时区为中国标准时间
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# --- 安装依赖 ---
# 首先复制依赖描述文件，利用 Docker 的层缓存机制
COPY requirements.txt ./
COPY package.json ./
COPY package-lock.json ./

# 安装 Python 依赖
RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple/ \
  && pip install --no-cache-dir -r requirements.txt

# 复制 node_modules
COPY node_modules ./

# 安装 Node.js 依赖
#RUN npm config set registry https://registry.npmmirror.com \
#  && npm install --progress=true

# 安装 Chrome
# RUN npm config set registry https://registry.npmmirror.com \
#   && npm run install-chrome --progress=true

# --- 复制应用代码 ---
COPY . .


# --- 暴露端口 ---
EXPOSE 8091

# --- 定义容器启动命令 ---
CMD ["python", "application.py"]