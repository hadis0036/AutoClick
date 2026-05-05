"""配置加载、校验与合并模块。

从 default.yaml 读取默认配置，支持用户自定义配置文件覆盖。
"""

import os
import yaml

_DEFAULT_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "default.yaml")

# 配置项定义：(键, 类型, 默认值, 最小值, 最大值)
_CONFIG_SCHEMA = [
    ("poll_interval", (int, float), 5, 0.5, 300),
    ("click_delay", (int, float), 2, 0.1, 60),
    ("match_threshold", float, 0.8, 0.0, 1.0),
    ("target_window_title", str, "", None, None),
    ("max_cycles", int, 0, 0, None),  # 0 = 无限
    ("click_type", str, "single", None, None),
    ("template_dir", str, "templates", None, None),
    ("debug_mode", bool, False, None, None),
]


def _load_yaml(path):
    """加载 YAML 文件，返回字典。文件不存在返回空字典。"""
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data if data else {}


def _validate_and_merge(raw: dict) -> dict:
    """根据 schema 校验并合并配置。"""
    config = {}
    for key, expected_type, default, lo, hi in _CONFIG_SCHEMA:
        value = raw.get(key, default)
        # 类型检查
        if not isinstance(value, expected_type):
            value = default
        # 范围检查
        if lo is not None and value < lo:
            value = lo
        if hi is not None and value > hi:
            value = hi
        # click_type 枚举检查
        if key == "click_type" and value not in ("single", "double"):
            value = "single"
        config[key] = value
    return config


def load_config(custom_path: str = None) -> dict:
    """加载配置。

    优先级：命令行指定 > 当前目录 config.yaml > default.yaml

    Args:
        custom_path: 用户指定的自定义配置文件路径。

    Returns:
        校验后的配置字典。
    """
    default_raw = _load_yaml(_DEFAULT_CONFIG_PATH)
    config = _validate_and_merge(default_raw)

    # 尝试加载项目根目录的 config.yaml
    root_config = _load_yaml(os.path.join(os.getcwd(), "config.yaml"))
    if root_config:
        config = _validate_and_merge({**config, **root_config})

    # 命令行指定的配置文件优先级最高
    if custom_path:
        custom_raw = _load_yaml(custom_path)
        if custom_raw:
            config = _validate_and_merge({**config, **custom_raw})

    return config


def save_config(config: dict, path: str = None):
    """保存当前配置到文件。

    Args:
        config: 配置字典。
        path: 目标路径，默认为当前目录的 config.yaml。
    """
    if path is None:
        path = os.path.join(os.getcwd(), "config.yaml")
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(config, f, allow_unicode=True, default_flow_style=False)
