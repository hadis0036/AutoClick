# 自动点击刷课助手

Windows 端自动点击工具，用于微信小程序课程视频的自动刷课。通过图像识别定位"继续播放"按钮并自动点击，直到课程全部播放完毕。

---

## 1. 功能需求

| 需求 | 说明 |
|------|------|
| 窗口选择 | 枚举系统可见窗口，支持按标题搜索和手动选择目标窗口 |
| 自动检测 | 定时截图，通过 OpenCV 模板匹配识别播放按钮 |
| 自动点击 | 检测到按钮后自动移动鼠标并执行单击/双击 |
| 循环控制 | 可配置检测间隔、点击延迟、最大循环次数 |
| 可配置 | 所有关键参数可通过 YAML 文件或 GUI 界面调整 |
| 可扩展 | 支持多模板匹配（不同样式的按钮），可适配不同课程窗口 |
| 安全机制 | 鼠标移至屏幕四角触发 PyAutoGUI FailSafe 紧急中断 |
| 调试模式 | 保存每次检测的截图并标注匹配位置，便于排查 |

---

## 2. 架构设计

### 2.1 技术栈

| 组件 | 技术 |
|------|------|
| 语言 | Python 3.x |
| GUI | tkinter（Python 内置） |
| 窗口操作 | pywin32 |
| 图像识别 | opencv-python（TM_CCOEFF_NORMED 模板匹配） |
| 自动化点击 | pyautogui |
| 配置存储 | YAML |

### 2.2 模块架构

```
                                 main.py
                            (程序入口 / 参数解析)
                                   |
              +--------------------+--------------------+
              v                    v                    v
         GUI 模式              CLI 模式              帮助/版本
        src/gui.py         main._run_cli()
              |                    |
              +----------+---------+
                         v
              +---------------------+
              |  src/scheduler.py   |
              |    (核心调度器)       |
              | 截图->检测->点击->等待 |
              +--+-------+------+---+
                 |       |      |
       +---------v---+   |  +--v----------+
       |window_manager|  |  |click_engine  |
       |  窗口枚举     |  |  |  鼠标点击     |
       |  激活/置顶    |  |  |  坐标转换     |
       |  位置获取     |  |  |  单击/双击    |
       +--------------+  |  +--------------+
                          |
               +----------v-----------+
               |   image_detector     |
               |   截图 (Pillow)       |
               |   模板加载            |
               |   OpenCV 多尺度匹配    |
               |   调试截图保存         |
               +----------------------+
                          |
               +----------v-----------+
               |   config/schema.py   |
               |   配置加载/校验/合并    |
               |   config/default.yaml |
               +----------------------+

### 2.3 主循环数据流

```
用户选择窗口 / 预设标题
       |
       v
  Scheduler.start()  --> 加载模板, 启动后台线程
       |
       v (后台线程循环)
  1) activate_window()     激活目标窗口 [window_manager]
  2) capture_window()      截取窗口画面   [image_detector]
  3) find_button()         模板匹配定位   [image_detector]
  4) click_at()            执行点击       [click_engine]
  5) sleep(poll_interval)  等待下轮检测
       |
       v (检测到按钮时)
  6) sleep(click_delay)    等待视频播放
       |
       v
  循环直到 max_cycles 或手动停止
```

### 2.4 目录结构

```
demo/
|-- main.py                   # 程序入口
|-- requirements.txt          # Python 依赖
|-- README.md                 # 本文档
|-- config/
|   |-- __init__.py
|   |-- default.yaml          # 默认配置
|   |-- schema.py             # 配置加载/校验
|-- src/
|   |-- __init__.py
|   |-- gui.py                # GUI 图形界面
|   |-- scheduler.py          # 调度器 (主循环)
|   |-- window_manager.py     # 窗口管理
|   |-- image_detector.py     # 图像检测
|   |-- click_engine.py       # 点击引擎
|-- templates/
    |-- README.txt            # 模板使用说明
```

---

## 3. 各模块函数详解

### 3.1 main.py -- 程序入口

| 函数 | 职责 |
|------|------|
| `main()` | 解析命令行参数 (`--cli`, `--config`, `--help`)，分发到 GUI 模式或 CLI 模式 |
| `_run_cli(custom_config_path)` | CLI 模式：加载配置 -> 按 `target_window_title` 查找窗口 -> 创建 Scheduler -> 阻塞等待 |

**命令行用法：**

| 命令 | 说明 |
|------|------|
| `python main.py` | 启动 GUI 界面 |
| `python main.py --config my.yaml` | 加载自定义配置启动 GUI |
| `python main.py --cli` | 无窗口模式，自动匹配 `config.yaml` 中的 `target_window_title` |
| `python main.py --help` | 显示帮助 |

---

### 3.2 config/schema.py -- 配置管理

| 函数 | 职责 |
|------|------|
| `_load_yaml(path)` | 加载 YAML 文件为 dict，文件不存在返回 `{}` |
| `_validate_and_merge(raw)` | 按 schema 校验每个字段的类型和取值范围，用默认值填补缺失项 |
| `load_config(custom_path=None)` | **主入口**：按优先级合并配置 -- 命令行指定 > 当前目录 config.yaml > default.yaml |
| `save_config(config, path=None)` | 将配置字典保存为 YAML（默认输出到 `./config.yaml`） |

**配置项 Schema：**

| 键 | 类型 | 默认值 | 范围 |
|----|------|--------|------|
| `poll_interval` | int/float | 5 | 0.5 ~ 300 |
| `click_delay` | int/float | 2 | 0.1 ~ 60 |
| `match_threshold` | float | 0.8 | 0.0 ~ 1.0 |
| `target_window_title` | str | "" | -- |
| `max_cycles` | int | 0 | 0 = 无限 |
| `click_type` | str | "single" | single / double |
| `template_dir` | str | "templates" | -- |
| `debug_mode` | bool | false | -- |

---

### 3.3 src/window_manager.py -- 窗口管理

**依赖：** pywin32 (win32gui, win32con)

| 函数 | 参数 | 返回值 | 职责 |
|------|------|--------|------|
| `get_visible_windows()` | 无 | `[(title, hwnd, rect), ...]` | 枚举所有可见窗口，过滤系统窗口和尺寸 < 200x150 的窗口 |
| `find_window_by_title(keyword)` | keyword: str | `(title, hwnd, rect)` 或 None | 按标题关键字（忽略大小写）查找第一个匹配窗口 |
| `activate_window(hwnd)` | hwnd: 窗口句柄 | bool | 恢复最小化窗口并置顶（SetForegroundWindow） |
| `get_window_rect(hwnd)` | hwnd: 窗口句柄 | `(left, top, right, bottom)` 或 None | 获取窗口屏幕坐标 |
| `get_window_client_rect(hwnd)` | hwnd: 窗口句柄 | `(left, top, right, bottom)` 或 None | 获取窗口客户区屏幕坐标 |

### 3.4 src/image_detector.py -- 图像检测

**依赖：** opencv-python, Pillow, numpy

| 函数 | 参数 | 返回值 | 职责 |
|------|------|--------|------|
| `capture_window(hwnd, region)` | hwnd（优先）, region | BGR numpy 数组 或 None | 截取指定窗口或屏幕区域 |
| `load_templates(template_dir)` | 目录路径 | `[(name, mat), ...]` | 加载目录下所有 png/jpg/jpeg/bmp 图片 |
| `find_button(screenshot, templates, threshold)` | 截图, 模板列表, 阈值 | `(cx, cy, conf, name)` 或 None | **核心算法**：多模板 + 多尺度模板匹配 |
| `save_debug_screenshot(screenshot, result, debug_dir)` | 截图, 匹配结果, 输出目录 | 文件路径 | 保存标注十字线和置信度的调试图片 |

**find_button 匹配算法：**
1. 将截图转为灰度图
2. 对每个模板遍历 5 个缩放比例 (1.0, 0.9, 0.8, 1.1, 1.2)
3. 使用 `cv2.matchTemplate()` + `TM_CCOEFF_NORMED` 进行滑动窗口匹配
4. 取所有模板 * 所有尺度中置信度最高者
5. 置信度 >= threshold 返回结果，否则返回 None

---

### 3.5 src/click_engine.py -- 点击引擎

**依赖：** pyautogui

| 函数 | 参数 | 返回值 | 职责 |
|------|------|--------|------|
| `click_at(x, y, click_type)` | x, y: 屏幕坐标; click_type: "single"/"double" | bool | 移动鼠标到屏幕绝对坐标并点击 |
| `click_relative_to_window(hwnd, rel_x, rel_y, click_type)` | hwnd: 窗口句柄; rel_x/rel_y: 窗口内相对坐标 | bool | 窗口相对坐标 -> 屏幕坐标后点击 |

**安全机制：**
- `pyautogui.FAILSAFE = True` -- 鼠标快速移到屏幕左上角触发异常，立即中断所有操作
- `pyautogui.PAUSE = 0.1` -- 每个 pyautogui 动作后自动暂停 0.1s

---

### 3.6 src/scheduler.py -- 核心调度器

**依赖：** threading, 以及 window_manager / image_detector / click_engine 三个模块

| 方法 | 职责 |
|------|------|
| `__init__(config, hwnd, log_callback, state_callback)` | 初始化：保存配置和窗口句柄，设置回调函数 |
| `log(msg)` | 格式化输出带时间戳的日志（通过回调或 print） |
| `start()` | 加载模板 -> 标记 `_running = True` -> 启动 daemon 线程执行 `_run_loop` |
| `pause()` | 设置 `_paused = True`，主循环进入睡眠等待 |
| `resume()` | 设置 `_paused = False`，主循环继续执行 |
| `stop()` | 设置 `_running = False`，主循环退出 |
| `_load_templates()` | 从配置的 `template_dir` 加载所有模板图片 |
| `_run_loop()` | **主循环**（在线程中运行） |

**`_run_loop()` 完整流程：**

```
while self._running:
    +-- if _paused -> sleep(0.5) -> continue
    |
    +-- cycle += 1; 检查 max_cycles 限制
    |
    +-- activate_window(hwnd)              # window_manager
    +-- sleep(0.3)
    +-- screenshot = capture_window(hwnd)  # image_detector
    +-- if screenshot is None -> sleep(poll) -> continue
    |
    +-- result = find_button(screenshot, templates, threshold)  # image_detector
    +-- if debug_mode -> save_debug_screenshot()
    |
    +-- if result found:
    |     cx, cy, conf, name = result
    |     rect = get_window_rect(hwnd)     # 获取窗口最新位置
    |     screen_x = rect[0] + cx          # 截图坐标 -> 屏幕坐标
    |     screen_y = rect[1] + cy
    |     click_at(screen_x, screen_y)     # click_engine
    |     sleep(click_delay)               # 等待视频播放
    |
    +-- 分段等待 poll_interval 秒 (每 0.5s 检查 _running/_paused)
    |
    +-- 循环结束 -> 重置状态 -> 通知回调
```

> **关键设计：** 等待 `poll_interval` 时分段 sleep(0.5) 而非一次 sleep(poll)，确保暂停/停止操作可及时响应。

### 3.7 src/gui.py -- 图形界面

**依赖：** tkinter（Python 内置）

| 方法 | 职责 |
|------|------|
| `__init__(root)` | 初始化界面，加载配置，构建 UI，刷新窗口列表 |
| `_build_ui()` | 构建四大区域：窗口选择区、参数配置区、控制按钮区、日志区 |
| `_refresh_window_list(filter_text)` | 枚举窗口 -> 更新 Listbox，维护 `_filtered_indices` 索引映射 |
| `_filter_windows()` | 按搜索框内容过滤窗口列表 |
| `_on_window_select(event)` | Listbox 选中事件 -> 通过 `_filtered_indices` 查找到正确的窗口 HWND |
| `_activate_selected()` | "激活选中窗口"按钮 -> 调用 `activate_window()` |
| `_apply_config()` | 读取 GUI 控件值 -> 类型转换 -> 更新 `self.config` |
| `_save_config()` | 保存当前配置到 `config.yaml` |
| `_select_template_dir()` | 打开文件夹对话框，更换模板目录 |
| `_start()` | 创建 Scheduler 实例 -> `start()` 启动后台线程 |
| `_pause()` | 暂停/恢复切换 -> 更新按钮文字和状态 |
| `_stop()` | 调用 `scheduler.stop()` -> 恢复按钮状态 |
| `_update_buttons(running, paused)` | 统一管理三个按钮的启用/禁用状态和文字 |
| `_on_state_change(cycle, running, paused)` | 调度器回调（后台线程）-> 通过 `root.after(0, ...)` 回到 UI 线程 |
| `_log(msg)` | 线程安全地追加日志到 Text 控件 |
| `launch()` | 模块入口函数，创建 `tk.Tk()` 并启动主循环 |

**界面布局示意：**

```
+----------------------------------------------------+
|  自动点击刷课助手                                     |
+-- 目标窗口 -----------------------------------------+
|  搜索: [__________] [刷新] [激活选中窗口]             |
|  +-----------------------------------------------+  |
|  | 微信读书    [1200 x 800]                      |  |
|  | 记事本      [600 x 400]                        |  |
|  +-----------------------------------------------+  |
+- 参数配置 ------------------------------------------+
|  检测间隔(秒): [5]    点击延迟(秒): [2]              |
|  匹配阈值:     [0.8]  最大循环(0=无限): [0]          |
|  点击类型: (*) 单击 ( ) 双击   调试 [ ]              |
|  [应用配置] [保存配置] [选择模板目录]                  |
+- 控制 ----------------------------------------------+
|  [> 开始] [|| 暂停] [_ 停止]                就绪    |
+- 运行日志 ------------------------------------------+
|  [19:00:01] 开始检测循环                             |
|  [19:00:01] --- 第 1 次检测 ---                      |
|  [19:00:02] 检测到按钮 play_button.png (0.87)        |
|  [19:00:02] 点击屏幕坐标 (960, 540)                  |
|  [19:00:02] 点击完成，等待 2 秒                       |
|  [19:00:04] 等待 5 秒后进行下次检测...               |
|  [19:00:09] --- 第 2 次检测 ---                      |
|  [19:00:10] 未检测到按钮（阈值=0.8）                  |
+----------------------------------------------------+
```

---

## 4. 运行指南

### 4.1 环境要求

- Windows 10 / 11
- Python 3.8+
- 依赖包见 `requirements.txt`

### 4.2 安装步骤

```bash
# 1. 进入项目目录
cd D:\My\project\demo

# 2. 安装依赖
pip install -r requirements.txt
```

### 4.3 准备模板

1. 打开微信小程序课程页面，找到"继续播放"按钮
2. 使用截图工具（如 `Win + Shift + S`）截取按钮区域
3. 保存到 `templates/` 目录，命名为 `play_button.png`（或其他名称）
4. 可以保存多个不同样式的按钮截图，程序会逐一尝试匹配

### 4.4 启动程序

```bash
python main.py
```

### 4.5 操作流程

1. 在"目标窗口"列表中搜索并选中微信小程序窗口
2. （可选）调整参数：检测间隔、匹配阈值等
3. 点击 **开始** 按钮
4. 程序自动循环检测并点击，日志区实时显示运行状态
5. 点击 **暂停** 可临时暂停，**恢复** 继续
6. 点击 **停止** 结束运行

### 4.6 调优建议

| 问题 | 调整方向 |
|------|----------|
| 按钮检测不到 | 降低 `match_threshold` 到 0.75；确保模板截图贴紧按钮边缘 |
| 误检测到其他区域 | 提高 `match_threshold` 到 0.85；裁剪更精准的模板 |
| 视频较长，重复点击 | 增大 `click_delay` 到 5~8 秒 |
| 窗口切换频繁，遗漏检测 | 减小 `poll_interval` 到 2~3 秒 |
| 排查匹配效果 | 开启调试模式，查看 `debug/` 目录的标注截图 |

### 4.7 应急停止

将鼠标快速移动到**屏幕左上角** (0, 0) 附近，触发 PyAutoGUI FailSafe 机制，程序立即中断所有操作。

---

## 5. 扩展指南

### 5.1 适配新窗口/新课程

1. **更换窗口**：在窗口列表中选择新目标即可
2. **更换按钮样式**：截取新按钮图片放入 `templates/` 目录
3. **增加模板**：添加多个模板文件（不同大小、颜色状态），程序自动尝试最佳匹配

### 5.2 添加新的检测策略

在 `src/image_detector.py` 中 `find_button()` 函数可以扩展：
- 添加 OCR 文字识别（检测"继续播放"文字）
- 添加颜色检测（检测播放图标的特定颜色）
- 添加机器学习模型进行更鲁棒的检测

### 5.3 CLI 模式自动运行

1. 编辑 `config.yaml` 设置 `target_window_title: "微信"`
2. 运行 `python main.py --cli`
3. 程序自动查找匹配窗口并开始工作，无需手动操作
