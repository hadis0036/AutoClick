"""自动点击刷课助手 —— 程序入口。

用法:
    python main.py                    # 启动 GUI
    python main.py --config my.yaml   # 使用自定义配置文件启动 GUI
    python main.py --cli              # 命令行模式（使用 config.yaml 中的 target_window_title）
"""

import sys
import os

# 确保项目根目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    custom_config = None
    cli_mode = False

    # 简单参数解析
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--config" and i + 1 < len(args):
            custom_config = args[i + 1]
            i += 2
        elif args[i] == "--cli":
            cli_mode = True
            i += 1
        elif args[i] in ("-h", "--help"):
            print(__doc__)
            return
        else:
            print(f"未知参数: {args[i]}")
            print(__doc__)
            return

    if cli_mode:
        _run_cli(custom_config)
    else:
        from src.gui import launch
        launch()


def _run_cli(custom_config_path=None):
    """命令行模式：自动查找窗口并运行调度器。"""
    from config.schema import load_config
    from src.window_manager import find_window_by_title

    config = load_config(custom_config_path)
    target_title = config.get("target_window_title", "")

    if not target_title:
        print("错误: CLI 模式需要在配置中设置 target_window_title")
        print("或使用不带 --cli 参数启动 GUI 模式手动选择窗口")
        return

    print(f"查找窗口: {target_title}")
    result = find_window_by_title(target_title)
    if result is None:
        print(f"未找到包含 '{target_title}' 的窗口")
        return

    title, hwnd, rect = result
    print(f"已找到窗口: {title}")

    from src.scheduler import Scheduler
    scheduler = Scheduler(config=config, hwnd=hwnd)
    scheduler.start()

    try:
        while scheduler.is_running:
            import time
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n收到中断信号，正在停止...")
        scheduler.stop()
        print("已停止")


if __name__ == "__main__":
    main()
