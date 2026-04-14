#!/usr/bin/env python
"""
API 启动脚本 - 床位暗池检测系统

使用 uvicorn 启动 FastAPI 应用，支持 --reload 参数。
"""
import argparse
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import uvicorn

from src.config import get_config


def main():
    parser = argparse.ArgumentParser(
        description="启动床位暗池检测系统 API 服务",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/run_api.py                    # 使用默认配置启动
  python scripts/run_api.py --reload          # 启用热重载
  python scripts/run_api.py --port 9000       # 指定端口
  python scripts/run_api.py --host 0.0.0.0    # 指定监听地址
        """,
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="启用热重载（开发模式）",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=None,
        help="监听地址（默认从配置读取）",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="监听端口（默认从配置读取）",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default=None,
        choices=["debug", "info", "warning", "error", "critical"],
        help="日志级别（默认从配置读取）",
    )

    args = parser.parse_args()

    # 加载配置
    config = get_config()

    # 确定监听参数
    host = args.host or "0.0.0.0"
    port = args.port or config.api_port
    log_level = args.log_level or config.log_level.lower()

    print(f"=" * 50)
    print(f"床位暗池检测系统 API")
    print(f"=" * 50)
    print(f"监听地址: {host}:{port}")
    print(f"日志级别: {log_level}")
    print(f"热重载: {'启用' if args.reload else '禁用'}")
    print(f"数据目录: {config.data_dir}")
    print(f"=" * 50)

    # 启动 uvicorn
    uvicorn.run(
        "src.api.main:app",
        host=host,
        port=port,
        reload=args.reload,
        log_level=log_level,
    )


if __name__ == "__main__":
    main()