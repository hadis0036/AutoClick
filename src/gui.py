"""图形界面模块 —— 窗口选择、参数配置、启停控制、实时日志。

依赖: tkinter (Python 内置)
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from config.schema import load_config, save_config
from src.window_manager import get_visible_windows, find_window_by_title, activate_window
from src.scheduler import Scheduler


class AutoClickApp:
    """自动点击程序主 GUI。"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("自动点击刷课助手")
        self.root.geometry("750x600")
        self.root.resizable(True, True)

        # 加载配置
        self.config = load_config()
        self.scheduler = None
        self._target_hwnd = None
        self._window_list = []
        self._filtered_indices = []  # listbox index → _window_list index

        self._build_ui()
        self._refresh_window_list()

    # ------------------------------------------------------------------ UI 构建
    def _build_ui(self):
        """构建界面布局。"""
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 顶部：窗口选择
        win_frame = ttk.LabelFrame(main_frame, text="目标窗口", padding=5)
        win_frame.pack(fill=tk.X, pady=(0, 5))

        top_row = ttk.Frame(win_frame)
        top_row.pack(fill=tk.X)
        ttk.Label(top_row, text="搜索:").pack(side=tk.LEFT)
        self._search_var = tk.StringVar()
        self._search_entry = ttk.Entry(top_row, textvariable=self._search_var, width=20)
        self._search_entry.pack(side=tk.LEFT, padx=5)
        self._search_entry.bind("<Return>", lambda e: self._filter_windows())
        ttk.Button(top_row, text="刷新", command=self._refresh_window_list).pack(side=tk.LEFT, padx=2)
        ttk.Button(top_row, text="激活选中窗口", command=self._activate_selected).pack(side=tk.LEFT, padx=2)

        # 窗口列表
        list_frame = ttk.Frame(win_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._win_listbox = tk.Listbox(list_frame, height=6,
                                        yscrollcommand=scrollbar.set,
                                        exportselection=False)
        self._win_listbox.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self._win_listbox.yview)
        self._win_listbox.bind("<<ListboxSelect>>", self._on_window_select)

        # 中部：参数配置
        param_frame = ttk.LabelFrame(main_frame, text="参数配置", padding=5)
        param_frame.pack(fill=tk.X, pady=5)

        params = [
            ("检测间隔(秒):", "poll_interval"),
            ("点击延迟(秒):", "click_delay"),
            ("匹配阈值:", "match_threshold"),
            ("最大循环(0=无限):", "max_cycles"),
        ]
        self._param_vars = {}
        for i, (label, key) in enumerate(params):
            row = ttk.Frame(param_frame)
            row.pack(fill=tk.X, pady=2)
            ttk.Label(row, text=label, width=18).pack(side=tk.LEFT)
            var = tk.StringVar(value=str(self.config[key]))
            self._param_vars[key] = var
            entry = ttk.Entry(row, textvariable=var, width=12)
            entry.pack(side=tk.LEFT)

        # 点击类型
        row = ttk.Frame(param_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="点击类型:", width=18).pack(side=tk.LEFT)
        self._click_type_var = tk.StringVar(value=self.config.get("click_type", "single"))
        ttk.Radiobutton(row, text="单击", variable=self._click_type_var,
                        value="single").pack(side=tk.LEFT)
        ttk.Radiobutton(row, text="双击", variable=self._click_type_var,
                        value="double").pack(side=tk.LEFT)

        # 调试模式
        self._debug_var = tk.BooleanVar(value=self.config.get("debug_mode", False))
        ttk.Checkbutton(row, text="调试", variable=self._debug_var).pack(side=tk.LEFT, padx=20)

        # 按钮行
        btn_row = ttk.Frame(param_frame)
        btn_row.pack(fill=tk.X, pady=5)
        ttk.Button(btn_row, text="应用配置", command=self._apply_config).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_row, text="保存配置", command=self._save_config).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_row, text="选择模板目录", command=self._select_template_dir).pack(side=tk.LEFT, padx=2)

        # 控制按钮
        ctrl_frame = ttk.Frame(main_frame)
        ctrl_frame.pack(fill=tk.X, pady=5)
        self._start_btn = ttk.Button(ctrl_frame, text="▶ 开始", command=self._start)
        self._start_btn.pack(side=tk.LEFT, padx=2)
        self._pause_btn = ttk.Button(ctrl_frame, text="⏸ 暂停", command=self._pause,
                                      state=tk.DISABLED)
        self._pause_btn.pack(side=tk.LEFT, padx=2)
        self._stop_btn = ttk.Button(ctrl_frame, text="⏹ 停止", command=self._stop,
                                     state=tk.DISABLED)
        self._stop_btn.pack(side=tk.LEFT, padx=2)

        # 状态标签
        self._status_var = tk.StringVar(value="就绪")
        ttk.Label(ctrl_frame, textvariable=self._status_var,
                  foreground="gray").pack(side=tk.RIGHT)

        # 底部：日志
        log_frame = ttk.LabelFrame(main_frame, text="运行日志", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 0))

        log_scroll = ttk.Scrollbar(log_frame)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._log_text = tk.Text(log_frame, height=12, state=tk.DISABLED,
                                  yscrollcommand=log_scroll.set)
        self._log_text.pack(fill=tk.BOTH, expand=True)
        log_scroll.config(command=self._log_text.yview)

        ttk.Button(main_frame, text="清空日志", command=self._clear_log).pack(anchor=tk.W, pady=2)

    # ------------------------------------------------------------------ 窗口操作
    def _refresh_window_list(self, filter_text=""):
        """刷新窗口列表。"""
        self._window_list = get_visible_windows()
        self._filtered_indices = []
        self._win_listbox.delete(0, tk.END)
        for i, (title, hwnd, rect) in enumerate(self._window_list):
            if filter_text and filter_text.lower() not in title.lower():
                continue
            w = rect[2] - rect[0]
            h = rect[3] - rect[1]
            self._win_listbox.insert(tk.END, f"{title}  [{w}x{h}]")
            self._filtered_indices.append(i)

    def _filter_windows(self):
        text = self._search_var.get()
        self._refresh_window_list(text)

    def _on_window_select(self, event):
        """选中窗口时记录句柄。"""
        sel = self._win_listbox.curselection()
        if sel:
            lb_idx = sel[0]
            if lb_idx < len(self._filtered_indices):
                real_idx = self._filtered_indices[lb_idx]
                self._target_hwnd = self._window_list[real_idx][1]
                title = self._window_list[real_idx][0]
                self._log(f"已选择窗口: {title}")

    def _activate_selected(self):
        """激活选中的窗口。"""
        if self._target_hwnd is None:
            messagebox.showinfo("提示", "请先在列表中选择一个窗口")
            return
        activate_window(self._target_hwnd)

    # ------------------------------------------------------------------ 参数操作
    def _apply_config(self):
        """将 GUI 输入同步到配置。"""
        try:
            for key in ("poll_interval", "click_delay", "match_threshold"):
                self.config[key] = float(self._param_vars[key].get())
            self.config["max_cycles"] = int(self._param_vars["max_cycles"].get())
        except ValueError as e:
            messagebox.showerror("参数错误", f"请输入有效数字: {e}")
            return
        self.config["click_type"] = self._click_type_var.get()
        self.config["debug_mode"] = self._debug_var.get()
        self._log("配置已应用")

    def _save_config(self):
        """保存配置到文件。"""
        self._apply_config()
        save_config(self.config)
        self._log("配置已保存到 config.yaml")

    def _select_template_dir(self):
        """选择模板目录。"""
        path = filedialog.askdirectory(title="选择模板图片目录")
        if path:
            self.config["template_dir"] = path
            self._log(f"模板目录已更改为: {path}")

    # ------------------------------------------------------------------ 控制操作
    def _start(self):
        """开始检测。"""
        if self._target_hwnd is None:
            messagebox.showinfo("提示", "请先在窗口列表中选择目标窗口")
            return

        self._apply_config()

        if self.scheduler is None or not self.scheduler.is_running:
            self.scheduler = Scheduler(
                config=self.config,
                hwnd=self._target_hwnd,
                log_callback=self._log,
                state_callback=self._on_state_change,
            )
            self.scheduler.start()
            self._update_buttons(running=True, paused=False)

    def _pause(self):
        """切换暂停/恢复。"""
        if self.scheduler is None:
            return
        if self.scheduler.is_paused:
            self.scheduler.resume()
            self._update_buttons(running=True, paused=False)
        else:
            self.scheduler.pause()
            self._update_buttons(running=True, paused=True)

    def _stop(self):
        """停止检测。"""
        if self.scheduler:
            self.scheduler.stop()
        self._update_buttons(running=False, paused=False)

    def _update_buttons(self, running: bool, paused: bool):
        """更新按钮和状态显示。"""
        if running:
            self._start_btn.config(state=tk.DISABLED)
            self._stop_btn.config(state=tk.NORMAL)
            self._pause_btn.config(state=tk.NORMAL)
            if paused:
                self._pause_btn.config(text="▶ 恢复")
                self._status_var.set("已暂停")
            else:
                self._pause_btn.config(text="⏸ 暂停")
                self._status_var.set("运行中")
        else:
            self._start_btn.config(state=tk.NORMAL)
            self._pause_btn.config(state=tk.DISABLED, text="⏸ 暂停")
            self._stop_btn.config(state=tk.DISABLED)
            self._status_var.set("就绪")

    def _on_state_change(self, cycle, running, paused):
        """调度器状态变化回调（在后台线程中调用）。"""
        self.root.after(0, lambda: self._refresh_state(cycle, running, paused))

    def _refresh_state(self, cycle, running, paused):
        if not running:
            self._update_buttons(running=False, paused=False)
        else:
            self._update_buttons(running=True, paused=paused)

    # ------------------------------------------------------------------ 日志
    def _log(self, msg: str):
        """写入日志。"""
        self._log_text.config(state=tk.NORMAL)
        self._log_text.insert(tk.END, msg + "\n")
        self._log_text.see(tk.END)
        self._log_text.config(state=tk.DISABLED)

    def _clear_log(self):
        """清空日志。"""
        self._log_text.config(state=tk.NORMAL)
        self._log_text.delete("1.0", tk.END)
        self._log_text.config(state=tk.DISABLED)


def launch():
    """启动 GUI 应用。"""
    root = tk.Tk()
    AutoClickApp(root)
    root.mainloop()
