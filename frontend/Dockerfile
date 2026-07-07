# 前端 Docker 镜像
# 使用多阶段构建：先构建 React 应用，再用 nginx 托管静态文件

# ===== 阶段1：构建 =====
FROM node:18-alpine AS builder

WORKDIR /app

# 复制依赖文件并安装
COPY package.json ./
# 明确安装所有依赖（包括 devDependencies）
RUN npm install --include=dev --registry=https://registry.npmmirror.com

# 复制源码并构建
COPY . .
# 使用 npx 确保能找到 vite 二进制文件
RUN npx vite build

# ===== 阶段2：生产环境 - Nginx 托管 =====
FROM nginx:alpine

# 复制构建产物到 nginx 目录
COPY --from=builder /app/dist /usr/share/nginx/html

# 复制自定义 nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 暴露端口
EXPOSE 80

# 启动 nginx
CMD ["nginx", "-g", "daemon off;"]
