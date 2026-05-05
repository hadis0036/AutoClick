"""图像检测模块 —— 截图 + 模板匹配定位播放按钮。

依赖: opencv-python, Pillow, numpy
"""

import os
import cv2
import numpy as np


def capture_window(hwnd=None, region=None):
    """截取指定窗口或区域。

    Args:
        hwnd: 窗口句柄。如果为 None，截取全屏。
        region: 屏幕区域 (left, top, right, bottom)。hwnd 优先。

    Returns:
        numpy 数组 (BGR 格式)，失败返回 None。
    """
    try:
        # 导入放这里避免循环依赖
        from PIL import ImageGrab

        if hwnd:
            from src.window_manager import get_window_rect
            rect = get_window_rect(hwnd)
            if rect is None:
                return None
            img = ImageGrab.grab(bbox=rect, all_screens=True)
        elif region:
            img = ImageGrab.grab(bbox=region, all_screens=True)
        else:
            img = ImageGrab.grab(all_screens=True)

        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def load_templates(template_dir: str) -> list:
    """从目录加载所有模板图片。

    Args:
        template_dir: 模板图片目录路径。

    Returns:
        [(name, template_mat), ...] 列表。
    """
    templates = []
    if not os.path.isdir(template_dir):
        return templates
    for fname in sorted(os.listdir(template_dir)):
        if fname.lower().endswith((".png", ".jpg", ".jpeg", ".bmp")):
            path = os.path.join(template_dir, fname)
            template = cv2.imread(path, cv2.IMREAD_COLOR)
            if template is not None:
                templates.append((fname, template))
    return templates


def find_button(screenshot, templates, threshold=0.8):
    """在截图中查找模板图片的位置。

    使用 OpenCV 模板匹配，支持缩放匹配以适配不同分辨率。

    Args:
        screenshot: 截图 (numpy BGR 数组)。
        templates: 模板列表 [(name, template), ...]。
        threshold: 匹配阈值 (0.0 ~ 1.0)。

    Returns:
        匹配度最高的结果，格式为 (center_x, center_y, confidence, template_name)。
        如果没有匹配返回 None。
    """
    if screenshot is None or not templates:
        return None

    best_match = None
    best_confidence = 0.0

    screen_gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)

    for name, template in templates:
        t_h, t_w = template.shape[:2]
        s_h, s_w = screenshot.shape[:2]

        # 模板比截图大则跳过
        if t_h > s_h or t_w > s_w:
            continue

        # 尝试多尺度匹配
        scales = [1.0, 0.9, 0.8, 1.1, 1.2]
        for scale in scales:
            new_w = int(t_w * scale)
            new_h = int(t_h * scale)
            if new_w < 10 or new_h < 10:
                continue
            if new_w > s_w or new_h > s_h:
                continue

            resized = cv2.resize(template, (new_w, new_h))
            t_gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

            result = cv2.matchTemplate(screen_gray, t_gray, cv2.TM_CCOEFF_NORMED)
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

            if max_val > best_confidence:
                best_confidence = max_val
                center_x = max_loc[0] + new_w // 2
                center_y = max_loc[1] + new_h // 2
                best_match = (center_x, center_y, max_val, name)

    if best_match and best_confidence >= threshold:
        return best_match
    return None


def save_debug_screenshot(screenshot, match_result, debug_dir="debug"):
    """调试模式：保存截图并标注匹配位置。

    Args:
        screenshot: 截图 (numpy BGR 数组)。
        match_result: find_button 的返回值。
        debug_dir: 调试输出目录。
    """
    import time
    os.makedirs(debug_dir, exist_ok=True)

    img = screenshot.copy()
    if match_result:
        cx, cy, conf, name = match_result
        # 画十字线
        cv2.drawMarker(img, (cx, cy), (0, 0, 255), cv2.MARKER_CROSS, 20, 2)
        cv2.putText(img, f"{name} {conf:.2f}", (cx + 10, cy - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    path = os.path.join(debug_dir, f"screenshot_{timestamp}.png")
    cv2.imwrite(path, img)
    return path
