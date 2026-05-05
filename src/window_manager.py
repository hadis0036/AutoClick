"""窗口管理模块 —— 枚举、选择、激活目标窗口。

依赖: pywin32, pygetwindow
"""

import win32gui
import win32con


def get_visible_windows():
    """返回所有可见窗口列表，每项为 (title, hwnd, rect)。

    rect 格式: (left, top, right, bottom)
    """
    windows = []

    def callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return True
        title = win32gui.GetWindowText(hwnd).strip()
        if not title:
            return True
        # 排除自身和系统窗口
        if title in ("", "Program Manager", "Windows Input Experience"):
            return True
        try:
            rect = win32gui.GetWindowRect(hwnd)
        except Exception:
            return True
        w = rect[2] - rect[0]
        h = rect[3] - rect[1]
        # 过滤过小的窗口（最小 200x150）
        if w < 200 or h < 150:
            return True
        windows.append((title, hwnd, rect))
        return True

    win32gui.EnumWindows(callback, None)
    return windows


def find_window_by_title(keyword: str):
    """按标题关键字查找窗口，返回第一个匹配的 (title, hwnd, rect)。"""
    for title, hwnd, rect in get_visible_windows():
        if keyword.lower() in title.lower():
            return (title, hwnd, rect)
    return None


def activate_window(hwnd):
    """激活并前置目标窗口。

    Args:
        hwnd: 窗口句柄。

    Returns:
        成功返回 True，失败返回 False。
    """
    try:
        # 恢复最小化的窗口
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        # 置顶
        win32gui.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def get_window_rect(hwnd):
    """获取窗口当前屏幕坐标 (left, top, right, bottom)。"""
    try:
        return win32gui.GetWindowRect(hwnd)
    except Exception:
        return None


def get_window_client_rect(hwnd):
    """获取窗口客户区屏幕坐标 (left, top, right, bottom)。"""
    try:
        # 获取客户区相对于窗口的坐标
        client_rect = win32gui.GetClientRect(hwnd)  # (0, 0, w, h)
        # 将 (0,0) 映射到屏幕坐标
        pt = win32gui.ClientToScreen(hwnd, (0, 0))
        w = client_rect[2] - client_rect[0]
        h = client_rect[3] - client_rect[1]
        return (pt[0], pt[1], pt[0] + w, pt[1] + h)
    except Exception:
        return None
