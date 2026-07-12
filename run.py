#!/usr/bin/env python3
"""LLM Gomoku Duel - 统一启动入口"""

import argparse
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description="LLM 五子棋对战")
    parser.add_argument("--mode", choices=["web", "cli"], default="web",
                        help="web: FastAPI 前端 | cli: 命令行对战")
    parser.add_argument("--host", default="0.0.0.0",
                        help="Web 服务 IP 地址 (默认: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8501,
                        help="Web 服务端口号 (默认: 8501)")
    args, unknown = parser.parse_known_args()

    if args.mode == "cli":
        from main import main as cli_main
        sys.argv = [sys.argv[0]] + unknown
        cli_main()
    else:
        subprocess.run([
            "uvicorn", "web_app:app",
            "--host", args.host,
            "--port", str(args.port),
        ] + unknown)


if __name__ == "__main__":
    main()
