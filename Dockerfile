# ===== Docker镜像配置 =====
# 使用Python 3.11的官方 slim 镜像（更稳定，包管理源更新）
FROM python:3.11-slim

# 设置工作目录为 /app
WORKDIR /app

# 不再需要安装gcc，现代Python包都有预编译wheel

# 先复制依赖文件，利用Docker缓存层加速构建
# 这样只有 requirements.txt 变化时才重新安装依赖
COPY requirements.txt .

# 安装Python依赖
# --no-cache-dir: 不缓存下载包，减小镜像体积
# -i: 使用清华镜像源，加速国内下载
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 复制项目所有文件到容器中
COPY . .

# 暴露FastAPI服务端口
EXPOSE 8000

# 健康检查：定期检测服务是否存活
HEALTHCHECK --interval=30s --timeout=5s --retries=3 --start-period=10s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# 启动命令：使用uvicorn运行main.py中的FastAPI应用
# --host 0.0.0.0: 监听所有网络接口（Docker容器内必须）
# --reload: 开发模式下启用热重载（生产环境去掉）
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
