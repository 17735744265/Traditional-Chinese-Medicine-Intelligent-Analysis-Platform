"""
一键启动脚本
============
自动执行：依赖检查 → 数据导入（如需）→ 启动服务

用法:
    python start.py              # 同时启动后端 + 前端
    python start.py backend      # 仅启动后端
    python start.py frontend     # 仅启动前端
    python start.py ingest       # 仅导入数据
"""
import subprocess
import sys
import os
import time

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))


def run(cmd, cwd=None, shell=True):
    """运行命令并实时输出"""
    return subprocess.run(cmd, cwd=cwd or PROJECT_DIR, shell=shell)


def check_deps():
    """检查关键依赖"""
    print("=" * 50)
    print("1/4 检查依赖...")
    missing = []
    for mod in ["fastapi", "uvicorn", "langgraph", "chromadb", "sentence_transformers",
                 "loguru", "requests", "openai"]:
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        print(f"  缺失依赖: {missing}")
        print("  正在安装...")
        run(f"{sys.executable} -m pip install -r requirements.txt -q")
    print("  依赖检查完成")


def check_data():
    """检查向量库数据"""
    print("=" * 50)
    print("2/4 检查向量库数据...")
    chroma_dir = os.path.join(PROJECT_DIR, "chroma_data")
    if not os.path.exists(chroma_dir):
        os.makedirs(chroma_dir, exist_ok=True)

    # 检查是否有数据（通过检查 sqlite 文件大小）
    db_file = os.path.join(chroma_dir, "chroma.sqlite3")
    if os.path.exists(db_file) and os.path.getsize(db_file) > 10000:
        print(f"  ChromaDB 已有数据")
    else:
        print("  向量库为空，正在导入数据...")
        run(f"{sys.executable} ingest.py")
    print("  数据检查完成")


def start_backend():
    """启动后端"""
    print("=" * 50)
    print("3/4 启动后端 (http://localhost:8000)...")
    print("  API 文档: http://localhost:8000/docs")
    print("  按 Ctrl+C 停止")
    print("=" * 50)
    run(f"{sys.executable} -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload")


def start_frontend():
    """启动前端"""
    print("=" * 50)
    print("4/4 启动前端 (http://localhost:3000)...")
    print("  按 Ctrl+C 停止")
    print("=" * 50)
    frontend_dir = os.path.join(PROJECT_DIR, "frontend")
    run("npx vite --host 0.0.0.0 --port 3000", cwd=frontend_dir)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"

    if mode == "ingest":
        check_deps()
        run(f"{sys.executable} ingest.py")
    elif mode == "backend":
        check_deps()
        check_data()
        start_backend()
    elif mode == "frontend":
        start_frontend()
    else:
        check_deps()
        check_data()
        print()
        print("提示: 请在两个终端分别运行:")
        print("  终端1: python start.py backend")
        print("  终端2: python start.py frontend")
        print()
        choice = input("是否在当前终端启动后端? [Y/n]: ").strip().lower()
        if choice != "n":
            start_backend()
