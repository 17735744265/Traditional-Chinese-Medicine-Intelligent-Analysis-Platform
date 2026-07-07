# ===== Docker镜像配置 =====
# 使用Python 3.10的官方 slim 镜像，体积较小且包含完整Python环境
FROM python:3.10-slim

# 设置工作目录为 /app
WORKDIR /app

# 不再需要安装gcc，现代Python包都有预编译wheel

# 先复制依赖文件，利用Docker缓存层加速构建
COPY requirements.txt .

# 安装Python依赖（使用阿里云镜像源，更稳定）
RUN pip install --no-cache-dir -r requirements.txt \
    -i https://mirrors.aliyun.com/pypi/simple/ \
    --trusted-host mirrors.aliyun.com \
    --timeout 120

# 复制项目所有文件到容器中
COPY . .

# 暴露FastAPI服务端口
EXPOSE 8000

# 启动命令：使用uvicorn运行main.py中的FastAPI应用
# --host 0.0.0.0: 监听所有网络接口（Docker容器内必须）
# --reload: 开发模式下启用热重载（生产环境去掉）
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
