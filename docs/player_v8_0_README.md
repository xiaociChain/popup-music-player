# 弹窗音乐演奏器 V8.0 正式版 — 完整技术文档

> **歌曲**：《人是猫》（洛天依原创）  
> **日期**：2026-08-16  
> **文件**：`player_v8_0.py`（82KB，约 2050 行）  
> **运行命令**：`python F:\tranffg\player_v8_0.py`

---

## 目录

1. [项目概述](#1-项目概述)
2. [版本演进历史](#2-版本演进历史)
3. [V8.0 正式版核心特性](#3-v80-正式版核心特性)
4. [系统架构](#4-系统架构)
5. [配置常量详解](#5-配置常量详解)
6. [乐器 → 声音映射表](#6-乐器--声音映射表)
7. [声音 → 窗口类型映射](#7-声音--窗口类型映射)
8. [弹窗位置计算系统](#8-弹窗位置计算系统)
9. [MV 视频播放器（mpv 外部进程）](#9-mv-视频播放器mpv-外部进程)
10. [声音引擎](#10-声音引擎)
11. [人声播放器](#11-人声播放器)
12. [GUI 控制面板](#12-gui-控制面板)
13. [依赖与环境](#13-依赖与环境)
14. [文件清单](#14-文件清单)
15. [已知问题与解决方案](#15-已知问题与解决方案)

---

## 1. 项目概述

本项目将歌曲《人是猫》的 MIDI 伴奏用 **Windows 系统声音** 弹奏出来，配合 **MV 视频**（全屏静音 2.1 倍速播放）和 **人声**（50% 音量），在屏幕上弹出原生 Windows 窗口作为可视化效果。

每个音符触发一个原生 Windows 弹窗（使用 `pywin32` 创建），窗口显示乐器名、音符名、频率等信息，配合系统声音播放。弹窗位置根据乐器类型和音高进行数学计算，形成动态的视觉演奏效果。

### 核心功能

| 功能 | 描述 |
|------|------|
| 伴奏弹奏 | 用 Windows 系统 WAV 声音替换 MIDI 乐器 |
| 人声播放 | 自动裁剪前导静音，与伴奏同步 |
| MV 视频 | mpv 全屏静音 2.1 倍速循环播放 |
| 弹窗可视化 | 原生 Windows 窗口，350×190，19px 字体 |
| 实时声音更换 | GUI 下拉列表，运行中更换乐器声音 |
| 音量调节 | 乐器/人声独立音量控制 |

---

## 2. 版本演进历史

| 版本 | 日期 | 核心改动 |
|------|------|----------|
| V7.1 | 2026-08-14 | pywin32 原生窗口 + SetTimer 自动销毁 + 系统图标 + LOGFONT 中文字体 |
| V7.1.1 | 2026-08-14 | 音高映射 + 乐器分区错开 + 格子阵打击乐 |
| V7.1.2 | 2026-08-14 | 放大窗口 + 70~80秒自由随机时段 |
| V7.1.3 | 2026-08-15 | 数学错开5模式 + 区域交换 + 随机装饰窗口 + 打击乐抖动 |
| V7.1.4 | 2026-08-15 | MV视频区域避让 |
| V7.1.5 | 2026-08-15 | 窗口 350×190 + 字体 19px |
| V7.1.6 | 2026-08-15 | ffpyplayer 视频播放（内部时钟同步） |
| V7.1.7 | 2026-08-15 | mpv 外部进程视频播放 + 同步启动 + 路径自动搜索 |
| V7.1.8 | 2026-08-16 | 视频倍速微调（GUI 输入框，小数点后5位） |
| **V8.0** | **2026-08-16** | **正式版：全屏视频 + 2.1倍速 + 乐器拉满 + 人声50% + 移除避让** |

---

## 3. V8.0 正式版核心特性

### 3.1 视频配置

| 参数 | 值 | 说明 |
|------|-----|------|
| 播放器 | mpv（外部进程） | 独立渲染线程，不受 Tkinter 阻塞 |
| 倍速 | 2.1 | `--speed=2.10000` |
| 全屏 | 是 | `--fullscreen` |
| 静音 | 是 | `--no-audio` |
| 循环 | 无限 | `--loop-file=inf` |
| 置顶 | 是 | `--ontop` |
| 无边框 | 是 | `--no-border` |
| 避让区域 | 无 | 弹窗自由覆盖在视频上方 |

### 3.2 音量配置

| 参数 | 值 | 说明 |
|------|-----|------|
| 乐器总音量 | 1.0（100%） | `MASTER_VOLUME = 1.0` |
| 人声音量 | 0.5（50%） | `VOCALS_VOLUME = 0.5` |

### 3.3 弹窗配置

| 参数 | 值 |
|------|-----|
| 窗口尺寸 | 350×190 像素 |
| 字体大小 | 19px |
| 字体名称 | Microsoft YaHei |
| 自动关闭 | 0.8 秒 |
| 最大窗口数 | 120 |
| 视频避让 | 已移除（全屏模式） |

---

## 4. 系统架构

```
┌──────────────────────────────────────────────┐
│              Player (主控制器)                 │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  │
│  │ Tkinter  │  │  事件    │  │  进度条   │  │
│  │ GUI面板  │  │  调度器  │  │  状态显示 │  │
│  └──────────┘  └────┬─────┘  └───────────┘  │
│                     │                        │
│     ┌───────────────┼───────────────┐        │
│     ▼               ▼               ▼        │
│ ┌────────┐  ┌────────────┐  ┌────────────┐  │
│ │Sound   │  │VocalsPlayer│  │MVVideoPlayer│  │
│ │Engine  │  │(pydub)     │  │(mpv子进程) │  │
│ │(pygame)│  └────────────┘  └────────────┘  │
│ └────────┘                                   │
│                     │                        │
│                     ▼                        │
│ ┌─────────────────────────────────────────┐  │
│ │       Win32PopupManager (工作线程)       │  │
│ │  ┌──────────┐  ┌──────────┐            │  │
│ │  │ 窗口创建  │  │ 位置计算  │            │  │
│ │  │ (win32gui)│  │ (5种模式) │            │  │
│ │  └──────────┘  └──────────┘            │  │
│ └─────────────────────────────────────────┘  │
└──────────────────────────────────────────────┘
```

### 线程模型

| 线程 | 职责 |
|------|------|
| 主线程 | Tkinter 事件循环 + 事件调度 + GUI 更新 |
| 弹窗工作线程 | win32gui 消息泵 + 窗口创建/销毁 |
| mpv 进程 | 独立进程，视频解码渲染（完全脱离 Python） |

---

## 5. 配置常量详解

### 5.1 文件路径

```python
MEDIA_DIR = r"C:\Windows\Media"                    # 系统声音目录
MIDI_JSON_PATH = r"F:\tranffg\midi_analysis.json"  # MIDI 分析结果
VOCALS_PATH = r"D:\FFOutput\人是猫_人声.wav"        # 原始人声
VOCALS_TRIMMED_PATH = r"F:\tranffg\vocals_trimmed.wav"  # 裁剪后的人声
MV_VIDEO_PATH = r"C:\Users\liuenci\Downloads\...\人是猫.mp4"  # MV 视频
MPV_PATH = r"C:\Users\liuenci\Downloads\Compressed\...\mpv.exe"  # mpv 播放器
LOG_PATH = r"F:\tranffg\player_v8_0.log"           # 日志文件
```

### 5.2 音量与倍速

```python
MV_VIDEO_SPEED = 2.10000    # 视频倍速（2.1 倍）
VOCALS_VOLUME = 0.5          # 人声音量（50%）
MASTER_VOLUME = 1.0          # 乐器总音量（拉满）
```

### 5.3 弹窗参数

```python
POPUP_TIMEOUT_MS = 800       # 窗口自动关闭时间（0.8 秒）
POPUP_WIDTH = 350             # 窗口宽度
POPUP_HEIGHT = 190            # 窗口高度
MAX_POPUPS = 120             # 最大同时显示窗口数
```

### 5.4 位置计算参数

```python
MODE_SWITCH_PROB = 0.05              # 模式切换概率（5%）
NUM_POSITION_MODES = 5               # 位置模式数量
LAYOUT_SWAP_CHECK_INTERVAL = 5.0     # 区域交换检查间隔（秒）
LAYOUT_SWAP_PROB = 0.30              # 区域交换概率（30%）
LAYOUT_SWAP_DURATION = 6.0           # 交换持续时间（秒）
RANDOM_WINDOW_INTERVAL = 0.5         # 随机窗口检查间隔（秒）
RANDOM_WINDOW_PROB = 0.08            # 随机窗口触发概率（8%）
PERCUSSION_JITTER = 20              # 打击乐抖动范围（±20px）
```

---

## 6. 乐器 → 声音映射表

### 旋律乐器（4 种）

| MIDI 乐器名 | 中文 | 声音文件 | 窗口图标 |
|------------|------|---------|---------|
| Cello | 大提琴 | Windows Balloon.wav | 气球通知 (info) |
| Ocarina | 陶笛 | Windows Notify.wav | 通知 (info) |
| Music Box | 音乐盒 | chimes.wav | 系统提示 (info) |
| Drawbar Organ | 音栓风琴 | Windows Battery Critical.wav | 电量严重不足 (error) |

### 打击乐器（4 组，13 种 MIDI 音符）

| 组 | MIDI 音符 | 声音文件 | 中文名 | 窗口图标 |
|----|----------|---------|--------|---------|
| 1 | 35, 36 | Windows Default.wav | 低音鼓 | 消息 (info) |
| 2 | 37, 38, 39, 40, 42 | Windows Critical Stop.wav | 军鼓/边击/拍手/电子军鼓/踩镲 | 严重错误 (error) |
| 3 | 56 | Windows Ding.wav | 牛铃 | 提示 (info) |
| 4 | 43, 51, 53, 54, 55, 57 | Windows Error.wav | 高音地嗵/打点镲/铃铛/铃鼓/飞溅镲/击碎镲2 | 错误 (error) |
| 4 | 75 | Windows Hardware Fail.wav | 击木 | 硬件故障 (error) |
| 4 | 27, 80, 81, 82 | Windows Pop-up Blocked.wav | 未知打击乐/闷音三角铁/开音三角铁/沙锤 | 弹出窗口已阻止 (warning) |

---

## 7. 声音 → 窗口类型映射

每种 Windows 声音文件对应一种原生窗口外观（图标 + 标题）：

| 声音文件 | 图标类型 | 窗口标题 | Windows API 对应 |
|---------|---------|---------|-----------------|
| Windows Error.wav | error (红 X) | 错误 | MB_ICONERROR |
| Windows Critical Stop.wav | error (红 X) | 严重错误 | MB_ICONSTOP |
| Windows Hardware Fail.wav | error (红 X) | 硬件故障 | MB_ICONERROR |
| Windows Battery Critical.wav | error (红 X) | 电量严重不足 | MB_ICONERROR |
| Windows Exclamation.wav | warning (黄 !) | 警告 | MB_ICONEXCLAMATION |
| Windows Battery Low.wav | warning (黄 !) | 电量低 | MB_ICONEXCLAMATION |
| Windows Pop-up Blocked.wav | warning (黄 !) | 弹出窗口已阻止 | MB_ICONEXCLAMATION |
| Windows Default.wav | info (蓝 i) | 消息 | MB_OK |
| Windows Ding.wav | info (蓝 i) | 提示 | MB_ICONASTERISK |
| Windows Balloon.wav | info (蓝 i) | 气球通知 | Shell_NotifyIcon |
| Windows Notify.wav | info (蓝 i) | 通知 | Shell_NotifyIcon |
| chimes.wav | info (蓝 i) | 系统提示 | MB_ICONASTERISK |

---

## 8. 弹窗位置计算系统

### 8.1 旋律乐器分区配置

每个旋律乐器占据屏幕水平的一个区域：

| 乐器 | base_x | base_y | offset_x | zone_width | midi_min | midi_max |
|------|--------|--------|----------|-----------|----------|----------|
| 大提琴 | 30 | 600 | 15 | 420 | 36 (C2) | 84 (C5) |
| 陶笛 | 480 | 600 | 15 | 460 | 55 (G3) | 93 (A5) |
| 音栓风琴 | 960 | 600 | 15 | 460 | 48 (C3) | 84 (C5) |
| 音乐盒 | 1440 | 600 | 15 | 460 | 60 (C4) | 96 (C7) |

- **水平微偏移**：连续音符每次 +offset_x，形成斜向阶梯，超出 zone_width 回绕
- **垂直位置**：由音符的 MIDI 值映射，高音在上(y小)，低音在下(y大)

### 8.2 五种位置计算模式

每次音符触发时，以 5% 概率切换模式：

| 模式 | 名称 | 计算方式 |
|------|------|---------|
| 0 | 线性映射 | 标准 MIDI → Y 坐标线性映射 |
| 1 | 正弦波 | Y 坐标随时间正弦振荡 |
| 2 | 利萨茹曲线 | X/Y 双轴利萨茹曲线运动 |
| 3 | 随机游走 | 基于上一次位置随机偏移 |
| 4 | 螺旋 | 螺旋展开位置 |

### 8.3 打击乐器格子阵

打击乐器使用固定网格位置（右下角区域），加 ±20px 随机抖动：

```
行1 (y=700): 低音鼓  军鼓  牛铃  高音地嗵  击木  沙锤
行2 (y=600):                          打点镲  击碎镲2  闷音三角铁  开音三角铁  未知打击乐
```

### 8.4 特殊事件

| 事件 | 触发条件 | 效果 |
|------|---------|------|
| 区域交换 | 每 5 秒，30% 概率 | 两个乐器的 base_x 互换 6 秒 |
| 随机装饰窗口 | 每 0.5 秒，8% 概率 | 全屏随机位置弹出音符装饰窗口 |
| 自由随机时段 | 70~80 秒之间 | 所有窗口全屏随机位置 |

---

## 9. MV 视频播放器（mpv 外部进程）

### 9.1 设计原理

V8.0 使用 `subprocess.Popen` 启动 mpv 独立进程播放视频，完全脱离 Tkinter 事件循环。mpv 拥有独立渲染线程和时钟，确保视频按 2.1 倍速播放，不受弹窗密集影响。

### 9.2 mpv 命令行参数

```bash
mpv.exe "视频路径" \
    --no-audio              # 静音
    --loop-file=inf         # 无限循环
    --ontop                 # 置顶
    --no-border             # 无边框
    --fullscreen            # 全屏最大化
    --speed=2.10000         # 2.1 倍速
    --title=MV Video
```

### 9.3 同步启动机制

视频在**第一个音符事件触发时**才开始播放，与音乐、弹窗同步：

```python
if not self.vocals_started:
    if self.vocals_player is not None and self.vocals_player.is_loaded:
        self.vocals_player.play()
    if self.mv_player is not None:
        self.mv_player.start_playback()
    self.vocals_started = True
```

### 9.4 mpv 路径搜索

搜索顺序：
1. 配置的 `MPV_PATH` 常量
2. PATH 环境变量
3. 常见安装目录（Program Files、scoop、用户目录等）

### 9.5 进程管理

- **启动**：`subprocess.Popen(cmd, creationflags=CREATE_NEW_PROCESS_GROUP)`
- **停止**：`process.terminate()` → `process.wait(timeout=3)` → 失败时 `process.kill()`

---

## 10. 声音引擎

### SoundEngine 类

| 属性 | 说明 |
|------|------|
| 64 声道 | pygame 混音器，64 个同时播放通道 |
| master_volume | 主音量倍率（V8.0 = 1.0） |
| 声音缓存 | 按文件路径+音高偏移缓存 Sound 对象 |

### 音高偏移

通过 `pygame.sndarray` + `numpy` 对声音采样进行重采样，实现音高偏移：

```
原始频率 × 2^(-pitch_shift/12) = 目标频率
```

每个声音文件有一个基础 MIDI 音高，音符的 MIDI 值与基础值的差决定 pitch_shift。

### 预加载

程序启动时预加载所有唯一 (sound_file, pitch_shift) 组合，避免运行时卡顿。

---

## 11. 人声播放器

### VocalsPlayer 类

| 功能 | 说明 |
|------|------|
| 加载 | pydub.AudioSegment.from_wav() |
| 静音裁剪 | detect_leading_silence() 自动裁剪前导/尾部静音 |
| 播放 | pygame.mixer.Sound（转换 WAV → numpy → pygame） |
| 音量 | V8.0 = 0.5（50%） |

### 处理流程

```
原始 WAV → pydub 加载 → detect_leading_silence 裁剪 → 导出 trimmed WAV
         → pygame.mixer.Sound 加载 → play()
```

---

## 12. GUI 控制面板

### 界面布局（560×620 窗口）

```
┌─────────────────────────────────────────┐
│     弹窗音乐演奏器 v8.0 正式版            │
│     （全屏视频 + 2.1倍速 + 乐器拉满）     │
├─────────────────────────────────────────┤
│  人声: 已就绪（已裁剪静音）               │
│  ████████████░░░░░░░░  60%              │
│  120.5 / 200.0 秒                       │
├─────────────────────────────────────────┤
│  [停止]  [更换声音]  [音量调节]           │
├─────────────────────────────────────────┤
│  视频倍速: [2.10000] （视频慢→调大）     │
├─────────────────────────────────────────┤
│  状态: 正在播放...                       │
│  乐器: 大提琴 | 音符: C4 | 频率: 261.6Hz │
└─────────────────────────────────────────┘
```

### 功能按钮

| 按钮 | 功能 |
|------|------|
| 停止 | 停止播放，终止 mpv 进程，关闭所有弹窗 |
| 更换声音 | 弹出下拉列表，选择乐器替换声音文件 |
| 音量调节 | 弹出音量对话框，独立调节乐器/人声音量 |
| 视频倍速 | 输入框，运行前设置视频倍速（默认 2.10000） |

---

## 13. 依赖与环境

### Python 环境

- Python 3.13 (Windows)
- 路径：`C:\Users\liuenci\AppData\Local\Programs\Python\Python313\python.exe`

### Python 库

| 库 | 用途 | 必需 |
|----|------|------|
| pygame | 声音播放引擎（64 声道混音） | 是 |
| pydub | 人声 WAV 处理 + 静音裁剪 | 是 |
| numpy | 音高偏移重采样 + 数组运算 | 是 |
| librosa | 音频分析（频率检测） | 是 |
| pywin32 | 原生 Windows 窗口创建（win32gui/win32con/win32api） | 是 |
| tkinter | GUI 控制面板（Python 内置） | 是 |

### 外部工具

| 工具 | 用途 | 路径 |
|------|------|------|
| mpv | MV 视频播放（独立进程） | `C:\Users\liuenci\Downloads\Compressed\mpv-x86_64-v3-20260809-git-dd5d17d328\mpv.exe` |
| FFmpeg | pydub 后端（需在 PATH 中） | 系统安装 |

### 不再需要的依赖（V7.1.7 移除）

| 库 | 移除原因 |
|----|---------|
| ffpyplayer | 改用 mpv 外部进程，不再在 Python 内解码视频 |
| cv2 (OpenCV) | 同上 |
| PIL (Pillow) | 同上，不再需要帧图像转换 |

---

## 14. 文件清单

### 程序文件

| 文件 | 路径 | 说明 |
|------|------|------|
| 主程序 | `F:\tranffg\player_v8_0.py` | V8.0 正式版（82KB） |
| 文档 | `F:\tranffg\player_v8_0_README.md` | 本文档 |

### 数据文件

| 文件 | 路径 | 说明 |
|------|------|------|
| MIDI 分析 | `F:\tranffg\midi_analysis.json` | 乐器、音符时间、音高、频率数据 |
| 人声原始 | `D:\FFOutput\人是猫_人声.wav` | 原始人声文件 |
| 人声裁剪 | `F:\tranffg\vocals_trimmed.wav` | 裁剪静音后的人声（自动生成） |
| MV 视频 | `C:\Users\liuenci\Downloads\...\人是猫.mp4` | MV 视频文件 |
| 日志 | `F:\tranffg\player_v8_0.log` | 运行日志 |

### 声音文件（C:\Windows\Media\）

| 文件 | 用于 |
|------|------|
| Windows Balloon.wav | 大提琴 |
| Windows Notify.wav | 陶笛 |
| chimes.wav | 音乐盒 |
| Windows Battery Critical.wav | 音栓风琴 |
| Windows Default.wav | 低音鼓 |
| Windows Critical Stop.wav | 军鼓组 |
| Windows Ding.wav | 牛铃 |
| Windows Error.wav | 高音打击乐组 |
| Windows Hardware Fail.wav | 击木 |
| Windows Pop-up Blocked.wav | 三角铁/沙锤组 |

---

## 15. 已知问题与解决方案

### 已解决

| 问题 | 版本 | 解决方案 |
|------|------|---------|
| 视频卡顿（Tkinter 阻塞） | V7.1.7 | 改用 mpv 外部进程，独立渲染线程 |
| 视频与音乐不同步 | V7.1.7 | 第一个音符事件触发时同步启动 |
| 视频略慢于音乐 | V7.1.8 | mpv `--speed` 参数微调 |
| mpv 路径找不到 | V7.1.7 | `_find_mpv_path()` 搜索 PATH + 常见目录 |
| 弹窗字体乱码 | V7.1 | LOGFONT + Microsoft YaHei 中文字体 |
| 弹窗抢焦点 | V7.1 | WS_EX_NOACTIVATE 窗口样式 |
| 声音延迟 | V6.0 | 预加载所有声音组合到缓存 |
| 人声前导静音 | V6.0 | pydub detect_leading_silence 自动裁剪 |

### V8.0 正式版配置

| 配置项 | 值 | 原因 |
|--------|-----|------|
| 视频倍速 | 2.1 | 经多次微调确认的最佳同步值 |
| 视频全屏 | 是 | 视频最大化，弹窗覆盖在上方 |
| 弹窗不避让视频 | 是 | 全屏模式下无需避让 |
| 乐器音量 | 100% | 乐器声音是主体 |
| 人声音量 | 50% | 突出乐器弹奏效果 |

---

## 附录：运行方式

```bash
# 1. 确认 Python 环境
python --version  # Python 3.13

# 2. 安装依赖（首次运行）
pip install pygame pydub numpy librosa pywin32

# 3. 确认 mpv 已安装
# 便携版路径：C:\Users\liuenci\Downloads\Compressed\mpv-x86_64-v3-20260809-git-dd5d17d328\mpv.exe

# 4. 确认 FFmpeg 在 PATH 中（pydub 后端）

# 5. 运行
python F:\tranffg\player_v8_0.py
```

运行后：
1. Tkinter 控制面板出现，显示"准备播放..."
2. 预加载声音（约 2-5 秒）
3. 加载并裁剪人声静音
4. 点击播放后，第一个音符触发时：
   - 人声开始播放（50% 音量）
   - MV 视频全屏启动（2.1 倍速，静音，循环）
   - 弹窗开始按音符时序出现（350×190，0.8 秒自动关闭）
5. 弹窗覆盖在视频上方，不受视频播放影响
6. 运行中可更换声音、调节音量
7. 点击"停止"终止播放，关闭 mpv 进程和所有弹窗
