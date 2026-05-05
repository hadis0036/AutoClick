"""点击引擎模块 —— 执行鼠标移动和点击操作。

依赖: pyautogui
"""

import time
import pyautogui

# 安全设置：移动到角落可触发 PyAutoGUI 的 FailSafe 中断
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1


def click_at(x, y, click_type="single"):
    """在指定屏幕坐标执行点击。

    Args:
        x: 屏幕 X 坐标。
        y: 屏幕 Y 坐标。
        click_type: "single" 或 "double"。

    Returns:
        成功返回 True，失败返回 False。
    """
    try:
        pyautogui.moveTo(x, y, duration=0.2)
        time.sleep(0.05)
        if click_type == "double":
            pyautogui.doubleClick()
        else:
            pyautogui.click()
        return True
    except pyautogui.FailSafeException:
        raise
    except Exception:
        return False


def click_relative_to_window(hwnd, rel_x, rel_y, click_type="single"):
    """在窗口内的相对坐标处点击。

    Args:
        hwnd: 窗口句柄。
        rel_x: 相对于窗口左上角的 X 偏移。
        rel_y: 相对于窗口左上角的 Y 偏移。
        click_type: "single" 或 "double"。

    Returns:
        成功返回 True，失败返回 False。
    """
    from src.window_manager import get_window_rect
    rect = get_window_rect(hwnd)
    if rect is None:
        return False
    abs_x = rect[0] + rel_x
    abs_y = rect[1] + rel_y
    return click_at(abs_x, abs_y, click_type)
