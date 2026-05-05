"""调度器模块 —— 主循环逻辑：截图→检测→点击→等待。

协调 window_manager, image_detector, click_engine 三个模块，
提供暂停/恢复/停止控制和日志回调。
"""

import time
import threading
import datetime


class Scheduler:
    """定时检测与点击调度器。

    Attributes:
        config: 配置字典。
        hwnd: 目标窗口句柄。
        _running: 是否正在运行。
        _paused: 是否暂停。
        _cycle: 当前循环计数。
        _log_callback: 日志回调函数 func(msg: str)。
        _state_callback: 状态回调函数 func(cycle, running, paused)。
    """

    def __init__(self, config: dict, hwnd, log_callback=None, state_callback=None):
        self.config = config
        self.hwnd = hwnd
        self._running = False
        self._paused = False
        self._cycle = 0
        self._log_callback = log_callback
        self._state_callback = state_callback
        self._thread = None
        self._templates = []

    def log(self, msg: str):
        """记录日志。"""
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        full_msg = f"[{ts}] {msg}"
        if self._log_callback:
            self._log_callback(full_msg)
        else:
            print(full_msg)

    def _update_state(self):
        """通知状态变化。"""
        if self._state_callback:
            self._state_callback(self._cycle, self._running, self._paused)

    def _load_templates(self):
        """加载模板图片。"""
        from src.image_detector import load_templates
        template_dir = self.config.get("template_dir", "templates")
        self._templates = load_templates(template_dir)
        if not self._templates:
            self.log(f"警告: 模板目录 '{template_dir}' 中未找到模板图片")
        else:
            self.log(f"已加载 {len(self._templates)} 个模板: "
                     f"{', '.join(n for n, _ in self._templates)}")

    def _run_loop(self):
        """主循环，在独立线程中执行。"""
        from src.image_detector import capture_window, find_button, save_debug_screenshot
        from src.click_engine import click_at
        from src.window_manager import activate_window

        self._cycle = 0
        poll = self.config.get("poll_interval", 5)
        click_delay = self.config.get("click_delay", 2)
        threshold = self.config.get("match_threshold", 0.8)
        click_type = self.config.get("click_type", "single")
        max_cycles = self.config.get("max_cycles", 0)
        debug_mode = self.config.get("debug_mode", False)

        self.log("开始检测循环")
        self._update_state()

        while self._running:
            if self._paused:
                time.sleep(0.5)
                continue

            self._cycle += 1
            self.log(f"--- 第 {self._cycle} 次检测 ---")
            self._update_state()

            # 检查最大循环次数
            if max_cycles > 0 and self._cycle > max_cycles:
                self.log(f"已达到最大循环次数 {max_cycles}，停止运行")
                self._running = False
                break

            try:
                # 激活目标窗口
                activate_window(self.hwnd)
                time.sleep(0.3)

                # 截图
                screenshot = capture_window(hwnd=self.hwnd)
                if screenshot is None:
                    self.log("截图失败，跳过本次检测")
                    time.sleep(poll)
                    continue

                # 检测按钮
                result = find_button(screenshot, self._templates, threshold)

                if debug_mode:
                    save_debug_screenshot(screenshot, result)

                if result:
                    cx, cy, conf, name = result
                    self.log(f"检测到按钮 '{name}' 位置({cx}, {cy}) 置信度({conf:.2f})")

                    # 将截图坐标转为屏幕坐标
                    from src.window_manager import get_window_rect
                    rect = get_window_rect(self.hwnd)
                    if rect:
                        screen_x = rect[0] + cx
                        screen_y = rect[1] + cy
                        self.log(f"点击屏幕坐标 ({screen_x}, {screen_y})")
                        try:
                            click_at(screen_x, screen_y, click_type)
                        except Exception:
                            self.log("点击触发 FailSafe 安全中断")
                            break
                        self.log(f"点击完成，等待 {click_delay} 秒")
                        time.sleep(click_delay)
                    else:
                        self.log("无法获取窗口位置")
                else:
                    self.log(f"未检测到按钮（阈值={threshold}）")

            except Exception as e:
                self.log(f"检测异常: {e}")

            # 等待下一次检测
            self.log(f"等待 {poll} 秒后进行下次检测...")
            # 分割等待以便响应暂停/停止
            elapsed = 0
            while elapsed < poll and self._running and not self._paused:
                time.sleep(0.5)
                elapsed += 0.5

        self._cycle = 0
        self.log("检测循环结束")
        self._update_state()

    def start(self):
        """启动调度循环（后台线程）。"""
        if self._running:
            self.log("程序已在运行中")
            return
        self._running = True
        self._paused = False
        self._load_templates()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def pause(self):
        """暂停检测。"""
        if not self._running:
            return
        self._paused = True
        self.log("已暂停")
        self._update_state()

    def resume(self):
        """恢复检测。"""
        if not self._running:
            return
        self._paused = False
        self.log("已恢复")
        self._update_state()

    def stop(self):
        """停止检测。"""
        if not self._running:
            return
        self._running = False
        self._paused = False
        self.log("正在停止...")
        self._update_state()

    @property
    def is_running(self):
        return self._running

    @property
    def is_paused(self):
        return self._paused

    @property
    def cycle(self):
        return self._cycle
