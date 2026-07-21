"""
实时日志查看工具
===============
用法:
    python logs.py          # 实时监控今日日志（Ctrl+C 退出）
    python logs.py -n 30    # 显示最近 30 行
    python logs.py -a       # 显示今日全部日志
"""
import sys
import os
import time
from datetime import date

# 强制 stdout 为 UTF-8，解决 Windows GBK 控制台无法输出 emoji 的问题
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")


def get_today_log():
    """获取今日日志文件路径"""
    today = date.today().strftime("%Y-%m-%d")
    return os.path.join(LOG_DIR, f"app_{today}.log")


def tail_follow(filepath, poll_interval=0.5):
    """类似 tail -f：打开文件并持续输出新行"""
    if not os.path.exists(filepath):
        print(f"[logs] 等待日志文件创建: {filepath}")
        while not os.path.exists(filepath):
            time.sleep(1)

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        # 跳到文件末尾
        f.seek(0, 2)
        print(f"[logs] 实时监控中: {filepath} (Ctrl+C 退出)")
        print("-" * 80)

        while True:
            line = f.readline()
            if line:
                # 渲染一行（strip + 截断过长行）
                row = line.rstrip("\n").rstrip("\r")
                sys.stdout.write(row + "\n")
                sys.stdout.flush()
            else:
                time.sleep(poll_interval)


def tail_last_n(filepath, n=30):
    """显示最近 N 行"""
    if not os.path.exists(filepath):
        print(f"[logs] 日志文件不存在: {filepath}")
        return

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    for line in lines[-n:]:
        sys.stdout.write(line.rstrip("\n").rstrip("\r") + "\n")


if __name__ == "__main__":
    log_path = get_today_log()
    args = sys.argv[1:]

    if "-n" in args:
        idx = args.index("-n")
        n = int(args[idx + 1]) if idx + 1 < len(args) else 30
        tail_last_n(log_path, n=n)
    elif "-a" in args:
        tail_last_n(log_path, n=10**9)  # 显示全部
    else:
        tail_follow(log_path)
