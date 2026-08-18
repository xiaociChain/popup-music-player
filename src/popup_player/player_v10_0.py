# -*- coding: utf-8 -*-
"""
弹窗音乐演奏器 v10.0 — 正式版（收尾修复：丢弃标记 + 歌词禁区 + 大步长错开 + 六边位置池）
=====================================================
功能：用 Windows 原生窗口 + 系统声音"弹奏"《人是猫》的伴奏 + 人声 + MV视频 + 实时声音更换
日期：2026-08-16

v10.0 正式版相比 v9.5 的最后 4 个关键修复：
    1. 打击乐"已抛弃"标记：窗口进入掉落销毁状态时置 discarded=True；
       新音符触发时，若已有窗口 discarded=True 则放弃复用、直接销毁并创建新窗口；
       仅当 discarded=False 时才允许复用并重置动画（修复"掉落中被传送回原位"）。
    2. 歌词禁区：歌词悬浮窗的矩形（含 10px 边距）注册进禁区列表，
       所有弹窗（静态/物理/撞墙）创建与运动时强制避开，不再覆盖歌词。
    3. 主旋律错开步长加大：水平步长 60px、垂直步长 40px（蛇形错开）；
       撞到屏幕边界或禁区时反向偏移（小物理反弹），继续错开直到窗口
       完全落在合法区域内。
    4. 打击乐"6 边位置池"：屏幕上下左右四条边 + GUI 上方 + MV 右侧共 6 条边；
       乐器首次触发时轮转分配一条边（不同乐器分散到不同边），
       之后固定该边并沿边蛇形错开，解决 70~80 秒密集段右下角堆叠问题。

v9.5 相比 v9.4 的改动（V10 正式版发布前最后一个稳定版本）：
    1. 修复 GUI 进度条卡顿：
       - 播放时钟从 time.time()（挂钟，受系统时间同步跳变影响）改为
         time.perf_counter()（单调高精度时钟）；
       - 进度条宽度不再硬编码 500px，按控制面板实际宽度动态填充；
       - 进度条/时间标签更新节流到每 100ms（原来每 10ms 刷新，浪费 GUI 资源）。
    2. 状态输出框改为"MVP 排名表"：上部保留原统计（活跃乐器数/事件数/主音量/弹窗数），
       中部显示最近 1.5 秒发声次数 Top5 乐器排名 + 条形图，下部保留最近事件明细。
    3. 禁区避让补全：静态窗口原有避让不变；新增物理弹跳窗口、炫技/掉落窗口的
       避让（出生点 + 每帧位置校正；掉落中的窗口例外，保证能掉出屏幕）。
    4. 主旋律乐器"为所欲为"随机游走：每个乐器一个锚点（取 MELODIC_ANCHORS 首个），
       用时间桶驱动的确定性稳定哈希（FNV-1a，不依赖 Python 随机化 hash）计算偏移，
       每 0.6 秒换一个偏移 → 窗口在锚点周围随机跳动，但同曲同时刻完全可复现。
    5. 非军鼓打击乐"左右撞墙"：统一规则——1 秒内触发 N 次 → 窗口左右摆动
       恰好 N 个周期，摆完立即掉落销毁（一次性乐器 N=1，摆 1 次后掉落）。
       军鼓/电子军鼓物理弹跳一字未改。
    6. 顺带修复：关闭 GUI 窗口（点 X）时正确停止播放、销毁弹窗并终止 mpv 进程
       （此前未绑定 WM_DELETE_WINDOW，直接关窗会残留 mpv 进程继续播放）。

v9.4 相比 v9.3 的改动（全部功能带独立开关，关闭即回到 v9.3 行为）：
    1. 主旋律乐器位置按"变调后的实际音高"动态映射（取代固定分区，默认开启）：
       垂直 = 归一化音高 → 全屏高度（高音顶部 / 中音中部 / 低音底部）；
       水平 = 保留乐器原有分区 + 音高水平偏移（高音偏左、低音偏右，形成对角分布）。
       实现：_calculate_melodic_position() 新增 midi_note 参数与 PITCH_MAP 分支。
    2. 大提琴专属"优美曲线"：在音高映射上叠加正弦/余弦飘移；
       每个乐器维护独立相位（instrument_phase 字典），相位由连续时间驱动、
       每帧推进——音符间断期间曲线继续演进，新音符从曲线当前位置继续，
       不再从起点重置（解决"中断跳变"问题）。
    3. 军鼓 & 电子军鼓：完全保留 V9.3 预定轨迹物理弹跳，一字未改。
       （注：边击按需求移出物理弹跳，归入下方"炫技+掉落"系统。）
    4. 其他打击乐器（非军鼓）"单窗口炫技 + 掉落"：
       - 高频触发（1 秒内 ≥2 次）：只显示一个窗口，水平快速摆动炫技，
         动画持续到音符结束；新触发复用窗口并重置动画状态；
         窗口已掉落中则新建。
       - 一次性乐器（全曲仅 1 次）：出现后立即受重力掉落出屏销毁（无动画）。
       - 通用掉落：所有非军鼓打击乐在音符结束后受重力下落（0.4 px/帧²），不反弹。
       - 每乐器最多 1 个活跃窗口（mode: swing / hold / fall）。
    5. 窗口尺寸统一使用现有 POPUP_WIDTH/POPUP_HEIGHT 常量（用户可自行修改）。

v9.3 相比 v9.2 的改进：
    1. 打击乐物理弹跳不再瞬移：窗口"提前知道"下次发声时刻（音符时间表已知），
       按离散物理模型（每帧 vy += g; y += vy）反解抛物线，算出垂直初速度，
       让窗口在空中自然飘落、恰好在下一次发声时落回地面。
       - 间隔 0.3~1.4 秒：精确规划着陆时刻；
       - 间隔过短/过长/无下次音符：保持自然弹跳，绝不重置位置；
       - 复用窗口只更新文字与轨迹，彻底移除"重置到底部"的瞬移逻辑。
    2. 歌词打点工具修复：之前工具播放的是带 1.8 秒前导静音的原始人声，
       而播放器播的是裁剪后人声，导致打出的时间戳整体晚约 1.8 秒。
       现在工具直接播放裁剪版 vocals_trimmed.wav（缺失时自动裁剪生成），
       打出的时间戳与播放器时间轴完全一致（本文件无需改动，改动在
       tools/lyrics_timing_helper.py）。

v9.2 相比 v9.1 的修复：
    1. 修复物理弹跳出生的致命 BUG：右侧出生点随机区间
       randint(screen_w-320, screen_w-350) 在 1920 宽屏幕上等于
       randint(1600, 1570) —— 空区间，第一个物理音符触发即抛 ValueError，
       导致弹窗工作线程崩溃 → 所有弹窗停止创建、歌词停止刷新。
    2. 工作线程全面容错：物理窗口创建、物理更新、歌词刷新三段全部加异常兜底，
       今后任何单点错误只记录日志，不会让整个工作线程死亡。
    3. 左侧出生点随机范围从固定 0 扩大为 0~PHYSICS_EDGE_MARGIN。

v9.1 相比 v9.0 的改动（全部功能带独立开关，关闭即回到 v9.0 行为）：
    1. 打击乐器边缘物理弹跳：军鼓/电子军鼓/边击的窗口从左右侧边缘底部弹出，
       受重力(0.3/帧)下落、触底反弹(保留70%能量)、随机改变水平方向；
       每乐器最多 1 个活跃窗口，新音符复用该窗口并重新"弹起"；
       不再发声(will_play_soon=False)时穿透地面坠落出屏后销毁。
    2. 旋律乐器动态分区切换：每个旋律乐器有 3~4 个预设锚点，
       每 8~16 秒随机切换；新窗口位置 = 锚点 + 音高垂直偏移 + 水平步进；
       切换只影响新窗口，已有窗口按原位置自然销毁。
    3. 歌词悬浮窗：解析 LRC 歌词，无边框半透明(WS_EX_LAYERED)置顶窗口，
       屏幕顶部居中 800x60，随播放时间同步更新当前歌词行，独立于弹窗系统。
    4. MAX_POPUPS 120 → 80（满足"窗口总数 ≤80"约束）。
    5. 其余逻辑（声音引擎、视频、弹窗、避让等）与 v9.0 完全一致。

v9.0 正式版相比 v8.0 的改动：
    1. 视频倍速改回 1.0（1.00000，原速播放）
    2. 视频不再全屏，缩放至屏幕 25%，放在右上角
    3. GUI 控制面板全屏化（state("zoomed")）
    4. GUI 字体全部 +3pt（14→17, 10→13, 9→12, 8→11）
    5. 多区域避让系统：弹窗避开「GUI控制面板区域」和「视频区域」
    6. Win32PopupManager 支持多个避让区域（_avoid_zones 列表）

v8.0 继承：
    乐器音量拉满 + 人声50%
v7.1.7 继承：
    mpv 外部进程视频播放 + 同步启动 + 路径自动搜索
v7.1.5 继承：
    窗口 350×190 + 字体 19px
v7.1.3 继承：
    数学错开5模式 + 区域交换 + 随机装饰窗口 + 打击乐抖动
v7.1 继承：
    pywin32 原生窗口 + SetTimer 自动销毁 + 系统图标 + LOGFONT 中文字体
"""

# ============================================================
# 第一部分：导入库 + 警告抑制
# ============================================================

import tkinter as tk        # GUI 控制面板界面
from tkinter import ttk     # ttk 控件（Scale 滑块）
import pygame               # 声音播放引擎
import numpy as np          # 数组运算
import json                 # JSON 读写
import os                   # 文件路径操作
from pathlib import Path    # 路径重构：基于项目根目录计算路径
import math                 # 数学运算
import time                 # 时间计算
import random               # 随机数
from collections import Counter  # V9.5：MVP 排名表统计
import logging              # 日志系统
import warnings             # 警告控制
import sys                  # 系统操作
import glob                 # 文件通配符（扫描 Media 目录）
import re                   # V9.1：LRC 歌词时间标签解析
import bisect               # V9.3：二分查找下次发声时刻（弹跳轨迹规划）
import threading            # 多线程（弹窗工作线程）
import queue as _queue      # 线程安全队列（弹窗请求传递）
import ctypes               # V7.1：调用 user32/gdi32 中 pywin32 缺失的 API
import subprocess           # V7.1.7：启动 mpv 外部进程

# pywin32（V7.0 新增：原生 Windows 窗口）
import win32gui             # 窗口创建、消息泵、GDI 绘制
import win32con             # Windows 常量（窗口样式、消息 ID、图标 ID 等）
import win32api             # 系统信息（屏幕分辨率、模块句柄）

# 第三方库
# 修复：numba 对 site-packages 内函数启用 JIT 缓存时可能报
# "RuntimeError: cannot cache function ...: no locator available"，
# 把 numba 缓存目录指向项目内可写目录即可解决（必须在 import librosa 之前设置）。
_numba_cache_dir = Path(__file__).resolve().parents[2] / ".numba_cache"
os.environ.setdefault("NUMBA_CACHE_DIR", str(_numba_cache_dir))

import librosa              # 音频分析
from pydub import AudioSegment
from pydub.silence import detect_leading_silence

# 抑制无害警告
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

# ============================================================
# 第二部分：配置常量
# ============================================================

# ---- 项目路径（迁移后：全部基于项目根目录计算，不再写死绝对路径）----
PROJECT_ROOT = Path(__file__).resolve().parents[2]   # src/popup_player/player.py → 项目根
DATA_DIR = PROJECT_ROOT / "data"
ASSETS_DIR = PROJECT_ROOT / "assets"
LOGS_DIR = PROJECT_ROOT / "logs"

# Windows 系统声音目录（从环境变量推导，不再写死盘符）
MEDIA_DIR = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Media")
MIDI_JSON_PATH = str(DATA_DIR / "midi_analysis.json")
# 内置演示曲（scripts/make_demo_midi.py 算法生成，原创无版权）：
# 开源仓库不携带原曲素材时，主程序自动降级用它，克隆即跑。
DEMO_MIDI_JSON_PATH = str(DATA_DIR / "demo" / "demo_analysis.json")
# 人声文件路径（程序会自动用 pydub 裁剪前导静音）
VOCALS_PATH = str(ASSETS_DIR / "vocals" / "人是猫_人声.wav")
VOCALS_TRIMMED_PATH = str(ASSETS_DIR / "vocals" / "vocals_trimmed.wav")
LOG_PATH = str(LOGS_DIR / "player_v10_0.log")

# V7.1.4：MV 视频文件路径（静音播放）
# 优先使用项目内 assets/video/人是猫.mp4（迁移时已复制进项目）
MV_VIDEO_PATH = str(ASSETS_DIR / "video" / "人是猫.mp4")
# 若项目内视频不存在，回退到机器上的原路径（保证功能不变）
_MV_VIDEO_PATH_EXTERNAL = r"C:\Users\liuenci\Downloads\一个个solo起来-【洛天依原创】人是猫@张卡斯-art--一个个solo起来--art-1802d8bd0ec686964e541c32d37bf7d1.mp4"
if not os.path.exists(MV_VIDEO_PATH) and os.path.exists(_MV_VIDEO_PATH_EXTERNAL):
    MV_VIDEO_PATH = _MV_VIDEO_PATH_EXTERNAL

# V7.1.7：mpv 播放器路径（便携版，外部程序不随项目迁移；找不到时自动搜索 PATH/常见目录）
MPV_PATH = r"C:\Users\liuenci\Downloads\Compressed\mpv-x86_64-v3-20260809-git-dd5d17d328\mpv.exe"

# V9.0：视频倍速（1.0 = 原速）
MV_VIDEO_SPEED = 1.00000

# V9.0：视频缩放比例（占屏幕的比例，0.25 = 25%）
MV_VIDEO_SCALE = 0.25

# V9.0：GUI 控制面板高度（屏幕底部的像素数，弹窗避让此区域）
GUI_PANEL_HEIGHT = 280

# V8.0：音量配置（乐器拉满，人声30%）
VOCALS_VOLUME = 0.5          # 人声音量（50%；0=静音人声，仅剩弹窗伴奏）
MASTER_VOLUME = 1.0          # 乐器总音量倍率（拉满）

# 静音检测
SILENCE_THRESHOLD_DB = -40.0
SILENCE_CHUNK_MS = 10

# 状态窗口
STATUS_WINDOW_SECONDS = 1.5
STATUS_REFRESH_MS = 200

# 弹窗
MAX_POPUPS = 80              # V9.1: 最大同时显示窗口数（120→80，满足窗口总数 ≤80 约束）

# V7.1.3 原生窗口参数（放大到接近 Windows 标准弹窗）
POPUP_TIMEOUT_MS = 800       # 窗口自动关闭时间（0.8 秒）
POPUP_WIDTH = 290            # 窗口宽度（V7.1.5：350）
POPUP_HEIGHT = 160           # 窗口高度（V7.1.5：150→190）
WS_EX_NOACTIVATE = 0x08000000  # 窗口不抢焦点

# V7.1.2 趣味功能：70~80秒自由随机窗口时段
FREE_RANDOM_START = 70.0     # 自由时段开始时间（秒）
FREE_RANDOM_END = 80.0       # 自由时段结束时间（秒）

# V7.1.3 数学错开模式参数
MODE_SWITCH_PROB = 0.05      # 每次音符触发时模式切换概率
NUM_POSITION_MODES = 5       # 位置模式数量（0=线性, 1=正弦, 2=利萨茹, 3=随机游走, 4=螺旋）

# V7.1.3 区域交换事件参数
LAYOUT_SWAP_CHECK_INTERVAL = 5.0   # 每 5 秒检查一次
LAYOUT_SWAP_PROB = 0.30            # 触发交换的概率
LAYOUT_SWAP_DURATION = 6.0         # 交换后持续秒数

# V7.1.3 随机装饰窗口参数
RANDOM_WINDOW_INTERVAL = 0.5       # 检查间隔（秒）
RANDOM_WINDOW_PROB = 0.08          # 每次检查触发概率
RANDOM_WINDOW_NOTES = ["♪", "♫", "♬", "♩", "♭", "♯"]  # 随机音符符号

# V7.1.3 打击乐随机抖动
PERCUSSION_JITTER = 20      # 打击乐固定位置随机抖动范围 (±20px)

# V7.1.1 旋律乐器分区配置
# 每个乐器占据屏幕水平的一个区域，区域内：
#   - 水平微偏移：连续音符每次 +offset_x，形成斜向阶梯，超出 zone_width 回绕
#   - 垂直位置：由音符的 MIDI 值映射，高音在上(y小)，低音在下(y大)
#   - min_y / max_y：限制 Y 坐标范围，避免超出屏幕
MELODIC_POSITIONS = {
    "大提琴": {
        "base_x": 30,          # 分区起始 x（最左侧）
        "base_y": 600,         # 最低音对应的 y（偏底部）
        "offset_x": 15,        # 每次水平递增（斜向阶梯）
        "min_y": 50,           # 最高音 y 限制（不超出顶部）
        "max_y": 700,          # 最低音 y 限制
        "zone_width": 420,     # 分区宽度（超出后 x 回绕到 base_x）
        "midi_min": 36,        # 该乐器最低 MIDI 值（C2）
        "midi_max": 84,        # 该乐器最高 MIDI 值（C5）
    },
    "陶笛": {
        "base_x": 480,
        "base_y": 600,
        "offset_x": 15,
        "min_y": 50,
        "max_y": 700,
        "zone_width": 460,
        "midi_min": 55,
        "midi_max": 93,
    },
    "音栓风琴": {
        "base_x": 960,
        "base_y": 600,
        "offset_x": 15,
        "min_y": 50,
        "max_y": 700,
        "zone_width": 460,
        "midi_min": 48,
        "midi_max": 84,
    },
    "音乐盒": {
        "base_x": 1440,
        "base_y": 600,
        "offset_x": 15,
        "min_y": 50,
        "max_y": 700,
        "zone_width": 460,
        "midi_min": 60,
        "midi_max": 96,
    },
}

# V7.1.3 打击乐器格子阵配置
# 右下角三行布局，每个乐器有固定 x 坐标，每次触发在同一位置出现
# 注意：窗口宽度 400px，x 最大值需 ≤ (1920 - 400) = 1520
# V7.1.3：新增随机抖动 ±20px（在 _calculate_percussion_position 中实现）
PERCUSSION_POSITIONS = {
    # --- 行1：靠近任务栏（y=800）---
    "低音鼓":       {"x": 1100, "y": 800},
    "军鼓":         {"x": 1160, "y": 800},
    "电子军鼓":     {"x": 1220, "y": 800},
    "边击":         {"x": 1280, "y": 800},
    "拍掌":         {"x": 1340, "y": 800},
    "踩镲":         {"x": 1400, "y": 800},

    # --- 行2：上方一行（y=700）---
    "牛铃":         {"x": 1080, "y": 700},
    "高音地嗵":     {"x": 1140, "y": 700},
    "打点镲1":      {"x": 1200, "y": 700},
    "铃铛":         {"x": 1260, "y": 700},
    "铃鼓":         {"x": 1320, "y": 700},
    "飞溅镲":       {"x": 1380, "y": 700},

    # --- 行3：再上方一行（y=600）---
    "击碎镲2":      {"x": 1080, "y": 600},
    "击木":         {"x": 1140, "y": 600},
    "闷音三角铁":   {"x": 1200, "y": 600},
    "开音三角铁":   {"x": 1260, "y": 600},
    "沙锤":         {"x": 1320, "y": 600},
    "未知打击乐":   {"x": 1380, "y": 600},
}

# ============================================================
# V9.1 新增配置区（所有新功能都有独立开关，关闭即回到 v9.0 行为）
# ============================================================

# ---------- 功能 1：打击乐器边缘物理弹跳 ----------
# 参与物理弹跳的打击乐器：窗口从左右两侧边缘底部弹出，受重力下落、触底反弹、
# 随机改变水平方向；每乐器最多 1 个活跃窗口，新音符触发时复用该窗口并重新"弹起"；
# 不再发声（will_play_soon=False）时穿透地面坠落出屏后销毁。
# 其他打击乐器保持 v9.0 原样（右下角格子阵 + 抖动 + 0.8 秒自动销毁）。
# V9.4 改动：物理弹跳只保留 军鼓/电子军鼓（需求3：一字不改）；
# 边击 归入下方"非军鼓单窗口炫技+掉落"系统（需求4）。
PHYSICS_PERCUSSION_INSTRUMENTS = {"军鼓", "电子军鼓"}
PHYSICS_GRAVITY = 0.3                 # 每帧重力加速度 (px/frame)
PHYSICS_BOUNCE_DAMPING = 0.7          # 触底反弹保留能量比例
PHYSICS_VX_RANGE = (2, 5)             # 初始水平速度范围 (px/frame)，方向随机
PHYSICS_INITIAL_VY_RANGE = (14, 20)   # 弹起时初始垂直速度 (px/frame，向上)
PHYSICS_MIN_BOUNCE_VY = 6             # 反弹低于此速度且仍在发声 → 重新弹起
PHYSICS_TASKBAR_HEIGHT = 48           # 任务栏高度估算（反弹地面 = 任务栏顶部）
PHYSICS_EDGE_MARGIN = 320             # 出生点限于左右两侧边缘（避开中央旋律区）
WILL_PLAY_SOON_LOOKAHEAD = 1.0        # "即将发声"预扫描窗口（秒）

# V9.3：预定轨迹弹跳（消除"半空瞬移"）
PHYSICS_FRAME_INTERVAL = 0.01         # 与工作线程 sleep(0.01) 一致的帧间隔（秒）
PHYSICS_PLAN_MIN_GAP = 0.30           # 距下次发声 < 此值 → 不重规划，保持自然弹跳
PHYSICS_PLAN_MAX_GAP = 1.40           # 距下次发声 > 此值 → 不精确着陆，正常弹跳等待
PHYSICS_PLAN_MAX_UP_VY = 25.0         # 规划出的上升速度上限（防止飞出屏幕顶部）

# ============================================================
# V9.4 新增配置区（全部功能带独立开关）
# ============================================================

# ---------- 功能 1：主旋律乐器"音高动态映射"（取代固定分区）----------
# 垂直：归一化音高 → 全屏高度（高音顶部 / 中音中部 / 低音底部）
# 水平：保留乐器原有水平分区（MELODIC_POSITIONS 的 base_x/zone_width），
#       并按音高做偏移：高音偏左、低音偏右（对角分布）
# 关闭 PITCH_MAP_ENABLED 则回退到 V9.3 的锚点/5模式位置逻辑
PITCH_MAP_ENABLED = True             # 总开关
PITCH_MAP_MIN_Y = 50                 # 最高音对应的顶部 y（留标题栏空间）
PITCH_MAP_BOTTOM_MARGIN = 340        # 屏幕底部预留（GUI面板280px + 边距60px）

# ---------- 功能 2：大提琴专属"优美曲线"（相位延续，无中断跳变）----------
# 在音高映射基础上叠加正弦/余弦飘移；每个乐器维护独立相位，
# 相位由连续时间驱动、每帧推进（update_melodic_phase），
# 音符间断期间曲线继续演进，新音符从曲线当前位置继续。
CELLO_CURVE_ENABLED = True           # 总开关
CELLO_CURVE_AMP_X = 50               # 水平飘移幅度 (px)
CELLO_CURVE_AMP_Y = 45               # 垂直飘移幅度 (px)
CELLO_CURVE_SPEED = 0.6              # 相位推进速度（弧度/秒，越大漂移越快）

# ---------- V9.5 功能5：非军鼓打击乐"左右撞墙"（1秒内N次触发→摆动N次→掉落）----------
DROP_GRAVITY = 0.4                   # 掉落重力加速度 (px/帧²，需求 0.3~0.5)
DROP_TRIGGER_WINDOW = 1.0            # 触发计数窗口：统计最近 1 秒内的触发次数 N
DROP_SWING_AMP = 28                  # 撞墙摆动幅度 (px)
DROP_SWING_HZ = 2.6                  # 摆动频率 (Hz，每周期=左右各一次)
DROP_FALL_VX_RANGE = (1, 3)          # 掉落水平初速度范围 (px/帧)
DROP_INITIAL_VY = 2                  # 掉落初始垂直速度 (px/帧)

# ---------- V9.5 功能4：主旋律乐器"为所欲为"随机游走 ----------
# 每个乐器一个锚点（取 MELODIC_ANCHORS 首个锚点），用"时间桶 + 确定性稳定哈希
# (FNV-1a)"计算偏移：同一个时间桶内偏移固定，跨桶随机跳动，同曲同时刻可复现。
# 开启时优先级最高（高于音高映射/锚点/5种数学模式）；大提琴曲线仍可叠加。
RANDOM_WALK_ENABLED = True           # 总开关
RANDOM_WALK_STEP = 0.6               # 时间桶宽度（秒）：每 0.6 秒重新计算偏移
RANDOM_WALK_RANGE_X = 130            # 锚点周围水平最大偏移 (px)
RANDOM_WALK_RANGE_Y = 110            # 锚点周围垂直最大偏移 (px)

# ============================================================
# V10.0 正式版新增配置区
# ============================================================

# ---------- 修复 3：主旋律大步长蛇形错开 ----------
# 在随机游走偏移之上，按生成顺序以大步长水平/垂直错开；
# 撞到屏幕边界或禁区时反向（小物理反弹），继续错开直到落在合法区域。
MELODIC_STAGGER_X = 60               # 水平错开步长 (px，需求 50~80)
MELODIC_STAGGER_Y = 40               # 垂直错开步长 (px，需求 30~50)
MELODIC_STAGGER_MAX = 4              # 单方向累积错开的最大步数（×步长，防漂走）

# ---------- 修复 4：打击乐"6 边位置池" ----------
# 屏幕上下左右四条边 + GUI 上方 + MV 右侧；
# 乐器首次触发时轮转分配一条边（不同乐器分散到不同边），
# 之后固定该边并沿边蛇形错开（每 6 个窗口换向）。
PERCUSSION_EDGE_SPACING = 60         # 沿边错开间距 (px)

# ---------- 功能 2：旋律乐器动态分区切换（锚点）----------
# 开启后每个旋律乐器在 3~4 个锚点之间每 8~16 秒随机切换；
# 新窗口位置 = 当前锚点 + 音高垂直偏移 + 水平步进；已有窗口不受影响；
# 关闭后完全回到 v9.0 的位置逻辑（分区 + 5 种数学模式 + 区域交换）。
# V9.4 改动：默认关闭——音高动态映射（PITCH_MAP_ENABLED=True）已取代锚点分区。
# 若关闭 PITCH_MAP_ENABLED，可把此开关改回 True 恢复 V9.3 的锚点切换行为。
ANCHOR_SWITCH_ENABLED = False         # 总开关（V9.3 功能，V9.4 默认让位给音高映射）
ANCHOR_SWITCH_MIN_INTERVAL = 8.0      # 最短切换间隔（秒）
ANCHOR_SWITCH_MAX_INTERVAL = 16.0     # 最长切换间隔（秒）
MELODIC_ANCHORS = {
    # 乐器: 锚点列表[(x,y), ...]，zone_width=水平步进回绕宽度，height=音高垂直偏移范围
    "大提琴":   {"anchors": [(100, 100), (520, 150), (920, 100), (1400, 160)],
                 "zone_width": 380, "height": 320, "offset_x": 15},
    "陶笛":     {"anchors": [(700, 100), (1100, 170), (1520, 110)],
                 "zone_width": 380, "height": 280, "offset_x": 15},
    "音栓风琴": {"anchors": [(380, 190), (980, 110), (1580, 170)],
                 "zone_width": 400, "height": 300, "offset_x": 15},
    "音乐盒":   {"anchors": [(1300, 90), (820, 150), (1560, 90)],
                 "zone_width": 400, "height": 300, "offset_x": 15},
}

# ---------- 功能 3：歌词悬浮窗 ----------
LYRICS_ENABLED = True                                          # 总开关
LYRICS_PATH = str(DATA_DIR / "lyrics" / "人は猫.lrc")          # LRC 歌词文件
LYRICS_FALLBACK_TXT = str(DATA_DIR / "lyrics" / "人は猫.txt")  # 无时间戳歌词原文（备份）
LYRICS_OFFSET = 0.0        # 歌词整体微调（秒）：歌词显示偏晚 → 改为正值提前显示
LYRICS_WIDTH = 800         # 悬浮窗宽度
LYRICS_HEIGHT = 60         # 悬浮窗高度
LYRICS_ALPHA = 200         # 整窗透明度 0(全透明) ~ 255(不透明)
LYRICS_AT_TOP = True       # True=屏幕顶部居中；False=屏幕底部（任务栏上方）
LYRICS_FONT_SIZE = 26      # 歌词字号

# ============================================================
# 第三部分：乐器 → Windows 声音映射表
# ============================================================

MELODIC_MAP = {
    "Cello":           ("Windows Balloon.wav",            "大提琴"),
    "Ocarina":         ("Windows Notify.wav",             "陶笛"),
    "Music Box":       ("chimes.wav",                     "音乐盒"),
    # v5.0 改动：音栓风琴从 chord.wav 改为 Windows Battery Critical.wav
    "Drawbar Organ":   ("Windows Battery Critical.wav",   "音栓风琴"),
}

# v6.0 改动：合并打击乐 8 组 → 4 组
PERCUSSION_MAP = {
    # 组1：低音鼓（2 种 MIDI → 1 个声音）
    35: ("Windows Default.wav",       "低音鼓"),
    36: ("Windows Default.wav",       "低音鼓"),

    # 组2：军鼓+边击+拍手+踩镲（5 种 MIDI → 1 个声音）
    38: ("Windows Critical Stop.wav", "军鼓"),
    40: ("Windows Critical Stop.wav", "电子军鼓"),
    37: ("Windows Critical Stop.wav", "边击"),
    39: ("Windows Critical Stop.wav", "拍手"),
    42: ("Windows Critical Stop.wav", "踩镲"),

    # 组3：牛铃（保留）
    56: ("Windows Ding.wav",          "牛铃"),

    # 组4：其余全部合并（11 种 MIDI → 1 个声音）
    43: ("Windows Error.wav",         "高音地嗵"),
    51: ("Windows Error.wav",         "打点镲1"),
    53: ("Windows Error.wav",         "铃铛"),
    54: ("Windows Error.wav",         "铃鼓"),
    55: ("Windows Error.wav",         "飞溅镲"),
    57: ("Windows Error.wav",         "击碎镲2"),
    75: ("Windows Hardware Fail.wav", "击木"),
    27: ("Windows Pop-up Blocked.wav","未知打击乐"),
    80: ("Windows Pop-up Blocked.wav","闷音三角铁"),
    81: ("Windows Pop-up Blocked.wav","开音三角铁"),
    82: ("Windows Pop-up Blocked.wav","沙锤"),
}

# ============================================================
# 第四部分（V7.0 新增）：声音 → Windows 窗口类型映射
# ============================================================

# 每种 Windows 声音对应一种原生窗口类型（图标 + 标题）
#
# 映射关系参考 Windows 系统声音事件：
#   SystemHand / SystemCritical = 错误/严重停止 → IDI_ERROR（红色 X）
#     对应 API：MessageBox(MB_ICONERROR) / MessageBox(MB_ICONSTOP)
#   SystemExclamation = 警告 → IDI_WARNING（黄色三角形 !）
#     对应 API：MessageBox(MB_ICONEXCLAMATION)
#   SystemAsterisk = 信息/提示 → IDI_INFORMATION（蓝色 i）
#     对应 API：MessageBox(MB_ICONASTERISK)
#   SystemDefault = 默认消息 → IDI_APPLICATION（应用图标）
#     对应 API：MessageBox(MB_OK)
#   SystemNotification = 通知 → IDI_INFORMATION
#     对应 API：Shell_NotifyIcon(NIF_INFO)（气球/Toast 通知）
#
# 注意：V7.0 不实际调用 MessageBox/Shell_NotifyIcon
# （它们会自动播放系统声音，与 pygame 播放的声音重复）
# 而是用 CreateWindowEx 创建外观相同的原生窗口 + pygame 播放声音
SOUND_WINDOW_MAP = {
    # 错误类 - 红色 X 图标
    "Windows Error.wav":            ("error", "错误"),
    "Windows Critical Stop.wav":    ("error", "严重错误"),
    "Windows Hardware Fail.wav":    ("error", "硬件故障"),
    "Windows Battery Critical.wav":  ("error", "电量严重不足"),

    # 警告类 - 黄色三角形图标
    "Windows Exclamation.wav":      ("warning", "警告"),
    "Windows Battery Low.wav":      ("warning", "电量低"),
    "Windows Pop-up Blocked.wav":   ("warning", "弹出窗口已阻止"),

    # 信息类 - 蓝色 i 图标
    "Windows Default.wav":          ("info", "消息"),
    "Windows Ding.wav":             ("info", "提示"),
    "Windows Balloon.wav":          ("info", "气球通知"),
    "Windows Notify.wav":           ("info", "通知"),
    "chimes.wav":                   ("info", "系统提示"),
}

# ============================================================
# 第五部分：V7.1.1 已移除集块系统
# ============================================================
# V7.1 使用 INSTRUMENT_BLOCK_MAP 将乐器映射到 3 个集块
# V7.1.1 改为直接使用 MELODIC_POSITIONS 和 PERCUSSION_POSITIONS
# 位置计算在 Win32PopupManager._calculate_position 中完成

# ============================================================
# 第六部分（V7.0 新增）：全局变量（窗口过程 + 窗口数据）
# ============================================================

# 窗口数据字典：hwnd → {"text": str, "icon": int}
# 在 WM_PAINT 时读取，在 WM_DESTROY 时清理
_window_data = {}

# 字体句柄（在工作线程中创建，支持中文显示）
_popup_font = None

# 系统图标缓存（icon_type → HICON 句柄）
_system_icons = {}

# 窗口过程函数引用（防止被 Python 垃圾回收）
_wnd_proc_ref = None


def _popup_wnd_proc(hwnd, msg, wparam, lparam):
    """
    原生弹窗的窗口过程函数

    思路：
        处理三种核心消息：
        1. WM_PAINT：绘制系统图标 + 乐器信息文字
           - 用 BeginPaint 获取设备上下文
           - 用 DrawIcon 绘制 32x32 系统图标
           - V7.1：用 ExtTextOut 逐行绘制中文文字（TextOut 在 pywin32 中不存在）
           - 用 EndPaint 结束绘制
        2. WM_TIMER：定时器触发（0.5 秒后），销毁窗口
           - V7.1：用 ctypes.windll.user32.KillTimer 取消定时器（KillTimer 不在 pywin32 中）
           - DestroyWindow 销毁窗口
        3. WM_DESTROY：窗口销毁时清理数据
           - 从 _window_data 字典中移除该窗口的数据
        其他消息交给 DefWindowProc 默认处理
    """
    if msg == win32con.WM_PAINT:
        # --- 绘制窗口内容 ---
        hdc, ps = win32gui.BeginPaint(hwnd)
        data = _window_data.get(hwnd, {})
        icon = data.get("icon", 0)
        text = data.get("text", "")

        # 选择字体（支持中文显示）
        old_font = None
        if _popup_font:
            old_font = win32gui.SelectObject(hdc, _popup_font)

        # 绘制系统图标（32x32，位于左上角）
        if icon:
            win32gui.DrawIcon(hdc, 12, 20, icon)

        # 绘制文字（在图标右侧，逐行绘制）
        # V7.1.5：适配 350×190 窗口，字体 19px，起始 y=15，行高 24
        win32gui.SetBkMode(hdc, win32con.TRANSPARENT)
        y = 15
        for line in text.split("\n"):
            win32gui.ExtTextOut(hdc, 55, y, 0, None, line, None)
            y += 24

        # 恢复旧字体
        if old_font:
            win32gui.SelectObject(hdc, old_font)

        win32gui.EndPaint(hwnd, ps)
        return 0

    elif msg == win32con.WM_TIMER:
        # --- 定时器触发：自动关闭窗口 ---
        # V7.1：KillTimer → ctypes（pywin32 中 KillTimer 不存在）
        ctypes.windll.user32.KillTimer(hwnd, wparam)
        win32gui.DestroyWindow(hwnd)
        return 0

    elif msg == win32con.WM_DESTROY:
        # --- 窗口销毁：清理数据 ---
        _window_data.pop(hwnd, None)
        return 0

    else:
        # 其他消息交给默认处理
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)


# ============================================================
# 第六部分B（V7.1.7 重写）：MVVideoPlayer 类（mpv 外部进程）
# ============================================================

class MVVideoPlayer:
    """
    V9.0：MV 视频播放器（mpv 外部进程，25%缩放，右上角，1.0倍速）

    使用 subprocess.Popen 启动 mpv 独立进程播放视频，完全脱离 Tkinter 事件循环。
    mpv 拥有独立渲染线程和时钟，确保视频按指定倍速播放，不受弹窗密集影响。

    V9.0 正式版：
        - 视频缩放至屏幕 25%（MV_VIDEO_SCALE），放在右上角
        - 倍速 1.0（原速播放）
        - 静音、循环、置顶、无边框
        - 设有避让区域（弹窗不叠在视频上方）
    """

    def __init__(self, parent, video_path, screen_w, screen_h, logger, speed=1.0):
        """
        初始化视频播放器（不开始播放）

        参数：
            parent: 父 tkinter 窗口
            video_path: 视频文件路径
            screen_w: 屏幕宽度
            screen_h: 屏幕高度
            logger: 日志对象
            speed: V9.0 视频倍速（默认 1.0）
        """
        self.logger = logger
        self.parent = parent
        self.video_path = video_path
        self.process = None      # mpv 进程句柄
        self.playing = False     # 是否已开始播放
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.speed = speed       # V9.0：视频倍速
        self._ready = False      # 视频是否就绪

        if not os.path.exists(video_path):
            self.logger.warning(f"视频文件不存在: {video_path}")
            return

        # 检查 mpv 是否可用
        self.mpv_path = self._find_mpv_path()
        if not self.mpv_path:
            self.logger.error("未找到 mpv.exe，请确保已安装 mpv 并加入 PATH")
            return

        # V9.0：计算 25% 缩放尺寸（同比例缩放，保持 16:9 宽高比）
        native_w, native_h = 1280, 720
        max_w = int(screen_w * MV_VIDEO_SCALE)
        max_h = int(screen_h * MV_VIDEO_SCALE)
        scale = min(max_w / native_w, max_h / native_h)
        self.video_w = int(native_w * scale)
        self.video_h = int(native_h * scale)

        # V9.0：视频放在右上角（留 10px 边距）
        margin = 10
        self.video_x = screen_w - self.video_w - margin
        self.video_y = margin

        # 视频避让区域（加 10px 边距）
        self.zone = (
            self.video_x - margin,
            self.video_y - margin,
            self.video_w + margin * 2,
            self.video_h + margin * 2,
        )

        self._ready = True
        self.logger.info(
            f"MV视频: {self.video_w}x{self.video_h} @ ({self.video_x}, {self.video_y}) "
            f"倍速: {self.speed}  避让区: {self.zone}")
        self.logger.info("MV视频播放器已初始化（mpv 25%缩放），等待音乐同步启动")

    def _find_mpv_path(self):
        """搜索系统中的 mpv.exe 路径"""
        # 优先检查配置的路径
        if os.path.isfile(MPV_PATH):
            return MPV_PATH
        # 检查 PATH 环境变量
        for path in os.environ.get("PATH", "").split(os.pathsep):
            mpv_path = os.path.join(path, "mpv.exe")
            if os.path.isfile(mpv_path):
                return mpv_path
        # 检查常见安装目录
        common_paths = [
            r"C:\Program Files\mpv",
            r"C:\Program Files (x86)\mpv",
            os.path.expanduser(r"~\AppData\Local\mpv"),
            os.path.expanduser(r"~\scoop\apps\mpv\current"),
            os.path.expanduser(r"~\mpv"),
            r"C:\Users\liuenci\Downloads\Compressed\mpv-x86_64-v3-20260809-git-dd5d17d328",
        ]
        for path in common_paths:
            mpv_path = os.path.join(path, "mpv.exe")
            if os.path.isfile(mpv_path):
                return mpv_path
        return None

    def start_playback(self):
        """V9.0：启动 mpv 进程播放视频（25%缩放，1.0倍速，与音乐同步）"""
        if not self._ready or self.playing:
            return
        self.playing = True

        cmd = [
            self.mpv_path,
            self.video_path,
            "--no-audio",             # 静音
            "--loop-file=inf",        # 无限循环
            "--ontop",                # 置顶
            "--no-border",            # 无边框
            "--force-window=yes",     # 强制创建窗口
            f"--speed={self.speed:.5f}",  # V9.0：视频倍速（1.00000）
            f"--geometry={self.video_w}x{self.video_h}+{self.video_x}+{self.video_y}",
            "--title=MV Video",
        ]

        self.logger.info(f"启动 mpv (25%, speed={self.speed:.5f}): {' '.join(cmd)}")
        try:
            self.process = subprocess.Popen(
                cmd,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )
            self.logger.info("MV视频开始播放（mpv 外部进程，与音乐同步）")
        except Exception as e:
            self.logger.error(f"启动 mpv 失败: {e}")
            self.playing = False

    def stop(self):
        """停止视频播放，终止 mpv 进程"""
        self.playing = False
        if self.process is not None:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
                self.logger.info("mpv 进程已终止")
            except Exception as e:
                self.logger.warning(f"终止 mpv 进程失败: {e}")
                try:
                    self.process.kill()
                except Exception:
                    pass
            self.process = None

    def get_zone(self):
        """V9.0：返回视频避让区域 (x, y, w, h)"""
        if self._ready:
            return self.zone
        return None


# ============================================================
# 第六部分C（V9.1 新增）：LRC 歌词解析 + 歌词悬浮窗
# ============================================================

def parse_lrc(lrc_path):
    """
    V9.1：解析 LRC 歌词文件 → [(时间秒, 歌词文本), ...]（按时间升序）

    支持的格式（一行可含多个时间标签，多标签时文本会展开成多行）：
        [00:12.50]歌词文本
        [01:23]歌词文本
        [00:12.50][01:30.20]重复段歌词
    """
    lines = []
    try:
        with open(lrc_path, "r", encoding="utf-8") as f:
            raw_lines = f.readlines()
    except OSError:
        return lines

    tag_re = re.compile(r"\[(\d{1,2}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
    for raw in raw_lines:
        raw = raw.strip()
        if not raw:
            continue
        tags = tag_re.findall(raw)
        if not tags:
            continue  # 元信息行 [ti:xxx] 等直接跳过
        text = tag_re.sub("", raw).strip()
        for mm, ss, frac in tags:
            t = int(mm) * 60 + int(ss)
            if frac:
                t += int(frac) / (10 ** len(frac))   # [..50]→0.5s, [..345]→0.345s
            lines.append((t, text))
    lines.sort(key=lambda x: x[0])
    return lines


class LyricsWindow:
    """
    V9.1 功能3：歌词悬浮窗（无边框、半透明、置顶、不抢焦点）

    设计：
        - 窗口在弹窗工作线程中创建并重绘（复用现有消息泵，不新增线程）
        - WS_EX_LAYERED + SetLayeredWindowAttributes(LWA_ALPHA) 实现整窗半透明
        - 半透明白色背景 + 黑色居中文字（WM_PAINT 时绘制）
        - tick() 每帧被调用：仅当"当前歌词行"变化时才 InvalidateRect 重绘，
          实际重绘频率 ≈ 歌词行切换频率（几秒一次），对弹窗性能零影响
        - 与弹窗系统完全独立：独立的窗口类、独立的 hwnd、不受 MAX_POPUPS 限制
    """

    WND_CLASS = "V910LyricsWindow"
    LWA_ALPHA = getattr(win32con, "LWA_ALPHA", 0x00000002)

    def __init__(self, logger, lrc_path, screen_w, screen_h):
        self.logger = logger
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.hwnd = None
        self.font = None
        self.lines = parse_lrc(lrc_path) if LYRICS_ENABLED and os.path.exists(lrc_path) else []
        self.current_time = -1.0   # 换算到"人声时间轴"的当前时间
        self.current_index = -1
        self.current_text = ""
        self._wnd_proc_ref = self._wnd_proc   # 防止窗口过程被垃圾回收
        if LYRICS_ENABLED:
            if self.lines:
                self.logger.info(
                    f"歌词加载成功: {len(self.lines)} 行 | "
                    f"首行 t={self.lines[0][0]:.2f}s 末行 t={self.lines[-1][0]:.2f}s")
            else:
                self.logger.warning(f"歌词文件不存在或无法解析: {lrc_path}")

    def create(self):
        """在弹窗工作线程中创建歌词悬浮窗（由 Win32PopupManager._worker_loop 调用）"""
        if not LYRICS_ENABLED or self.hwnd is not None:
            return
        try:
            # 注册窗口类（白色画刷 = 半透明白底）
            wc = win32gui.WNDCLASS()
            wc.style = win32con.CS_HREDRAW | win32con.CS_VREDRAW
            wc.lpfnWndProc = self._wnd_proc
            wc.hInstance = win32api.GetModuleHandle(None)
            wc.hCursor = win32gui.LoadCursor(0, win32con.IDC_ARROW)
            wc.hbrBackground = win32gui.GetStockObject(win32con.WHITE_BRUSH)
            wc.lpszClassName = self.WND_CLASS
            try:
                win32gui.RegisterClass(wc)
            except Exception:
                pass  # 已注册过（多次启动）

            # 歌词专用字体
            try:
                lf = win32gui.LOGFONT()
                lf.lfHeight = LYRICS_FONT_SIZE
                lf.lfWeight = 700
                lf.lfCharSet = win32con.DEFAULT_CHARSET
                lf.lfFaceName = "Microsoft YaHei"
                self.font = win32gui.CreateFontIndirect(lf)
            except Exception:
                self.font = None

            x = (self.screen_w - LYRICS_WIDTH) // 2
            y = 10 if LYRICS_AT_TOP else self.screen_h - LYRICS_HEIGHT - PHYSICS_TASKBAR_HEIGHT - 10
            # V10 修复2：记录歌词窗口矩形（含 10px 边距），供禁区避让使用
            self.zone = (max(0, x - 10), max(0, y - 10),
                         LYRICS_WIDTH + 20, LYRICS_HEIGHT + 20)
            self.hwnd = win32gui.CreateWindowEx(
                win32con.WS_EX_LAYERED | win32con.WS_EX_TOPMOST |
                win32con.WS_EX_NOACTIVATE | win32con.WS_EX_TOOLWINDOW,
                self.WND_CLASS, "歌词", win32con.WS_POPUP,
                x, y, LYRICS_WIDTH, LYRICS_HEIGHT,
                0, 0, win32api.GetModuleHandle(None), None)

            # 整窗半透明（LWA_ALPHA：颜色键 0 不用，透明度用 alpha 值）
            win32gui.SetLayeredWindowAttributes(self.hwnd, 0, LYRICS_ALPHA, self.LWA_ALPHA)
            win32gui.ShowWindow(self.hwnd, win32con.SW_SHOWNOACTIVATE)
            win32gui.InvalidateRect(self.hwnd, None, True)
            self.logger.info(
                f"歌词悬浮窗已创建: {LYRICS_WIDTH}x{LYRICS_HEIGHT} @ ({x},{y}) "
                f"alpha={LYRICS_ALPHA} 置顶={'顶部' if LYRICS_AT_TOP else '底部'}")
        except Exception as e:
            self.logger.error(f"歌词悬浮窗创建失败: {e}")
            self.hwnd = None

    def get_zone(self):
        """V10 修复2：返回歌词窗口禁区矩形 (x, y, w, h)；未创建时返回 None"""
        return getattr(self, "zone", None)

    def set_current_time(self, t):
        """设置当前播放时间（换算到人声时间轴：music_time - 人声起点 + 手动偏移）"""
        self.current_time = t

    def tick(self):
        """工作线程每帧调用：行变化时才触发重绘（几秒一次，开销可忽略）"""
        if self.hwnd is None or not self.lines or self.current_time < 0:
            return
        idx = self.current_index
        n = len(self.lines)
        # 前进：找到当前时间已覆盖的最后一行的位置（LRC 排序后线性推进，O(总行数) 最坏）
        while idx + 1 < n and self.lines[idx + 1][0] <= self.current_time:
            idx += 1
        # 回退（如拖动进度条 / 重新播放）
        while idx >= 0 and self.lines[idx][0] > self.current_time:
            idx -= 1
        text = self.lines[idx][1] if idx >= 0 else ""
        if idx != self.current_index or text != self.current_text:
            self.current_index = idx
            self.current_text = text
            win32gui.InvalidateRect(self.hwnd, None, True)

    def destroy(self):
        """销毁歌词窗口（播放停止/结束时调用）"""
        if self.hwnd is not None:
            try:
                win32gui.DestroyWindow(self.hwnd)
            except Exception:
                pass
            self.hwnd = None

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        if msg == win32con.WM_PAINT:
            hdc, ps = win32gui.BeginPaint(hwnd)
            rect = win32gui.GetClientRect(hwnd)
            w = rect[2] - rect[0]
            h = rect[3] - rect[1]
            # 半透明白色背景（透明度由 SetLayeredWindowAttributes 控制）
            brush = win32gui.GetStockObject(win32con.WHITE_BRUSH)
            win32gui.FillRect(hdc, rect, brush)
            # 黑色居中文字
            old_font = None
            if self.font:
                old_font = win32gui.SelectObject(hdc, self.font)
            win32gui.SetBkMode(hdc, win32con.TRANSPARENT)
            win32gui.SetTextColor(hdc, win32api.RGB(0, 0, 0))
            text = self.current_text
            if text:
                tw, th = win32gui.GetTextExtentPoint32(hdc, text)
                win32gui.ExtTextOut(hdc, max((w - tw) // 2, 0), max((h - th) // 2, 0),
                                    0, None, text, None)
            if old_font:
                win32gui.SelectObject(hdc, old_font)
            win32gui.EndPaint(hwnd, ps)
            return 0
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)


# ============================================================
# 第七部分（V7.0 新增）：Win32PopupManager 类
# ============================================================

class Win32PopupManager:
    """
    原生 Windows 弹窗管理器（V7.1.7：mpv外部进程 + MV视频避让 + 数学错开 + 区域交换 + 随机窗口）

    核心设计：
        1. 在独立工作线程中运行 win32gui 消息泵
        2. 主线程通过线程安全队列提交弹窗请求
        3. 工作线程创建原生窗口、设置定时器、处理消息
        4. 每个窗口 0.8 秒后自动销毁

    V7.1.7 继承：
        - 窗口尺寸 350×190，字体 19px
        - MV视频区域避让（弹窗不叠在视频上方）

    V7.1.3 继承：
        - 5种数学位置模式（线性/正弦/利萨茹/随机游走/螺旋）
        - 模式切换（5%概率）
        - 区域交换事件（30%概率每5秒，持续6秒）
        - 随机装饰窗口（8%概率每0.5秒）
        - 打击乐随机抖动（±20px）
    """

    WND_CLASS_NAME = "V900PopupWindow"

    def __init__(self, logger):
        """初始化弹窗管理器"""
        self.logger = logger
        self.screen_w = win32api.GetSystemMetrics(0)  # 屏幕宽度
        self.screen_h = win32api.GetSystemMetrics(1)  # 屏幕高度

        # V7.1.1：每个旋律乐器的生成计数器（用于水平微偏移）
        self._gen_count = {}

        # V7.1.3：每个旋律乐器的当前位置模式
        self._melodic_mode = {}  # instrument -> mode (0~4)

        # V7.1.3：区域交换状态
        self._layout_swap_active = False      # 是否正在交换中
        self._layout_swap_end_time = 0.0      # 交换结束时间
        self._layout_swap_pairs = {}          # 交换映射：原乐器名 -> 临时base_x

        # V7.1.3：随机窗口计时器
        self._last_random_check = 0.0         # 上次检查随机窗口的时间

        # V7.1.3：所有乐器名列表（用于随机窗口）
        self._all_instruments = []             # 外部通过 set_all_instruments 设置

        # V9.0：多个避让区域列表 [(name, x, y, w, h), ...]
        self._avoid_zones = []

        # V9.1 功能1：打击乐器物理弹跳状态
        self._physics_windows = {}   # instrument -> {"hwnd","x","y","vx","vy","exiting"}
        self._will_play_soon = set() # 主线程每帧更新：未来 1 秒内会发声的乐器

        # V9.1 功能2：旋律乐器动态锚点
        self._melodic_anchor = {}        # instrument -> (x, y) 当前锚点
        self._anchor_next_switch = {}    # instrument -> 下次切换时间

        # V9.1 功能3：歌词悬浮窗（窗口在弹窗工作线程中创建，逻辑完全独立）
        self.lyrics = LyricsWindow(logger, LYRICS_PATH, self.screen_w, self.screen_h)
        self._lyrics_sync_offset = 0.0   # 人声起点（= 第一个 MIDI 事件时间），主线程设置
        self._current_time = 0.0         # 主线程每帧更新当前播放时间

        # V9.4 功能2：旋律乐器曲线相位（连续时间驱动，音符间断不重置）
        self._melodic_phase = {}         # instrument -> 相位（弧度）
        self._phase_last_time = None     # 上次相位推进时间（秒）

        # V9.5 功能5：非军鼓打击乐"左右撞墙"窗口
        self._drop_windows = {}          # instrument -> {"hwnd","x","y","base_x","base_y",
                                         #                "vx","vy","mode","phase","swing_total",
                                         #                "discarded"}   # V10: 已抛弃标记
        self._perc_trigger_times = {}    # instrument -> [触发时间,...]（1秒滑动窗口，算 N）

        # V10 修复3：主旋律大步长蛇形错开状态
        self._stagger_offset = {}        # instrument -> [累积水平错开, 累积垂直错开]
        self._stagger_dir = {}           # instrument -> [水平方向±1, 垂直方向±1]

        # V10 修复4：打击乐 6 边位置池状态
        self._perc_edge = {}             # instrument -> 已分配的边（固定，不换边）
        self._perc_edge_gen = {}         # instrument -> 沿边生成计数（蛇形错开）
        self._perc_edge_counter = 0      # 轮转分配计数器（前 6 种乐器各占一条边）

        # 请求队列（线程安全）
        self._queue = _queue.Queue()

        # 工作线程
        self._worker_thread = None
        self._running = False

        # 保持窗口过程函数引用（防止被垃圾回收）
        global _wnd_proc_ref
        _wnd_proc_ref = _popup_wnd_proc

    def set_all_instruments(self, instruments):
        """V7.1.3：设置所有乐器名列表（用于随机装饰窗口）"""
        self._all_instruments = list(instruments)

    def add_avoid_zone(self, name, zone):
        """V9.0：添加一个避让区域 (x, y, w, h)"""
        if zone:
            self._avoid_zones.append((name, zone[0], zone[1], zone[2], zone[3]))
            self.logger.info(f"避让区域已添加: {name} → {zone}")

    def _avoid_all_zones(self, x, y):
        """
        V9.0：检查所有避让区域，若窗口与任一区域重叠则推开

        参数：
            x, y: 窗口左上角坐标

        返回：
            调整后的 (x, y)
        """
        if not self._avoid_zones:
            return x, y

        for _ in range(len(self._avoid_zones) + 1):
            moved = False
            for name, vx, vy, vw, vh in self._avoid_zones:
                if (x + POPUP_WIDTH > vx and x < vx + vw and
                        y + POPUP_HEIGHT > vy and y < vy + vh):
                    x, y = self._push_out_of_zone(x, y, vx, vy, vw, vh)
                    moved = True
            if not moved:
                break

        return max(0, min(x, self.screen_w - POPUP_WIDTH)), max(0, min(y, self.screen_h - POPUP_HEIGHT))

    def _push_out_of_zone(self, x, y, vx, vy, vw, vh):
        """将窗口推到指定区域的外侧（最近方向）"""
        candidates = []
        nx = vx - POPUP_WIDTH
        if nx >= 0:
            candidates.append((abs(nx - x) + abs(vy - y), nx, y))
        nx = vx + vw
        if nx + POPUP_WIDTH <= self.screen_w:
            candidates.append((abs(nx - x) + abs(vy - y), nx, y))
        ny = vy - POPUP_HEIGHT
        if ny >= 0:
            candidates.append((abs(vx - x) + abs(ny - y), x, ny))
        ny = vy + vh
        if ny + POPUP_HEIGHT <= self.screen_h:
            candidates.append((abs(vx - x) + abs(ny - y), x, ny))

        if candidates:
            candidates.sort(key=lambda c: c[0])
            _, x, y = candidates[0]
        else:
            y = max(0, min(y, self.screen_h - POPUP_HEIGHT))
            x = max(0, min(x, self.screen_w - POPUP_WIDTH))

        return x, y

    def check_layout_swap(self, current_time):
        """
        V7.1.3：检查并触发布局交换事件

        每 LAYOUT_SWAP_CHECK_INTERVAL 秒检查一次
        以 LAYOUT_SWAP_PROB 概率触发交换
        交换持续 LAYOUT_SWAP_DURATION 秒后自动恢复
        """
        # 如果正在交换中，检查是否到期
        if self._layout_swap_active:
            if current_time >= self._layout_swap_end_time:
                self._layout_swap_active = False
                self._layout_swap_pairs = {}
                self.logger.info(f"区域交换结束，恢复正常布局 (t={current_time:.1f}s)")
            return

        # 未在交换中，检查是否触发
        elapsed = current_time - getattr(self, '_last_swap_check', 0.0)
        if elapsed < LAYOUT_SWAP_CHECK_INTERVAL:
            return

        self._last_swap_check = current_time

        if random.random() < LAYOUT_SWAP_PROB:
            # 随机选择两个旋律乐器交换分区
            melodic_insts = list(MELODIC_POSITIONS.keys())
            if len(melodic_insts) >= 2:
                inst_a, inst_b = random.sample(melodic_insts, 2)
                base_x_a = MELODIC_POSITIONS[inst_a]["base_x"]
                base_x_b = MELODIC_POSITIONS[inst_b]["base_x"]
                self._layout_swap_pairs = {inst_a: base_x_b, inst_b: base_x_a}
                self._layout_swap_active = True
                self._layout_swap_end_time = current_time + LAYOUT_SWAP_DURATION
                self.logger.info(
                    f"区域交换触发：{inst_a}↔{inst_b} "
                    f"(t={current_time:.1f}s, 持续{LAYOUT_SWAP_DURATION}s)")

    def maybe_create_random_window(self, current_time):
        """
        V7.1.3：随机生成装饰窗口

        每 RANDOM_WINDOW_INTERVAL 秒检查一次
        以 RANDOM_WINDOW_PROB 概率生成
        """
        if not self._running or not self._all_instruments:
            return

        elapsed = current_time - self._last_random_check
        if elapsed < RANDOM_WINDOW_INTERVAL:
            return

        self._last_random_check = current_time

        if random.random() < RANDOM_WINDOW_PROB:
            # 随机选择乐器
            instrument = random.choice(self._all_instruments)
            # 随机音符符号
            note_symbol = random.choice(RANDOM_WINDOW_NOTES)
            # 全屏随机位置
            x = random.randint(0, self.screen_w - POPUP_WIDTH)
            y = random.randint(0, self.screen_h - POPUP_HEIGHT - 50)
            # V7.1.4：避让视频区域
            x, y = self._avoid_all_zones(x, y)
            # 随机图标
            icon_type = random.choice(["info", "warning", "error"])

            text = f"{note_symbol} {note_symbol} {note_symbol}\n" \
                   f"乐器：{instrument}\n" \
                   f"♪ 随机装饰窗口 ♪\n" \
                   f"t = {current_time:.1f}s"

            self._queue.put(("static", text, "人是猫", icon_type, x, y))
            self.logger.debug(
                f"随机窗口: {instrument} {note_symbol} ({x},{y}) t={current_time:.1f}s")

    # ------------------------------------------------------------------
    # V9.1 新增方法区
    # ------------------------------------------------------------------

    def set_current_time(self, t):
        """V9.1：主线程每帧调用，供歌词同步使用"""
        self._current_time = t

    def set_lyrics_sync_offset(self, t):
        """V9.1：设置人声起点（= 第一个 MIDI 事件时间，由 Player.run 自动传入）"""
        self._lyrics_sync_offset = t
        self.logger.info(f"歌词同步基准已设置: 人声起点 = {t:.2f}s")

    def update_will_play_soon(self, soon_set):
        """V9.1：主线程每帧调用，更新'即将发声'乐器集合（物理窗口据此决定继续弹跳或坠落销毁）"""
        self._will_play_soon = soon_set

    def maybe_switch_anchors(self, current_time):
        """
        V9.1 功能2：每隔 8~16 秒随机切换旋律乐器的锚点

        只更新 _melodic_anchor 字典，影响的是"之后新生成的窗口"；
        已存在的窗口由 SetTimer/物理系统管理，按各自原有位置自然销毁，不受影响。
        """
        if not ANCHOR_SWITCH_ENABLED:
            return
        for inst, cfg in MELODIC_ANCHORS.items():
            if inst not in self._anchor_next_switch:
                self._anchor_next_switch[inst] = current_time + random.uniform(
                    ANCHOR_SWITCH_MIN_INTERVAL, ANCHOR_SWITCH_MAX_INTERVAL)
                continue
            if current_time >= self._anchor_next_switch[inst]:
                anchors = cfg["anchors"]
                cur = self._melodic_anchor.get(inst)
                candidates = [a for a in anchors if a != cur] or anchors
                new_anchor = random.choice(candidates)
                self._melodic_anchor[inst] = new_anchor
                self._anchor_next_switch[inst] = current_time + random.uniform(
                    ANCHOR_SWITCH_MIN_INTERVAL, ANCHOR_SWITCH_MAX_INTERVAL)
                self.logger.info(f"锚点切换: {inst} → {new_anchor} (t={current_time:.1f}s)")

    def _physics_ground(self):
        """V9.1：物理窗口的反弹地面 y（任务栏顶部；若注册了 GUI 面板避让区则取其顶部）"""
        ground = self.screen_h - PHYSICS_TASKBAR_HEIGHT
        for name, _vx, vy, _vw, _vh in self._avoid_zones:
            if name == "GUI面板":
                ground = min(ground, vy)
        return ground

    def _plan_bounce(self, y, next_note_time):
        """
        V9.3：预定轨迹规划——计算垂直初速度，使窗口在"下次发声时刻"恰好落回地面

        物理模型（与 _update_physics 完全一致）：
            每帧先 vy += PHYSICS_GRAVITY，再 y += vy。
            因此 N 帧后的位移 = vy*N + g*N*(N+1)/2。

        已知：当前高度 y、地面 G、距下次发声的秒数 gap = next_note_time - 当前时间，
        令 N = gap / 帧间隔，解方程 y + vy*N + g*N*(N+1)/2 = G，得：
            vy = (G - y - g*N*(N+1)/2) / N

        这样窗口"提前算好要在空中飘多久、以多快的速度上去"，
        到点自然落回地面迎接下一次弹起，全程无瞬移。

        返回 None 表示不重规划（间隔太短/太长/无下次音符 → 保持现有运动）。
        """
        if next_note_time is None:
            return None
        gap = next_note_time - self._current_time
        # 边界加 1e-6 容差（浮点表示误差：如 1.4 可能表示为 1.4000000000000004）
        if not (PHYSICS_PLAN_MIN_GAP - 1e-6 <= gap <= PHYSICS_PLAN_MAX_GAP + 1e-6):
            return None
        n_frames = max(1, round(gap / PHYSICS_FRAME_INTERVAL))
        target_y = float(self._physics_ground() - POPUP_HEIGHT)
        vy = (target_y - y - PHYSICS_GRAVITY * n_frames * (n_frames + 1) / 2.0) / n_frames
        # 限制速度区间：上升不超过上限（防飞出屏幕），下坠不超过 30（防瞬间砸地）
        vy = max(-PHYSICS_PLAN_MAX_UP_VY, min(vy, 30.0))
        return vy

    def _spawn_physics_window(self, instrument, text, icon_type, next_note_time=None):
        """
        V9.1 功能1：物理打击乐器窗口的创建/复用（在弹窗工作线程中执行）

        V9.3 重写复用逻辑（消除瞬移）：
            - 每乐器最多 1 个活跃窗口：已有窗口 → 只更新文字 + 重规划轨迹
            - 重规划：已知下次发声时刻，反解垂直速度让窗口"自然飘落"恰好着陆
              （间隔 0.3~1.4 秒内精确；过短/过长/无下次 → 保持现有运动，绝不重置位置）
            - 首次 → 在左/右两侧边缘底部创建新窗口（避开中央旋律区）
            - 物理窗口不设 SetTimer，生命周期完全由 _update_physics 管理
        """
        state = self._physics_windows.get(instrument)
        is_new = state is None
        ground = self._physics_ground()

        if is_new:
            # 首次创建：随机选左侧或右侧边缘底部
            # V9.2 修复：原右侧区间 randint(screen_w - MARGIN, screen_w - WIDTH)
            # 在 1920 屏上等于 randint(1600, 1570) → 空区间 ValueError，已修复
            side = random.choice([-1, 1])
            x_right_limit = max(0, self.screen_w - POPUP_WIDTH)
            if side < 0:
                # 左侧边缘带内随机（窗口左上角 0 ~ EDGE_MARGIN，含窄屏防护）
                x = random.randint(0, max(0, min(PHYSICS_EDGE_MARGIN, x_right_limit)))
            else:
                # 窗口右缘落在屏幕右侧边缘带内：x ∈ [右限 - EDGE_MARGIN, 右限]
                lo = max(0, x_right_limit - PHYSICS_EDGE_MARGIN)
                x = random.randint(lo, x_right_limit)
            y = ground - POPUP_HEIGHT
            # V9.5 功能3：出生点强制避开 GUI 面板 / 视频禁区
            x, y = self._avoid_all_zones(x, y)
            try:
                hwnd = win32gui.CreateWindowEx(
                    win32con.WS_EX_TOPMOST | WS_EX_NOACTIVATE,
                    self.WND_CLASS_NAME, "人是猫",
                    win32con.WS_OVERLAPPED | win32con.WS_CAPTION | win32con.WS_SYSMENU,
                    x, y, POPUP_WIDTH, POPUP_HEIGHT,
                    0, 0, win32api.GetModuleHandle(None), None)
                icon = _system_icons.get(icon_type, _system_icons.get("info", 0))
                if icon:
                    win32gui.SendMessage(hwnd, win32con.WM_SETICON, 0, icon)
                    win32gui.SendMessage(hwnd, win32con.WM_SETICON, 1, icon)
                _window_data[hwnd] = {"text": text, "icon": icon}
                win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)
            except Exception as e:
                self.logger.error(f"物理窗口创建失败({instrument}): {e}")
                return
            state = {"hwnd": hwnd, "x": float(x), "y": float(y),
                     "vx": 0.0, "vy": 0.0, "exiting": False}
            self._physics_windows[instrument] = state
            self.logger.debug(f"物理窗口已创建: {instrument} @ ({x},{y})")
        else:
            # 复用：更新文字并重绘（不重置位置！V9.3 消除瞬移）
            _window_data[state["hwnd"]]["text"] = text
            try:
                win32gui.InvalidateRect(state["hwnd"], None, True)
            except Exception:
                pass

        # V9.3：预定轨迹——已知下次发声时刻，提前算好飘多久、以什么速度落回地面
        planned_vy = self._plan_bounce(state["y"], next_note_time)
        if planned_vy is not None:
            state["vy"] = planned_vy
            state["vx"] = random.uniform(*PHYSICS_VX_RANGE) * random.choice([-1, 1])
            self.logger.debug(
                f"物理弹跳(预定): {instrument} 将于 {next_note_time:.2f}s 落回地面 "
                f"vy={planned_vy:.1f} vx={state['vx']:.1f}")
        elif is_new:
            # 首次创建且无需规划：默认向上弹出（复用窗口则保持现有运动）
            state["vy"] = -random.uniform(*PHYSICS_INITIAL_VY_RANGE)
            state["vx"] = random.uniform(*PHYSICS_VX_RANGE) * random.choice([-1, 1])
            self.logger.debug(
                f"物理弹跳(默认): {instrument} vx={state['vx']:.1f} vy={state['vy']:.1f}")

        state["x"] = max(0.0, min(state["x"], float(self.screen_w - POPUP_WIDTH)))
        state["exiting"] = False

    def _destroy_physics_window(self, instrument):
        """V9.1：销毁某个物理窗口（WM_DESTROY 会自动清理 _window_data）"""
        state = self._physics_windows.pop(instrument, None)
        if state:
            try:
                win32gui.DestroyWindow(state["hwnd"])
            except Exception:
                pass

    def _update_physics(self):
        """
        V9.1 功能1：物理弹跳主循环（工作线程每帧调用，约 10ms/帧）

        每帧：重力加速 → 移动 → 左右边缘反弹 → 触底反弹/穿透坠落 → 出屏销毁
        性能：仅遍历物理乐器窗口（默认 ≤3 个），SetWindowPos 每帧 ≤3 次，开销可忽略
        """
        if not self._physics_windows:
            return
        ground = self._physics_ground()
        for instrument, state in list(self._physics_windows.items()):
            will_play = instrument in self._will_play_soon

            # 重力 + 位移
            state["vy"] += PHYSICS_GRAVITY
            state["x"] += state["vx"]
            state["y"] += state["vy"]

            # 左右边缘反弹（保留 80% 水平能量）
            if state["x"] < 0:
                state["x"] = 0.0
                state["vx"] = abs(state["vx"]) * 0.8
            elif state["x"] > self.screen_w - POPUP_WIDTH:
                state["x"] = float(self.screen_w - POPUP_WIDTH)
                state["vx"] = -abs(state["vx"]) * 0.8

            # 底部处理：发声→反弹；不发声→穿透坠落
            if state["y"] >= ground - POPUP_HEIGHT:
                if state["exiting"] or not will_play:
                    state["exiting"] = True   # 不再反弹，继续坠落
                else:
                    state["y"] = float(ground - POPUP_HEIGHT)
                    state["vy"] = -abs(state["vy"]) * PHYSICS_BOUNCE_DAMPING
                    # 触底反弹时随机改变水平方向
                    state["vx"] = random.uniform(*PHYSICS_VX_RANGE) * random.choice([-1, 1])
                    # 弹跳衰减太弱且仍在发声 → 重新弹起
                    if abs(state["vy"]) < PHYSICS_MIN_BOUNCE_VY:
                        state["vy"] = -random.uniform(*PHYSICS_INITIAL_VY_RANGE)

            # 坠出屏幕底部 → 销毁
            if state["y"] > self.screen_h + POPUP_HEIGHT:
                self._destroy_physics_window(instrument)
                continue

            # V9.5 功能3：禁区避让（GUI面板/视频区域）；坠落离场时例外，
            # 否则会被推回屏内、永远掉不出去。
            if not state["exiting"]:
                state["x"], state["y"] = self._avoid_all_zones(state["x"], state["y"])

            # 应用位置（不改变 Z 序、不抢焦点）
            try:
                win32gui.SetWindowPos(
                    state["hwnd"], None,
                    int(state["x"]), int(state["y"]),
                    POPUP_WIDTH, POPUP_HEIGHT,
                    win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # V9.4 新增方法区
    # ------------------------------------------------------------------

    def update_melodic_phase(self, current_time):
        """
        V9.4 功能2：推进旋律乐器曲线相位（主线程每帧调用）

        关键设计（解决"中断跳变"）：
            - 每个乐器维护独立相位（instrument_phase 字典）；
            - 相位由连续时间驱动：phase += Δt × CELLO_CURVE_SPEED；
            - 音符间断期间本方法照常被调用 → 曲线持续演进；
            - 新音符出现时继承当前相位 → 从曲线当前位置继续，不重置。
        """
        if self._phase_last_time is None:
            self._phase_last_time = current_time
            return
        dt = max(0.0, current_time - self._phase_last_time)
        self._phase_last_time = current_time
        if dt <= 0:
            return
        for inst in MELODIC_POSITIONS:
            self._melodic_phase[inst] = self._melodic_phase.get(inst, 0.0) \
                + dt * CELLO_CURVE_SPEED

    def _pick_perc_edge_position(self, instrument):
        """
        V10 修复4：从"6 边位置池"为打击乐器选择出生位置

        六条边：上边 / 下边（任务栏上方）/ 左边 / 右边 / GUI 上方 / MV 右侧。
        分配策略：
            - 乐器首次触发时"轮转分配"一条边（前 6 种乐器各占一条，不同乐器
              天然分散到不同边，避免堆叠）；
            - 之后同乐器固定在该边（同一区域内），沿边按生成计数蛇形错开
              （每 6 个窗口换向一次）。
        返回 (x, y)，越界由调用方 clamp + _avoid_all_zones 保证合法。
        """
        if instrument not in self._perc_edge:
            # 轮转分配：保证最先出现的 6 种乐器分散到 6 条不同的边
            edges = ["top", "bottom", "left", "right", "above_gui", "right_of_mv"]
            idx = self._perc_edge_counter % len(edges)
            self._perc_edge_counter += 1
            self._perc_edge[instrument] = edges[idx]
            self.logger.debug(f"打击乐 {instrument} 分配到边: {edges[idx]}")
        edge = self._perc_edge[instrument]

        # 沿边蛇形错开：每 6 个窗口换向一次
        gen = self._perc_edge_gen.get(instrument, 0)
        self._perc_edge_gen[instrument] = gen + 1
        step = (gen % 6) * PERCUSSION_EDGE_SPACING
        if (gen // 6) % 2 == 1:
            step = -step

        gui_top = self._physics_ground()          # GUI 面板顶部（或任务栏顶部）
        mv_zone = None                            # 视频禁区 (name, x, y, w, h)
        for z in self._avoid_zones:
            if z[0] == "视频":
                mv_zone = z
                break

        if edge == "top":
            x, y = 100 + step, 50
        elif edge == "bottom":
            x = 100 + step
            y = self.screen_h - PHYSICS_TASKBAR_HEIGHT - POPUP_HEIGHT - 10
        elif edge == "left":
            x, y = 50, 100 + step
        elif edge == "right":
            x = self.screen_w - POPUP_WIDTH - 50
            y = 100 + step
        elif edge == "above_gui":
            x = 200 + step
            y = gui_top - POPUP_HEIGHT - 20
        else:  # right_of_mv：MV 右侧、沿 MV 高度分布
            if mv_zone:
                x = mv_zone[1] + mv_zone[3] + 20
                y = mv_zone[2] + step
            else:  # 未注册视频禁区时退回右边
                x = self.screen_w - POPUP_WIDTH - 50
                y = 100 + step
        x = max(0, min(int(x), self.screen_w - POPUP_WIDTH))
        y = max(0, min(int(y), self.screen_h - POPUP_HEIGHT))
        return x, y

    def _spawn_drop_window(self, instrument, text, icon_type, swing_count, trigger_time):
        """
        V9.5 功能5：非军鼓打击乐"左右撞墙"窗口的创建/复用（弹窗工作线程执行）

        统一规则：1 秒内触发 N 次 → 窗口左右摆动恰好 N 个周期，摆完掉落销毁。
        每乐器最多 1 个活跃窗口；mode 两种：
            "swing" 左右撞墙摆动（swing_total = N 个周期；一次性乐器 N=1）
            "fall"  摆动结束 → 重力下落（不反弹），出屏销毁

        复用规则（V10 修复1：以"已抛弃"标记为准）：
            - 已有窗口 discarded=False → 复用：更新文字、重置摆动计数 N 与相位
            - 已有窗口 discarded=True（已进入掉落销毁）→ 放弃复用，
              直接销毁旧窗口并创建新窗口（绝不传送回原位）
        出生点来自"6 边位置池"（V10 修复4），并应用禁区避让（V9.5 功能3）。
        """
        existing = self._drop_windows.get(instrument)

        if existing is not None and not existing.get("discarded", False):
            # 未抛弃 → 复用：更新文字、重置摆动（N 个周期从零开始计）
            # （setdefault 防御：极端情况下 hwnd 尚未登记 _window_data 也不抛异常）
            _window_data.setdefault(existing["hwnd"], {"text": "", "icon": 0})["text"] = text
            try:
                win32gui.InvalidateRect(existing["hwnd"], None, True)
            except Exception:
                pass
            existing["mode"] = "swing"
            existing["phase"] = 0.0
            existing["swing_total"] = max(1, int(swing_count))
            existing["vy"] = 0.0
            self.logger.debug(
                f"撞墙窗口复用: {instrument} 摆动 {existing['swing_total']} 次 t={trigger_time:.2f}s")
            return

        if existing is not None:
            # V10 修复1：旧窗口已被抛弃（掉落销毁中）→ 放弃复用，销毁并创建新窗口
            self._destroy_drop_window(instrument)

        # V10 修复4：创建新窗口——出生点来自"6 边位置池"（上下左右边/GUI上方/MV右侧）
        x, y = self._pick_perc_edge_position(instrument)
        # V9.5 功能3 + V10 修复2：出生点强制避开 GUI 面板 / 视频 / 歌词禁区
        x, y = self._avoid_all_zones(x, y)
        try:
            hwnd = win32gui.CreateWindowEx(
                win32con.WS_EX_TOPMOST | WS_EX_NOACTIVATE,
                self.WND_CLASS_NAME, "人是猫",
                win32con.WS_OVERLAPPED | win32con.WS_CAPTION | win32con.WS_SYSMENU,
                x, y, POPUP_WIDTH, POPUP_HEIGHT,
                0, 0, win32api.GetModuleHandle(None), None)
            icon = _system_icons.get(icon_type, _system_icons.get("info", 0))
            if icon:
                win32gui.SendMessage(hwnd, win32con.WM_SETICON, 0, icon)
                win32gui.SendMessage(hwnd, win32con.WM_SETICON, 1, icon)
            _window_data[hwnd] = {"text": text, "icon": icon}
            win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)
        except Exception as e:
            self.logger.error(f"撞墙/掉落窗口创建失败({instrument}): {e}")
            return

        self._drop_windows[instrument] = {
            "hwnd": hwnd, "x": float(x), "y": float(y),
            "base_x": float(x), "base_y": float(y),
            "vx": random.uniform(*DROP_FALL_VX_RANGE) * random.choice([-1, 1]),
            "vy": float(DROP_INITIAL_VY),
            "mode": "swing", "phase": 0.0,
            "swing_total": max(1, int(swing_count)),
            "discarded": False,   # V10 修复1：进入掉落销毁时才置 True
        }
        self.logger.debug(
            f"撞墙窗口创建: {instrument} 摆动 {max(1, int(swing_count))} 次 t={trigger_time:.2f}s")

    def _destroy_drop_window(self, instrument):
        """V9.5：销毁非军鼓打击乐窗口（WM_DESTROY 自动清理 _window_data）"""
        state = self._drop_windows.pop(instrument, None)
        if state:
            try:
                win32gui.DestroyWindow(state["hwnd"])
            except Exception:
                pass

    def _update_drop_windows(self):
        """
        V9.5 功能5：非军鼓打击乐窗口每帧更新（工作线程调用，约 10ms/帧）

        swing：左右摆动（sin 曲线，±DROP_SWING_AMP）；累计满 swing_total 个
               周期后 → 转 fall（掉落销毁）
        fall ：重力加速下落（不反弹，且不做禁区避让——保证能掉出屏幕），出屏销毁
        性能：最多十几个窗口 × 每帧一次 SetWindowPos，开销可忽略
        """
        if not self._drop_windows:
            return
        for instrument, st in list(self._drop_windows.items()):
            if st["mode"] == "swing":
                st["phase"] += 2 * math.pi * DROP_SWING_HZ * PHYSICS_FRAME_INTERVAL
                st["x"] = st["base_x"] + DROP_SWING_AMP * math.sin(st["phase"])
                # V9.5 功能3：摆动期间也避开禁区（掉落阶段例外）
                st["x"], st["y"] = self._avoid_all_zones(st["x"], st["y"])
                if st["phase"] >= 2 * math.pi * st["swing_total"]:
                    st["mode"] = "fall"
                    st["vy"] = float(DROP_INITIAL_VY)
                    # V10 修复1：进入掉落销毁 → 打上"已抛弃"标记，之后不再复用
                    st["discarded"] = True
            elif st["mode"] == "fall":
                st["vy"] += DROP_GRAVITY
                st["y"] += st["vy"]
                st["x"] += st["vx"]
                if st["y"] > self.screen_h + POPUP_HEIGHT:
                    self._destroy_drop_window(instrument)
                    continue
            try:
                win32gui.SetWindowPos(
                    st["hwnd"], None,
                    int(st["x"]), int(st["y"]),
                    POPUP_WIDTH, POPUP_HEIGHT,
                    win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)
            except Exception:
                pass

    def _load_icons(self):
        """
        加载 Windows 系统图标

        思路：
            用 win32gui.LoadIcon 加载系统预定义图标
            - IDI_ERROR (32513): 红色 X，对应错误对话框
            - IDI_WARNING (32515): 黄色三角形，对应警告对话框
            - IDI_INFORMATION (32516): 蓝色 i，对应信息对话框
            - IDI_APPLICATION (32512): 默认应用图标
            系统图标是共享资源，不需要 DestroyIcon
        """
        global _system_icons
        _system_icons = {
            "error": win32gui.LoadIcon(0, win32con.IDI_ERROR),
            "warning": win32gui.LoadIcon(0, win32con.IDI_WARNING),
            "info": win32gui.LoadIcon(0, win32con.IDI_INFORMATION),
            "application": win32gui.LoadIcon(0, win32con.IDI_APPLICATION),
        }
        self.logger.info("系统图标加载完成（4 种）")

    def _create_font(self):
        """
        创建字体（支持中文显示）

        V7.1 修复：
            win32gui.CreateFont 在当前 pywin32 版本中不存在
            改用 win32gui.LOGFONT + win32gui.CreateFontIndirect

        思路：
            1. 创建 LOGFONT 结构体，设置字体属性
            2. 用 CreateFontIndirect 创建字体句柄
            3. 如果失败则使用系统默认字体
        """
        global _popup_font
        try:
            lf = win32gui.LOGFONT()
            lf.lfHeight = 19                           # 字体高度（V7.1.5：24→19，用户调整）
            lf.lfWeight = 400                          # FW_NORMAL=400
            lf.lfCharSet = win32con.DEFAULT_CHARSET     # 默认字符集（支持中文）
            lf.lfFaceName = "Microsoft YaHei"           # 微软雅黑
            _popup_font = win32gui.CreateFontIndirect(lf)
            self.logger.info("弹窗字体创建成功（微软雅黑 19px）")
        except Exception as e:
            self.logger.warning(f"字体创建失败，将使用默认字体: {e}")
            _popup_font = None

    def _register_class(self):
        """
        注册窗口类

        思路：
            用 win32gui.WNDCLASS 定义窗口类属性
            - lpfnWndProc 指向全局的 _popup_wnd_proc 函数
            - hbrBackground 使用 COLOR_WINDOW+1（浅灰色背景）
            - lpszClassName 用 "V7PopupWindow" 作为类名
            如果类已注册（多次启动），忽略错误
        """
        wc = win32gui.WNDCLASS()
        wc.style = win32con.CS_HREDRAW | win32con.CS_VREDRAW
        wc.lpfnWndProc = _popup_wnd_proc
        wc.hInstance = win32api.GetModuleHandle(None)
        wc.hIcon = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
        wc.hCursor = win32gui.LoadCursor(0, win32con.IDC_ARROW)
        wc.hbrBackground = win32con.COLOR_WINDOW + 1  # 浅灰色背景
        wc.lpszClassName = self.WND_CLASS_NAME
        try:
            win32gui.RegisterClass(wc)
            self.logger.info(f"窗口类注册成功: {self.WND_CLASS_NAME}")
        except Exception as e:
            self.logger.warning(f"窗口类注册失败（可能已注册）: {e}")

    def _stable_hash(self, text):
        """
        V9.5 功能4：FNV-1a 风格确定性哈希（0~2^32-1）

        不依赖 Python 内置 hash()（str 的 hash 受 PYTHONHASHSEED 随机化影响，
        跨进程不稳定）。本函数对相同输入永远返回相同结果 → 随机游走可复现。
        """
        h = 2166136261
        for ch in text:
            h ^= ord(ch)
            h = (h * 16777619) & 0xFFFFFFFF
        return h

    def _deterministic_offset(self, instrument, current_time):
        """
        V9.5 功能4：时间桶驱动的确定性随机偏移

        把播放时间按 RANDOM_WALK_STEP 切成"时间桶"，桶号 + 乐器名 做稳定哈希，
        映射到 [-RANGE, +RANGE] 的 (dx, dy)：
            - 同一时间桶内偏移固定 → 桶内多个窗口落在同一随机点附近；
            - 跨桶偏移变化 → 整体呈"为所欲为"的随机跳动；
            - 同曲同时刻完全可复现（确定性）。
        """
        bucket = int(current_time // RANDOM_WALK_STEP)
        hx = self._stable_hash(f"{instrument}:x:{bucket}")
        hy = self._stable_hash(f"{instrument}:y:{bucket}")
        dx = (hx % (2 * RANDOM_WALK_RANGE_X + 1)) - RANDOM_WALK_RANGE_X
        dy = (hy % (2 * RANDOM_WALK_RANGE_Y + 1)) - RANDOM_WALK_RANGE_Y
        return float(dx), float(dy)

    def _calculate_melodic_position(self, instrument, frequency, current_time,
                                    midi_note=None):
        """
        旋律乐器窗口位置计算

        参数：
            instrument: 乐器名（中文）
            frequency: 音符频率（Hz）
            current_time: 当前播放时间（秒）
            midi_note: V9.4 新增——变调后的实际音高（MIDI 值）。
                       为空时由 frequency 换算（freq_to_midi）。

        返回：
            (x, y) 窗口左上角坐标

        V9.4 新增（默认开启，优先级最高）：音高动态映射
            - 垂直：归一化音高 → 全屏高度（高音顶部 / 中音中部 / 低音底部）
            - 水平：保留乐器原有分区 + 音高水平偏移（高音偏左、低音偏右）
            - 大提琴额外叠加"优美曲线"（相位延续，不重置）

        V9.3 锚点模式 / V7.1.3 五种数学模式在 PITCH_MAP_ENABLED=False 时生效。
        """
        pos = MELODIC_POSITIONS.get(instrument)
        if pos is None:
            x = random.randint(100, self.screen_w - POPUP_WIDTH - 100)
            y = random.randint(100, self.screen_h - POPUP_HEIGHT - 100)
            return x, y

        # ============================================================
        # V9.5 功能4：主旋律"为所欲为"随机游走（默认开启，优先级最高）
        # 锚点 = MELODIC_ANCHORS 首个锚点；偏移 = 时间桶 + 确定性稳定哈希
        # → 窗口在锚点周围随机跳动，但同曲同时刻完全可复现。
        # 大提琴"优美曲线"仍叠加其上（相位延续）。
        # ============================================================
        if RANDOM_WALK_ENABLED:
            anchor_cfg = MELODIC_ANCHORS.get(instrument)
            anchor = anchor_cfg["anchors"][0] if anchor_cfg else (400, 300)
            dx, dy = self._deterministic_offset(instrument, current_time)

            # V10 修复3：大步长蛇形错开（水平 60px / 垂直 40px）+
            # 撞屏幕边界或禁区时反向偏移（小物理反弹），直到窗口落在合法区域
            off = self._stagger_offset.setdefault(instrument, [0.0, 0.0])
            d = self._stagger_dir.setdefault(instrument, [1, 1])
            x = anchor[0] + dx + off[0]
            y = anchor[1] + dy + off[1]

            # 屏幕边界 → 反向（小物理反弹）
            if x < 0 or x > self.screen_w - POPUP_WIDTH:
                d[0] *= -1
            if y < 0 or y > self.screen_h - POPUP_HEIGHT:
                d[1] *= -1
            # 撞禁区（GUI/视频/歌词）→ 被推开说明撞上禁区，反向
            ax, ay = self._avoid_all_zones(x, y)
            if int(ax) != int(x):
                d[0] *= -1
            if int(ay) != int(y):
                d[1] *= -1
            x, y = ax, ay

            # 累积下一步错开（限幅防漂走；达到限幅时反向，保证持续蛇形不错停滞）
            max_off_x = MELODIC_STAGGER_X * MELODIC_STAGGER_MAX
            max_off_y = MELODIC_STAGGER_Y * MELODIC_STAGGER_MAX
            if off[0] + d[0] * MELODIC_STAGGER_X > max_off_x \
                    or off[0] + d[0] * MELODIC_STAGGER_X < -max_off_x:
                d[0] *= -1
            if off[1] + d[1] * MELODIC_STAGGER_Y > max_off_y \
                    or off[1] + d[1] * MELODIC_STAGGER_Y < -max_off_y:
                d[1] *= -1
            off[0] = max(-max_off_x, min(max_off_x, off[0] + d[0] * MELODIC_STAGGER_X))
            off[1] = max(-max_off_y, min(max_off_y, off[1] + d[1] * MELODIC_STAGGER_Y))

            # 大提琴曲线叠加（相位由连续时间驱动，音符间断不重置）
            if instrument == "大提琴" and CELLO_CURVE_ENABLED:
                phase = self._melodic_phase.get(instrument, 0.0)
                x += CELLO_CURVE_AMP_X * math.cos(phase * 0.9)
                y += CELLO_CURVE_AMP_Y * math.sin(phase)

            x = max(0, min(int(x), self.screen_w - POPUP_WIDTH))
            y = max(0, min(int(y), self.screen_h - POPUP_HEIGHT))
            return x, y

        # ============================================================
        # V9.4 功能1+2：音高动态映射 + 大提琴优美曲线（RANDOM_WALK 关闭时生效）
        # ============================================================
        if PITCH_MAP_ENABLED:
            # 1) 归一化音高 0~1（用变调后的实际音高；1=该乐器音域最高音）
            if midi_note is None:
                midi_note = freq_to_midi(frequency)
            span = pos["midi_max"] - pos["midi_min"]
            normalized = (midi_note - pos["midi_min"]) / span if span else 0.5
            normalized = max(0.0, min(1.0, normalized))

            # 2) 垂直：高音 → 屏幕上方（PITCH_MAP_MIN_Y）；低音 → 屏幕下方
            max_y = self.screen_h - PITCH_MAP_BOTTOM_MARGIN
            y = PITCH_MAP_MIN_Y + (1.0 - normalized) * (max_y - PITCH_MAP_MIN_Y)

            # 3) 水平：保留乐器原有水平分区 + 音高偏移（高音偏左、低音偏右）
            x = pos["base_x"] + (1.0 - normalized) * pos["zone_width"]

            # 4) V9.4 功能2：大提琴"优美曲线"叠加（战场主宰感）
            #    相位由连续时间驱动（update_melodic_phase 每帧推进），
            #    音符间断期间曲线继续演进 → 新音符从曲线当前位置继续，
            #    不会回到起点造成跳变。
            if instrument == "大提琴" and CELLO_CURVE_ENABLED:
                phase = self._melodic_phase.get(instrument, 0.0)
                x += CELLO_CURVE_AMP_X * math.cos(phase * 0.9)
                y += CELLO_CURVE_AMP_Y * math.sin(phase)

            x = max(0, min(int(x), self.screen_w - POPUP_WIDTH))
            y = max(0, min(int(y), self.screen_h - POPUP_HEIGHT))
            return x, y

        # V9.1 功能2：动态分区切换（锚点模式）
        # 开启时优先级高于下面的 5 种数学位置模式与区域交换；
        # 关闭（ANCHOR_SWITCH_ENABLED=False）时本段完全跳过，行为与 v9.0 一致。
        if ANCHOR_SWITCH_ENABLED and instrument in MELODIC_ANCHORS:
            cfg = MELODIC_ANCHORS[instrument]
            count = self._gen_count.get(instrument, 0)
            self._gen_count[instrument] = count + 1
            anchor = self._melodic_anchor.get(instrument, cfg["anchors"][0])
            midi_note = freq_to_midi(frequency)
            span = pos["midi_max"] - pos["midi_min"]
            normalized = (midi_note - pos["midi_min"]) / span if span else 0.5
            normalized = max(0.0, min(1.0, normalized))
            # 位置 = 锚点 + 水平步进 + 音高垂直偏移（高音在上、低音在下）
            x = anchor[0] + (count * cfg["offset_x"]) % cfg["zone_width"]
            y = anchor[1] + (1.0 - normalized) * cfg["height"]
            x = max(0, min(int(x), self.screen_w - POPUP_WIDTH))
            y = max(0, min(int(y), self.screen_h - POPUP_HEIGHT))
            return x, y

        # 获取或初始化模式
        mode = self._melodic_mode.get(instrument, 0)

        # V7.1.3：5% 概率切换模式
        if random.random() < MODE_SWITCH_PROB:
            mode = (mode + 1) % NUM_POSITION_MODES
            self._melodic_mode[instrument] = mode
            self.logger.debug(f"{instrument} 位置模式切换到 {mode}")

        # 生成计数器递增
        count = self._gen_count.get(instrument, 0)
        self._gen_count[instrument] = count + 1

        # V7.1.3：区域交换时使用临时 base_x
        base_x = pos["base_x"]
        if self._layout_swap_active and instrument in self._layout_swap_pairs:
            base_x = self._layout_swap_pairs[instrument]

        # 音高归一化
        midi = freq_to_midi(frequency)
        midi_min = pos["midi_min"]
        midi_max = pos["midi_max"]
        normalized = (midi - midi_min) / (midi_max - midi_min)
        normalized = max(0.0, min(1.0, normalized))

        # 根据模式计算位置
        if mode == 0:
            # --- 模式0：线性音高映射（原版）---
            x = base_x + (count * pos["offset_x"]) % pos["zone_width"]
            y = pos["min_y"] + (1.0 - normalized) * (pos["max_y"] - pos["min_y"])

        elif mode == 1:
            # --- 模式1：正弦波 ---
            t = current_time * 0.5
            phase = count * 0.3
            x = base_x + (count * pos["offset_x"]) % pos["zone_width"] \
                + 80 * math.sin(2 * math.pi * 0.2 * t + phase)
            y_linear = pos["min_y"] + (1.0 - normalized) * (pos["max_y"] - pos["min_y"])
            y = y_linear + 60 * math.cos(2 * math.pi * 0.3 * t + phase)

        elif mode == 2:
            # --- 模式2：利萨茹曲线 ---
            t = count * 0.15
            zone_center_x = base_x + pos["zone_width"] / 2
            zone_center_y = (pos["min_y"] + pos["max_y"]) / 2
            x = zone_center_x + 120 * math.sin(2 * math.pi * 0.3 * t)
            y = zone_center_y + 80 * math.sin(2 * math.pi * 0.4 * t + math.pi / 3)

        elif mode == 3:
            # --- 模式3：随机游走 ---
            x = base_x + random.randint(0, pos["zone_width"])
            y = pos["min_y"] + random.random() * (pos["max_y"] - pos["min_y"])

        elif mode == 4:
            # --- 模式4：螺旋 ---
            t = count * 0.2
            zone_center_x = base_x + pos["zone_width"] / 2
            zone_center_y = (pos["min_y"] + pos["max_y"]) / 2
            radius = 50 + (t % 5) * 20
            angle = t * 0.8
            x = zone_center_x + radius * math.cos(angle)
            y = zone_center_y + radius * math.sin(angle)

        else:
            x = base_x + (count * pos["offset_x"]) % pos["zone_width"]
            y = pos["min_y"] + (1.0 - normalized) * (pos["max_y"] - pos["min_y"])

        # 边界限制
        x = max(0, min(int(x), self.screen_w - POPUP_WIDTH))
        y = max(0, min(int(y), self.screen_h - POPUP_HEIGHT))

        return x, y

    def _calculate_percussion_position(self, instrument):
        """
        V7.1.3：打击乐器格子阵位置 + 随机抖动

        参数：
            instrument: 打击乐器名（如"低音鼓"、"军鼓"）

        返回：
            (x, y) 窗口左上角坐标

        V7.1.3 改动：在固定位置基础上增加 ±20px 随机抖动，形成散落感
        """
        pos = PERCUSSION_POSITIONS.get(instrument)
        if pos is not None:
            # V7.1.3：固定位置 + 随机抖动
            x = pos["x"] + random.randint(-PERCUSSION_JITTER, PERCUSSION_JITTER)
            y = pos["y"] + random.randint(-PERCUSSION_JITTER, PERCUSSION_JITTER)
        else:
            # 未配置的打击乐：右下角随机兜底
            x = random.randint(1000, self.screen_w - POPUP_WIDTH)
            y = random.randint(500, self.screen_h - POPUP_HEIGHT - 50)

        # 边界限制
        x = max(0, min(x, self.screen_w - POPUP_WIDTH))
        y = max(0, min(y, self.screen_h - POPUP_HEIGHT))

        return x, y

    def create_popup(self, text, title, icon_type, instrument_name,
                     is_percussion=False, frequency=440.0, current_time=0.0,
                     next_note_time=None, midi_note=None):
        """
        请求创建一个弹窗（线程安全）

        参数：
            text: 窗口内容文字（多行，用 \\n 分隔）
            title: 窗口标题（如"错误"、"警告"等）
            icon_type: 图标类型（"error"/"warning"/"info"）
            instrument_name: 乐器名（用于确定位置分区）
            is_percussion: 是否为打击乐
            frequency: 音符频率（Hz），旋律乐器用于音高映射 Y 坐标
            current_time: 当前播放时间（秒），用于判断是否处于自由随机时段
            next_note_time: V9.3 该乐器下次发声时刻（秒），物理弹跳轨迹规划用
            midi_note: V9.4 变调后的实际音高（MIDI 值），旋律音高动态映射用

        思路：
            1. 检查活跃窗口数是否超过上限
            2. V7.1.2：如果在 70~80 秒自由时段内，所有窗口随机位置
            3. 旋律乐器：音高动态映射（V9.4）或锚点/数学模式（开关切换）
            4. 打击乐：军鼓组走物理弹跳通道；其余走"炫技+掉落"通道
            5. 将请求放入队列，工作线程会取出并创建窗口
        """
        if not self._running:
            return

        # 检查活跃窗口数（_window_data 的长度即为活跃窗口数）
        if len(_window_data) >= MAX_POPUPS:
            return

        # V9.1 功能1：物理弹跳打击乐器走物理通道（军鼓/电子军鼓，一字未改）
        # （每乐器 1 个窗口：复用+预定轨迹；位置由物理引擎管理，不参与避让）
        if is_percussion and instrument_name in PHYSICS_PERCUSSION_INSTRUMENTS:
            self._queue.put(("physics", instrument_name, text, icon_type, next_note_time))
            return

        # V9.5 功能5：其他打击乐器（非军鼓）走"左右撞墙"通道
        # （1 秒滑动窗口统计触发次数 N → 窗口左右摆动 N 次后掉落销毁）
        if is_percussion:
            times = self._perc_trigger_times.setdefault(instrument_name, [])
            cutoff = current_time - DROP_TRIGGER_WINDOW
            while times and times[0] < cutoff:
                times.pop(0)
            times.append(current_time)
            swing_count = len(times)          # 最近 1 秒内触发次数 N
            self._queue.put(("drop", instrument_name, text, icon_type,
                             swing_count, current_time))
            return

        # V7.1.2：自由随机时段（70~80秒），所有窗口不受限制，完全随机位置
        if FREE_RANDOM_START <= current_time <= FREE_RANDOM_END:
            x = random.randint(0, self.screen_w - POPUP_WIDTH)
            y = random.randint(0, self.screen_h - POPUP_HEIGHT - 50)
        else:
            # 旋律乐器：V9.4 音高动态映射（或锚点/数学模式，由开关决定）
            x, y = self._calculate_melodic_position(
                instrument_name, frequency, current_time, midi_note)

        # V9.0：避让所有区域
        x, y = self._avoid_all_zones(x, y)

        self._queue.put(("static", text, title, icon_type, x, y))

    def start(self):
        """启动工作线程"""
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def stop(self):
        """停止工作线程"""
        self._running = False
        self._queue.put(None)  # 发送停止信号唤醒工作线程

    def _worker_loop(self):
        """
        工作线程主循环

        思路：
            1. 初始化：加载图标、创建字体、注册窗口类
            2. 主循环：
               a. 从队列取出待创建的弹窗请求
               b. 用 CreateWindowEx 创建原生窗口
               c. 设置窗口图标和窗口数据
               d. 用 ShowWindow 显示窗口（不抢焦点）
               e. V7.1：用 ctypes.windll.user32.SetTimer 设置 0.5 秒自动关闭
               f. 用 PumpWaitingMessages 处理消息泵
            3. 退出时销毁所有活跃窗口

        关键点：
            - CreateWindowEx 和消息泵必须在同一线程
            - PumpWaitingMessages 是非阻塞的，处理完待处理消息后立即返回
            - WM_TIMER 消息由消息泵分发给 WndProc 处理
        """
        # --- 初始化 ---
        self._load_icons()
        self._create_font()
        self._register_class()
        # V9.1：创建歌词悬浮窗（复用本线程消息泵）
        if LYRICS_ENABLED:
            self.lyrics.create()
            # V10 修复2：把歌词窗口矩形注册为禁区，所有弹窗创建/运动时强制避开
            lyric_zone = self.lyrics.get_zone()
            if lyric_zone:
                self.add_avoid_zone("歌词", lyric_zone)
        self.logger.info("Win32PopupManager 工作线程已启动")

        # --- 主循环 ---
        while self._running:
            # 处理待创建的弹窗请求
            try:
                while True:
                    item = self._queue.get_nowait()
                    if item is None:
                        # 收到停止信号
                        self._running = False
                        break

                    # V9.1：物理弹跳请求（队列格式: ("physics", 乐器, 文字, 图标, 下次发声时间)）
                    if item[0] == "physics":
                        _, instrument, text, icon_type, next_note_time = item
                        # V9.2：异常兜底——任何物理窗口错误都不能杀死工作线程
                        try:
                            self._spawn_physics_window(instrument, text, icon_type,
                                                       next_note_time)
                        except Exception as e:
                            self.logger.error(f"物理窗口创建失败({instrument}): {e}")
                        continue

                    # V9.5：非军鼓打击乐请求（队列格式: ("drop", 乐器, 文字, 图标, 摆动次数N, 触发时间)）
                    if item[0] == "drop":
                        _, instrument, text, icon_type, swing_count, trigger_time = item
                        try:
                            self._spawn_drop_window(instrument, text, icon_type,
                                                    swing_count, trigger_time)
                        except Exception as e:
                            self.logger.error(f"撞墙/掉落窗口处理失败({instrument}): {e}")
                        continue

                    _, text, title, icon_type, x, y = item

                    try:
                        # 创建原生 Windows 窗口
                        # V7.1：窗口标题统一为"人是猫"（与 v6.0 一致）
                        hwnd = win32gui.CreateWindowEx(
                            win32con.WS_EX_TOPMOST | WS_EX_NOACTIVATE,  # 置顶 + 不抢焦点
                            self.WND_CLASS_NAME,                          # 窗口类名
                            "人是猫",                                     # 窗口标题（V7.1：统一标题）
                            win32con.WS_OVERLAPPED | win32con.WS_CAPTION | win32con.WS_SYSMENU,
                            x, y,                                        # 位置
                            POPUP_WIDTH, POPUP_HEIGHT,                    # 大小
                            0, 0,                                        # 无父窗口、无菜单
                            win32api.GetModuleHandle(None),              # 实例句柄
                            None                                         # 无创建参数
                        )

                        # 设置窗口图标（标题栏小图标 + Alt+Tab 大图标）
                        icon = _system_icons.get(icon_type,
                                _system_icons.get("info", 0))
                        if icon:
                            win32gui.SendMessage(hwnd, win32con.WM_SETICON, 0, icon)
                            win32gui.SendMessage(hwnd, win32con.WM_SETICON, 1, icon)

                        # 存储窗口数据（供 WM_PAINT 绘制时使用）
                        _window_data[hwnd] = {"text": text, "icon": icon}

                        # 显示窗口（不抢焦点）
                        win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)

                        # 设置 0.5 秒自动关闭定时器
                        # V7.1：SetTimer → ctypes（pywin32 中 SetTimer 不存在）
                        ctypes.windll.user32.SetTimer(hwnd, 1, POPUP_TIMEOUT_MS, None)

                    except Exception as e:
                        self.logger.error(f"创建窗口失败: {e}")

            except _queue.Empty:
                pass

            # V9.1：物理弹跳更新（每帧：重力 + 反弹 + 出屏销毁）
            # V9.2：整体兜底——此段任何异常只记日志，绝不终止工作线程
            try:
                self._update_physics()
            except Exception as e:
                self.logger.error(f"物理更新异常: {e}")

            # V9.4：非军鼓打击乐"炫技+掉落"更新（每帧：摆动/停留/重力下落）
            try:
                self._update_drop_windows()
            except Exception as e:
                self.logger.error(f"炫技/掉落更新异常: {e}")

            # V9.1：歌词悬浮窗刷新（仅行变化时重绘）
            # 歌词时间 = 音乐时间 - 人声起点 + 手动偏移（LRC 时间戳基于人声起点）
            try:
                self.lyrics.set_current_time(
                    self._current_time - self._lyrics_sync_offset + LYRICS_OFFSET)
                self.lyrics.tick()
            except Exception as e:
                self.logger.error(f"歌词刷新异常: {e}")

            # 处理消息泵（非阻塞）
            try:
                win32gui.PumpWaitingMessages()
            except Exception:
                pass

            # 短暂休眠避免 CPU 空转
            time.sleep(0.01)

        # --- 清理：销毁所有活跃窗口 ---
        for instrument in list(self._physics_windows.keys()):
            self._destroy_physics_window(instrument)
        for instrument in list(self._drop_windows.keys()):
            self._destroy_drop_window(instrument)
        if LYRICS_ENABLED:
            self.lyrics.destroy()
        for hwnd in list(_window_data.keys()):
            try:
                win32gui.DestroyWindow(hwnd)
            except Exception:
                pass
        _window_data.clear()
        self.logger.info("Win32PopupManager 工作线程已停止")


# ============================================================
# 第八部分：获取可用的 Windows WAV 文件列表
# ============================================================

def get_available_wav_files():
    """
    扫描 C:\\Windows\\Media 目录，返回所有 WAV 文件列表

    思路：
        1. 用 glob 扫描 *.wav
        2. 过滤掉重复的闹钟和铃声（只保留第一个）
        3. 返回文件名列表和文件名→路径的字典
    """
    wav_files = glob.glob(os.path.join(MEDIA_DIR, "*.wav"))

    all_wavs = []
    for path in sorted(wav_files):
        filename = os.path.basename(path)
        if filename.startswith("Alarm") and filename != "Alarm01.wav":
            continue
        if filename.startswith("Ring") and filename != "Ring01.wav":
            continue
        all_wavs.append(filename)

    path_map = {name: os.path.join(MEDIA_DIR, name) for name in all_wavs}
    return all_wavs, path_map


# ============================================================
# 第九部分：日志系统
# ============================================================

def setup_logger():
    """设置日志系统，同时输出到文件和控制台"""
    logger = logging.getLogger("player_v10_0")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    file_handler = logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    )
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    )
    logger.addHandler(console_handler)
    return logger


# ============================================================
# 第十部分：WAV 频率分析
# ============================================================

_wav_freq_cache = {}

def analyze_wav_frequency(wav_path, logger):
    """分析 WAV 文件的基频，返回频率（Hz）"""
    if wav_path in _wav_freq_cache:
        return _wav_freq_cache[wav_path]

    try:
        y, sr = librosa.load(wav_path, sr=44100, mono=True)
        N = len(y)
        if N == 0:
            return 440.0

        fft_result = np.fft.rfft(y)
        freqs = np.fft.rfftfreq(N, d=1.0 / sr)
        magnitude = np.abs(fft_result)

        min_freq_idx = np.searchsorted(freqs, 50)
        if min_freq_idx >= len(magnitude):
            return 440.0

        peak_idx = np.argmax(magnitude[min_freq_idx:]) + min_freq_idx
        dominant_freq = freqs[peak_idx]
        if dominant_freq <= 0:
            dominant_freq = 440.0

        _wav_freq_cache[wav_path] = dominant_freq
        return dominant_freq
    except Exception as e:
        logger.error(f"频率分析失败 {wav_path}: {e}")
        return 440.0

def freq_to_midi(freq):
    """频率转 MIDI 编号"""
    if freq <= 0:
        return 69.0
    return 69.0 + 12.0 * math.log2(freq / 440.0)


# ============================================================
# 第十一部分：构建事件列表
# ============================================================

def build_events(midi_json_path, logger):
    """读取 MIDI JSON，构建事件列表"""
    with open(midi_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    events = []
    logger.info("开始分析 WAV 文件基频...")

    for track in data.get("tracks", []):
        if track["is_percussion"]:
            for note in track["notes"]:
                midi_note = note["midi_note"]
                if midi_note in PERCUSSION_MAP:
                    sound_file, display_name = PERCUSSION_MAP[midi_note]
                    events.append({
                        "start_time": note["start_time_sec"],
                        "duration": max(note["duration_sec"], 0.1),
                        "sound_file": os.path.join(MEDIA_DIR, sound_file),
                        "pitch_shift": 0,
                        "instrument": display_name,
                        "note_name": note.get("percussion_name", ""),
                        "frequency": note["frequency_hz"],
                        "volume": min(note["velocity"] / 127.0, 1.0),
                        "is_percussion": True,
                    })
        else:
            inst_name = track["instrument_name"]
            matched_key = None
            for key in MELODIC_MAP:
                if key.lower() in inst_name.lower():
                    matched_key = key
                    break
            if matched_key is None:
                logger.warning(f"未匹配的乐器: {inst_name}")
                continue

            sound_file, display_name = MELODIC_MAP[matched_key]
            wav_path = os.path.join(MEDIA_DIR, sound_file)

            wav_base_freq = analyze_wav_frequency(wav_path, logger)
            wav_base_midi = freq_to_midi(wav_base_freq)
            logger.info(f"{display_name} ({sound_file}): 基频={wav_base_freq:.1f}Hz, MIDI={wav_base_midi:.1f}")

            for note in track["notes"]:
                note_midi = note["midi_note"]
                pitch_shift = note_midi - wav_base_midi

                if abs(pitch_shift) > 24:
                    logger.debug(f"极端变调: {display_name} {note.get('note_name', '?')} shift={pitch_shift:.1f}")

                events.append({
                    "start_time": note["start_time_sec"],
                    "duration": max(note["duration_sec"], 0.1),
                    "sound_file": wav_path,
                    "pitch_shift": pitch_shift,
                    "instrument": display_name,
                    "note_name": note["note_name"],
                    "frequency": note["frequency_hz"],
                    "volume": min(note["velocity"] / 127.0, 1.0),
                    "is_percussion": False,
                })

    events.sort(key=lambda e: e["start_time"])
    logger.info(f"事件总数: {len(events)}")
    if events:
        logger.info(f"总时长: {events[-1]['start_time']:.1f} 秒")
    return events


# ============================================================
# 第十二部分：声音引擎（升降调 + 预加载 + 主音量控制）
# ============================================================

class SoundEngine:
    """
    声音引擎类（v4 增强）

    功能：
        1. 加载 WAV 文件并应用升降调
        2. 缓存已处理的 Sound 对象
        3. master_volume 主音量倍率
        4. 声音更换时清除旧缓存并重新预加载
    """

    def __init__(self, logger):
        """初始化声音引擎"""
        self.logger = logger
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(64)
        # 修复：部分声卡/耳机（尤其蓝牙单声道模式、虚拟声卡）会忽略 channels=2
        # 请求而实际打开单声道 mixer。以 get_init() 的"实际声道数"为准，
        # 后续 _get_sound 按此生成 1D/2D 数组，两种设备都能跑。
        init_info = pygame.mixer.get_init()
        self._mixer_channels = init_info[2] if init_info else 2
        self._sound_cache = {}
        self._audio_cache = {}
        self.master_volume = MASTER_VOLUME
        self.logger.info(
            f"声音引擎初始化完成 (64 声道, 实际mixer声道={self._mixer_channels}, "
            f"主音量={self.master_volume})")

    def _load_audio(self, wav_path):
        """加载 WAV 原始音频数据（带缓存）"""
        if wav_path in self._audio_cache:
            return self._audio_cache[wav_path]
        y, sr = librosa.load(wav_path, sr=44100, mono=True)
        self._audio_cache[wav_path] = (y, sr)
        return y, sr

    def _get_sound(self, wav_path, pitch_shift):
        """获取指定 WAV + 升降调的 Sound 对象（带缓存）"""
        pitch_key = round(pitch_shift, 1)
        cache_key = (wav_path, pitch_key)
        if cache_key in self._sound_cache:
            return self._sound_cache[cache_key]

        y, sr = self._load_audio(wav_path)
        if abs(pitch_shift) < 0.05:
            y_shifted = y
        else:
            y_shifted = librosa.effects.pitch_shift(y, sr=sr, n_steps=pitch_shift)

        y_stereo = np.column_stack((y_shifted, y_shifted))
        y_int16 = (y_stereo * 32767).astype(np.int16)
        # 修复：mixer 实际为单声道时，必须喂 1 维数组（否则
        # ValueError: Array must be 1-dimensional for mono mixer）
        if self._mixer_channels == 1:
            y_int16 = np.ascontiguousarray(y_int16[:, 0])
        else:
            y_int16 = np.ascontiguousarray(y_int16)
        sound = pygame.sndarray.make_sound(y_int16)
        self._sound_cache[cache_key] = sound
        return sound

    def preload(self, events):
        """预加载所有事件需要的 Sound 对象"""
        unique_combos = set()
        for e in events:
            pitch_key = round(e["pitch_shift"], 1)
            unique_combos.add((e["sound_file"], pitch_key))

        total = len(unique_combos)
        self.logger.info(f"开始预加载 {total} 个声音组合...")
        for i, (wav_path, pitch_shift) in enumerate(unique_combos):
            self._get_sound(wav_path, pitch_shift)
            if (i + 1) % 20 == 0 or i + 1 == total:
                self.logger.info(f"预加载进度: {i + 1}/{total} ({(i + 1) * 100 // total}%)")
        self.logger.info("预加载完成")

    def play(self, event):
        """播放一个事件的声音（应用主音量倍率）"""
        sound = self._get_sound(event["sound_file"], event["pitch_shift"])
        volume = max(0.0, min(event["volume"] * self.master_volume, 1.0))
        sound.set_volume(volume)
        sound.play()

    def stop_all(self):
        """停止所有声音"""
        pygame.mixer.stop()

    def clear_cache_for_wav(self, old_wav_path):
        """清除指定 WAV 文件的所有缓存条目"""
        keys_to_remove = [k for k in self._sound_cache if k[0] == old_wav_path]
        for k in keys_to_remove:
            del self._sound_cache[k]
        if old_wav_path in self._audio_cache:
            del self._audio_cache[old_wav_path]
        self.logger.info(f"已清除 {len(keys_to_remove)} 个缓存条目: {os.path.basename(old_wav_path)}")

    def preload_for_wav(self, events, wav_path, logger):
        """为指定 WAV 文件重新预加载所有变调组合"""
        unique_combos = set()
        for e in events:
            if e["sound_file"] == wav_path:
                pitch_key = round(e["pitch_shift"], 1)
                unique_combos.add((wav_path, pitch_key))

        total = len(unique_combos)
        logger.info(f"重新预加载 {os.path.basename(wav_path)}: {total} 个组合...")
        for i, (wp, ps) in enumerate(unique_combos):
            self._get_sound(wp, ps)
            if (i + 1) % 10 == 0 or i + 1 == total:
                logger.info(f"  进度: {i + 1}/{total}")
        logger.info(f"重新预加载完成 ({total} 个组合)")

    def set_master_volume(self, volume):
        """设置主音量倍率 (0.0 ~ 1.0)"""
        self.master_volume = max(0.0, min(volume, 1.0))
        self.logger.info(f"主音量已设置为: {self.master_volume:.0%}")


# ============================================================
# 第十三部分：人声播放器
# ============================================================

class VocalsPlayer:
    """人声播放器类（用 pydub 裁剪静音）"""

    def __init__(self, logger):
        self.logger = logger
        self.sound = None
        self.is_loaded = False
        self.is_playing = False
        self.trimmed_duration = 0.0
        self.leading_silence_ms = 0
        self.trailing_silence_ms = 0

    def load(self, wav_path):
        """加载 WAV 并自动裁剪静音"""
        if not os.path.exists(wav_path):
            self.logger.error(f"人声文件不存在: {wav_path}")
            return False

        try:
            self.logger.info(f"正在加载人声文件: {wav_path}")
            file_size_mb = os.path.getsize(wav_path) / (1024 * 1024)
            self.logger.info(f"文件大小: {file_size_mb:.1f} MB")

            audio = AudioSegment.from_wav(wav_path)
            original_duration_ms = len(audio)
            self.logger.info(f"原始时长: {original_duration_ms} ms ({original_duration_ms/1000:.2f} 秒)")

            self.leading_silence_ms = detect_leading_silence(
                audio, silence_threshold=SILENCE_THRESHOLD_DB, chunk_size=SILENCE_CHUNK_MS)
            self.logger.info(f"前导静音: {self.leading_silence_ms} ms ({self.leading_silence_ms/1000:.3f} 秒)")

            reversed_audio = audio.reverse()
            self.trailing_silence_ms = detect_leading_silence(
                reversed_audio, silence_threshold=SILENCE_THRESHOLD_DB, chunk_size=SILENCE_CHUNK_MS)
            self.logger.info(f"尾部静音: {self.trailing_silence_ms} ms ({self.trailing_silence_ms/1000:.3f} 秒)")

            trimmed = audio[self.leading_silence_ms : original_duration_ms - self.trailing_silence_ms]
            self.trimmed_duration = len(trimmed) / 1000.0
            self.logger.info(f"裁剪后时长: {len(trimmed)} ms ({self.trimmed_duration:.2f} 秒)")

            trimmed.export(VOCALS_TRIMMED_PATH, format="wav")
            self.logger.info(f"裁剪后文件已保存: {VOCALS_TRIMMED_PATH}")

            if trimmed.sample_width == 2:
                dtype = np.int16
            elif trimmed.sample_width == 1:
                dtype = np.uint8
            elif trimmed.sample_width == 4:
                dtype = np.int32
            else:
                self.logger.error(f"不支持的采样宽度: {trimmed.sample_width}")
                return False

            samples = np.frombuffer(trimmed.raw_data, dtype=dtype)
            if trimmed.channels == 2:
                samples = samples.reshape(-1, 2)
            elif trimmed.channels == 1:
                samples = np.column_stack((samples, samples))

            # 修复：mixer 实际为单声道时取一列，避免
            # ValueError: Array must be 1-dimensional for mono mixer
            mixer_info = pygame.mixer.get_init()
            if mixer_info and mixer_info[2] == 1 and samples.ndim == 2:
                samples = np.ascontiguousarray(samples[:, 0])
            else:
                samples = np.ascontiguousarray(samples)
            self.sound = pygame.sndarray.make_sound(samples)
            self.sound.set_volume(VOCALS_VOLUME)

            self.is_loaded = True
            self.logger.info("人声文件加载完成（已裁剪静音）")
            return True

        except Exception as e:
            self.logger.error(f"人声文件加载失败: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def play(self):
        if not self.is_loaded or self.sound is None:
            return
        self.sound.play()
        self.is_playing = True
        self.logger.info("人声开始播放")

    def stop(self):
        if self.sound is not None:
            self.sound.stop()
        self.is_playing = False

    def set_volume(self, volume):
        if self.sound is not None:
            self.sound.set_volume(max(0.0, min(volume, 1.0)))


# ============================================================
# 第十四部分：声音更换对话框（v4.1 修复版）
# ============================================================

class SoundReplaceDialog:
    """
    声音更换对话框（v4.1 修复版）

    修复：
        用 Listbox + 滚动条替代 Combobox（内嵌控件，不弹出独立窗口）

    功能：
        1. 列出所有乐器组（4 旋律 + 打击乐组）
        2. 每个乐器旁有 Listbox 列表框，持久显示所有可选 WAV 文件
        3. 点击列表项即可选择新的声音文件
        4. 点击「应用」后清除旧缓存 → 重新分析 → 重新预加载
    """

    def __init__(self, parent, events, sound_engine, logger, wav_files, wav_path_map):
        self.parent = parent
        self.events = events
        self.sound_engine = sound_engine
        self.logger = logger
        self.wav_files = wav_files
        self.wav_path_map = wav_path_map

        self.current_wav = {}
        for e in events:
            inst = e["instrument"]
            if inst not in self.current_wav:
                self.current_wav[inst] = os.path.basename(e["sound_file"])

        self.dialog = tk.Toplevel(parent)
        self.dialog.title("更换乐器声音")
        self.dialog.geometry("750x750+300+50")
        self.dialog.attributes("-topmost", True)

        self.listboxes = {}
        self.selection_labels = {}

        self._create_ui()

    def _create_ui(self):
        """创建对话框界面"""
        tk.Label(self.dialog, text="更换乐器声音", font=("Microsoft YaHei", 13, "bold")).pack(pady=10)
        tk.Label(self.dialog, text="点击列表中的文件名选择新的声音（蓝色高亮 = 已选中）",
                 font=("Microsoft YaHei", 9), fg="gray").pack(pady=2)

        canvas_frame = tk.Frame(self.dialog)
        canvas_frame.pack(fill="both", expand=True, padx=10, pady=5)

        canvas = tk.Canvas(canvas_frame, highlightthickness=0)
        scrollbar = tk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas)

        scrollable_frame.bind("<Configure>",
                              lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        instruments = sorted(self.current_wav.keys())
        for inst in instruments:
            inst_frame = tk.LabelFrame(scrollable_frame, text=inst,
                                       font=("Microsoft YaHei", 10, "bold"),
                                       padx=5, pady=5)
            inst_frame.pack(fill="x", padx=5, pady=6)

            current = self.current_wav[inst]
            sel_label = tk.Label(inst_frame, text=f"当前选择: {current}",
                                 font=("Consolas", 9), fg="blue", anchor="w")
            sel_label.pack(fill="x", pady=2)
            self.selection_labels[inst] = sel_label

            list_frame = tk.Frame(inst_frame)
            list_frame.pack(fill="x")

            listbox = tk.Listbox(
                list_frame,
                height=4,
                font=("Consolas", 8),
                selectmode="single",
                activestyle="dotbox",
                exportselection=False,
            )

            list_scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=listbox.yview)
            listbox.configure(yscrollcommand=list_scrollbar.set)

            listbox.pack(side="left", fill="both", expand=True)
            list_scrollbar.pack(side="right", fill="y")

            for wav_name in self.wav_files:
                listbox.insert("end", wav_name)

            if current in self.wav_files:
                idx = self.wav_files.index(current)
                listbox.selection_set(idx)
                listbox.see(idx)

            listbox.bind("<<ListboxSelect>>",
                         lambda e, inst=inst, lb=listbox: self._on_select(inst, lb))

            self.listboxes[inst] = listbox

        btn_frame = tk.Frame(self.dialog)
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="应用更换", command=self._apply,
                  font=("Microsoft YaHei", 10), bg="#c8e6c9", width=12).pack(side="left", padx=5)
        tk.Button(btn_frame, text="关闭", command=self.dialog.destroy,
                  font=("Microsoft YaHei", 10), width=10).pack(side="left", padx=5)

    def _on_select(self, inst, listbox):
        selection = listbox.curselection()
        if selection:
            wav_name = listbox.get(selection[0])
            self.selection_labels[inst].config(text=f"当前选择: {wav_name}")

    def _apply(self):
        """应用声音更换"""
        self.logger.info("=== 开始更换乐器声音 ===")

        for inst, listbox in self.listboxes.items():
            selection = listbox.curselection()
            if not selection:
                continue

            new_wav_name = listbox.get(selection[0])
            old_wav_name = self.current_wav[inst]

            if new_wav_name == old_wav_name:
                continue

            old_wav_path = os.path.join(MEDIA_DIR, old_wav_name)
            new_wav_path = os.path.join(MEDIA_DIR, new_wav_name)

            self.logger.info(f"更换 {inst}: {old_wav_name} → {new_wav_name}")

            self.sound_engine.clear_cache_for_wav(old_wav_path)

            is_melodic = any(
                e["instrument"] == inst and not e["is_percussion"]
                for e in self.events
            )

            if is_melodic:
                new_base_freq = analyze_wav_frequency(new_wav_path, self.logger)
                new_base_midi = freq_to_midi(new_base_freq)
                self.logger.info(f"  新基频: {new_base_freq:.1f} Hz, MIDI={new_base_midi:.1f}")

                for e in self.events:
                    if e["instrument"] == inst:
                        e["sound_file"] = new_wav_path
                        note_midi = freq_to_midi(e["frequency"])
                        e["pitch_shift"] = note_midi - new_base_midi
            else:
                for e in self.events:
                    if e["instrument"] == inst:
                        e["sound_file"] = new_wav_path

            self.sound_engine.preload_for_wav(self.events, new_wav_path, self.logger)
            self.current_wav[inst] = new_wav_name

        self.logger.info("=== 声音更换完成 ===")
        self.dialog.destroy()


# ============================================================
# 第十五部分：音量调节面板
# ============================================================

class VolumeControlDialog:
    """
    音量调节面板

    功能：
        1. 两个滑块：乐器总音量 + 人声音量
        2. 实时调节，不中断播放
    """

    def __init__(self, parent, sound_engine, vocals_player, logger):
        self.parent = parent
        self.sound_engine = sound_engine
        self.vocals_player = vocals_player
        self.logger = logger

        self.dialog = tk.Toplevel(parent)
        self.dialog.title("音量调节")
        self.dialog.geometry("350x200+600+200")
        self.dialog.attributes("-topmost", True)

        self._create_ui()

    def _create_ui(self):
        tk.Label(self.dialog, text="音量调节", font=("Microsoft YaHei", 13, "bold")).pack(pady=10)

        inst_frame = tk.Frame(self.dialog)
        inst_frame.pack(fill="x", padx=20, pady=5)
        tk.Label(inst_frame, text="乐器总音量", font=("Microsoft YaHei", 10)).pack(anchor="w")

        self.inst_value_label = tk.Label(inst_frame, text=f"{int(self.sound_engine.master_volume * 100)}%",
                                         font=("Microsoft YaHei", 9), fg="gray")
        self.inst_value_label.pack(anchor="e")

        self.inst_scale = ttk.Scale(inst_frame, from_=0, to=100,
                                    value=int(self.sound_engine.master_volume * 100),
                                    command=self._on_inst_change, length=300)
        self.inst_scale.pack(fill="x", pady=2)

        voc_frame = tk.Frame(self.dialog)
        voc_frame.pack(fill="x", padx=20, pady=5)
        tk.Label(voc_frame, text="人声音量", font=("Microsoft YaHei", 10)).pack(anchor="w")

        current_voc_vol = VOCALS_VOLUME
        if self.vocals_player is not None and self.vocals_player.sound is not None:
            current_voc_vol = self.vocals_player.sound.get_volume()

        self.voc_value_label = tk.Label(voc_frame, text=f"{int(current_voc_vol * 100)}%",
                                         font=("Microsoft YaHei", 9), fg="gray")
        self.voc_value_label.pack(anchor="e")

        self.voc_scale = ttk.Scale(voc_frame, from_=0, to=100,
                                   value=int(current_voc_vol * 100),
                                   command=self._on_voc_change, length=300)
        self.voc_scale.pack(fill="x", pady=2)

        tk.Button(self.dialog, text="关闭", command=self.dialog.destroy,
                  font=("Microsoft YaHei", 10), width=10).pack(pady=10)

    def _on_inst_change(self, value):
        vol = float(value) / 100.0
        self.sound_engine.set_master_volume(vol)
        self.inst_value_label.config(text=f"{int(vol * 100)}%")

    def _on_voc_change(self, value):
        vol = float(value) / 100.0
        if self.vocals_player is not None:
            self.vocals_player.set_volume(vol)
        self.voc_value_label.config(text=f"{int(vol * 100)}%")


# ============================================================
# 第十六部分：播放器（V7.0：使用 Win32PopupManager）
# ============================================================

class Player:
    """
    播放器类（V7.0）

    V7.0 改动：
        1. 用 Win32PopupManager 替代 PopupManager
        2. 所有事件（旋律 + 打击乐）都创建原生 Windows 弹窗
        3. 弹窗标题和图标根据声音文件自动匹配
        4. 旋律乐器使用集块定位系统
        5. 打击乐在屏幕底部随机出现
    """

    def __init__(self, events, logger, vocals_player=None):
        """初始化播放器"""
        self.events = events
        self.event_index = 0
        self.start_time = 0.0
        self.logger = logger
        self.vocals_player = vocals_player

        if events:
            self.total_time = events[-1]["start_time"] + 2.0
        else:
            self.total_time = 0.0

        self.recent_events = []

        # 创建声音引擎
        self.sound_engine = SoundEngine(logger)

        # 获取可用 WAV 文件列表
        self.wav_files, self.wav_path_map = get_available_wav_files()
        logger.info(f"可用 WAV 文件: {len(self.wav_files)} 个")

        # V7.0：创建原生弹窗管理器（替代 tkinter PopupManager）
        self.popup_manager = Win32PopupManager(logger)

        # 创建主窗口（tkinter 控制面板）
        self.root = tk.Tk()
        self.root.title("人是猫 - 弹窗音乐演奏器 v10.0 正式版 @一只小劉同学")
        # V9.0：GUI 全屏化
        self.root.state("zoomed")
        # V9.5 修复：点 X 关闭 GUI 时走完整停止流程
        # （此前未绑定 WM_DELETE_WINDOW，直接关窗会残留 mpv 进程与弹窗工作线程）
        self.root.protocol("WM_DELETE_WINDOW", self._stop)

        # V9.0：控制面板放在底部（Frame 固定在窗口底部）
        # 上方留出大片空白区域（弹窗活动区），视频在右上角
        spacer = tk.Frame(self.root, bg="#2b2b2b")
        spacer.pack(fill="both", expand=True)

        # 底部控制面板
        panel = tk.Frame(self.root, bg="#1e1e1e")
        panel.pack(side="bottom", fill="x")

        # 标题行
        tk.Label(panel, text="弹窗音乐演奏器 v10.0 正式版 @一只小劉同学",
                font=("Microsoft YaHei", 17, "bold"), bg="#1e1e1e", fg="#ffffff").pack(pady=(8, 2))

        # 人声状态行
        self.vocals_label = tk.Label(panel, text="人声: 待加载",
                                     font=("Microsoft YaHei", 12), fg="gray", bg="#1e1e1e")
        self.vocals_label.pack(pady=2)

        # 状态显示区（左半） + 控制按钮区（右半）
        content_frame = tk.Frame(panel, bg="#1e1e1e")
        content_frame.pack(fill="x", padx=20, pady=5)

        # 左侧：状态文本
        status_frame = tk.Frame(content_frame, bg="#1e1e1e")
        status_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        tk.Label(status_frame, text="当前正在演奏的乐器（最近 1.5 秒）",
                font=("Microsoft YaHei", 13, "bold"), fg="#ffffff", bg="#1e1e1e").pack(anchor="w")

        text_frame = tk.Frame(status_frame, bg="#1e1e1e")
        text_frame.pack(fill="both", expand=True)
        self.status_text = tk.Text(text_frame, height=5, width=70,
                                   font=("Consolas", 12), bg="#0d0d0d", fg="#d4d4d4",
                                   insertontime=0, wrap="word")
        status_scrollbar = tk.Scrollbar(text_frame, command=self.status_text.yview)
        self.status_text.configure(yscrollcommand=status_scrollbar.set)
        self.status_text.pack(side="left", fill="both", expand=True)
        status_scrollbar.pack(side="right", fill="y")
        self.status_text.configure(state="disabled")

        # 右侧：按钮 + 倍速
        control_frame = tk.Frame(content_frame, bg="#1e1e1e")
        control_frame.pack(side="right", fill="y", padx=(10, 0))

        btn_frame = tk.Frame(control_frame, bg="#1e1e1e")
        btn_frame.pack(pady=5)
        tk.Button(btn_frame, text="停止", command=self._stop,
                  font=("Microsoft YaHei", 13), bg="#ffcccc", width=10).pack(side="left", padx=5)
        tk.Button(btn_frame, text="更换声音", command=self._open_sound_replace,
                  font=("Microsoft YaHei", 13), bg="#c8e6c9", width=12).pack(side="left", padx=5)
        tk.Button(btn_frame, text="音量调节", command=self._open_volume_control,
                  font=("Microsoft YaHei", 13), bg="#bbdefb", width=12).pack(side="left", padx=5)

        # 倍速输入
        speed_frame = tk.Frame(control_frame, bg="#1e1e1e")
        speed_frame.pack(pady=5)
        tk.Label(speed_frame, text="视频倍速:",
                 font=("Microsoft YaHei", 13), fg="#ffffff", bg="#1e1e1e").pack(side="left", padx=(0, 5))
        self.speed_var = tk.StringVar(value=f"{MV_VIDEO_SPEED:.5f}")
        speed_entry = tk.Entry(speed_frame, textvariable=self.speed_var,
                               font=("Consolas", 14), width=12, justify="center")
        speed_entry.pack(side="left", padx=5)
        tk.Label(speed_frame, text="（视频慢→调大，快→调小）",
                 font=("Microsoft YaHei", 11), fg="gray", bg="#1e1e1e").pack(side="left", padx=(5, 0))

        # 进度条
        self.progress_outer = tk.Frame(panel, bg="#e0e0e0", height=18)
        self.progress_outer.pack(fill="x", padx=30, pady=2)
        self.progress_bar = tk.Frame(self.progress_outer, bg="#4B3FE3", width=0, height=18)
        self.progress_bar.pack(side="left", fill="y")

        self.time_label = tk.Label(panel, text="0.0 / 0.0 秒",
                                   font=("Microsoft YaHei", 12), fg="gray", bg="#1e1e1e")
        self.time_label.pack(pady=2)

        self.is_playing = False
        self.vocals_started = False
        self.mv_player = None  # V7.1.4：MV 视频播放器
        self._panel_widget = panel  # V9.0：保存控制面板引用（用于计算避让区域）
        self._tick_counter = 0      # V9.5：GUI 更新节流计数器（每10帧刷一次进度条）

    def run(self):
        """启动播放器"""
        # V7.0：启动原生弹窗管理器工作线程
        self.popup_manager.start()

        # V7.1.3：设置所有乐器名列表（用于随机装饰窗口）
        all_insts = set()
        for e in self.events:
            all_insts.add(e["instrument"])
        self.popup_manager.set_all_instruments(all_insts)
        self.logger.info(f"已设置 {len(all_insts)} 种乐器名用于随机装饰窗口")

        # V9.1：歌词同步基准 = 第一个 MIDI 事件时间（人声开始时刻），自动换算无需手调
        if self.events:
            self.popup_manager.set_lyrics_sync_offset(self.events[0]["start_time"])

        # V9.3：预计算每个乐器的音符时间表（物理弹跳"预定轨迹"规划用）
        self._instrument_times = {}
        for e in self.events:
            self._instrument_times.setdefault(e["instrument"], []).append(e["start_time"])
        for inst, times in self._instrument_times.items():
            self._instrument_times[inst] = sorted(times)

        # V7.1.8：读取 GUI 倍速输入框的值
        try:
            speed_val = float(self.speed_var.get())
        except ValueError:
            speed_val = MV_VIDEO_SPEED
            self.speed_var.set(f"{MV_VIDEO_SPEED:.5f}")
        self.logger.info(f"视频倍速设置: {speed_val:.5f}")

        # V7.1.4：创建 MV 视频播放器（V9.0：25%缩放，右上角）
        # V7.1.8：传入倍速参数
        self.mv_player = MVVideoPlayer(
            self.root, MV_VIDEO_PATH,
            self.popup_manager.screen_w, self.popup_manager.screen_h,
            self.logger, speed=speed_val)

        # V9.0：设置避让区域
        # 1. 视频避让区域
        zone = self.mv_player.get_zone()
        if zone:
            self.popup_manager.add_avoid_zone("视频", zone)

        # 2. GUI 控制面板避让区域（屏幕底部 GUI_PANEL_HEIGHT 像素）
        self.root.update()
        panel_y = self._panel_widget.winfo_rooty()
        panel_h = self._panel_widget.winfo_height()
        if panel_h > 0:
            gui_zone = (0, panel_y, self.popup_manager.screen_w, panel_h + 10)
            self.popup_manager.add_avoid_zone("GUI面板", gui_zone)

        self._set_status("正在预加载声音，请稍候...")
        self.root.update()
        self.sound_engine.preload(self.events)

        if self.vocals_player is not None:
            self.vocals_label.config(text="人声: 正在加载并裁剪静音...")
            self.root.update()
            success = self.vocals_player.load(VOCALS_PATH)
            if success:
                self.vocals_label.config(text="人声: 已就绪（已裁剪静音）", fg="green")
            else:
                self.vocals_label.config(text="人声: 加载失败", fg="red")
        else:
            self.vocals_label.config(text="人声: 未启用", fg="gray")

        self._set_status("准备播放...")
        self.root.update()

        # V9.5 修复：播放时钟改用单调高精度时钟（time.time() 受系统时间同步跳变影响）
        self.start_time = time.perf_counter()
        self.event_index = 0
        self.is_playing = True
        self.vocals_started = False
        self.logger.info("========== 播放开始 ==========")

        self.root.after(10, self._tick)
        self.root.after(STATUS_REFRESH_MS, self._update_status_display)
        self.root.mainloop()

    def _open_sound_replace(self):
        """打开声音更换对话框"""
        self.logger.info("打开声音更换对话框")
        SoundReplaceDialog(self.root, self.events, self.sound_engine, self.logger,
                           self.wav_files, self.wav_path_map)

    def _open_volume_control(self):
        """打开音量调节面板"""
        self.logger.info("打开音量调节面板")
        VolumeControlDialog(self.root, self.sound_engine, self.vocals_player, self.logger)

    def _tick(self):
        """定时检查并触发到期的事件"""
        if not self.is_playing:
            return

        current_time = time.perf_counter() - self.start_time

        while (self.event_index < len(self.events) and
               self.events[self.event_index]["start_time"] <= current_time):
            event = self.events[self.event_index]

            # 播放声音
            self.sound_engine.play(event)

            # 记录最近事件
            self.recent_events.append({
                "time": current_time,
                "instrument": event["instrument"],
                "note": event["note_name"],
                "freq": event["frequency"],
                "shift": event["pitch_shift"],
            })

            # 第一个事件触发时开始播放人声和视频
            if not self.vocals_started:
                if self.vocals_player is not None and self.vocals_player.is_loaded:
                    self.vocals_player.play()
                # V7.1.7：视频与音乐同步启动（mpv 外部进程）
                if self.mv_player is not None:
                    self.mv_player.start_playback()
                self.vocals_started = True
                self.logger.info(f"第一个事件触发，人声+视频已开始播放 (t={current_time:.2f}s)")

            if self.event_index < 5 or self.event_index % 100 == 0:
                self.logger.debug(f"事件 #{self.event_index}: {event['instrument']} | "
                                   f"{event['note_name']} | {event['frequency']:.1f}Hz | "
                                   f"shift={event['pitch_shift']:+.1f} | t={current_time:.2f}s")

            # V7.0：所有事件都创建原生 Windows 弹窗
            # 根据声音文件名获取对应的窗口类型（图标 + 标题）
            sound_file_name = os.path.basename(event["sound_file"])
            icon_type, window_title = SOUND_WINDOW_MAP.get(
                sound_file_name, ("info", "消息"))

            popup_text = (f"乐器：{event['instrument']}\n"
                          f"音符：{event['note_name']}\n"
                          f"频率：{event['frequency']:.1f} Hz\n"
                          f"变调：{event['pitch_shift']:+.1f} 半音")

            # V9.3：物理打击乐器 → 用二分查找算出"下次发声时刻"（预定轨迹规划）
            next_note_time = None
            if (event["is_percussion"] and
                    event["instrument"] in PHYSICS_PERCUSSION_INSTRUMENTS):
                times = self._instrument_times[event["instrument"]]
                pos = bisect.bisect_right(times, event["start_time"] + 0.001)
                if pos < len(times):
                    next_note_time = times[pos]

            self.popup_manager.create_popup(
                text=popup_text,
                title=window_title,
                icon_type=icon_type,
                instrument_name=event["instrument"],
                is_percussion=event["is_percussion"],
                frequency=event["frequency"],  # V7.1.1：传入频率用于音高映射
                current_time=current_time,     # V7.1.2：传入当前时间用于自由随机判断
                next_note_time=next_note_time, # V9.3：下次发声时刻（物理弹跳轨迹规划）
                midi_note=freq_to_midi(event["frequency"]),  # V9.4：变调后实际音高
            )

            self.event_index += 1

        # V9.5 修复：进度条按面板实际宽度填充 + 每 100ms 节流刷新
        # （原来硬编码 500px 且每 10ms 刷一次，是"进度条卡顿/走不动"的两个原因）
        self._tick_counter += 1
        if self._tick_counter % 10 == 0:
            if self.total_time > 0:
                progress = min(current_time / self.total_time, 1.0)
                self.progress_bar.config(width=int(progress * self._progress_width()))
            self.time_label.config(text=f"{current_time:.1f} / {self.total_time:.1f} 秒")

        # V7.1.3：检查区域交换事件
        self.popup_manager.check_layout_swap(current_time)

        # V7.1.3：随机生成装饰窗口
        self.popup_manager.maybe_create_random_window(current_time)

        # V9.1：更新当前时间（歌词同步）
        self.popup_manager.set_current_time(current_time)

        # V9.1：扫描未来 1 秒内即将发声的乐器（物理弹跳窗口据此决定继续弹跳或坠落销毁）
        soon_set = set()
        i = self.event_index
        while i < len(self.events) and self.events[i]["start_time"] <= current_time + WILL_PLAY_SOON_LOOKAHEAD:
            soon_set.add(self.events[i]["instrument"])
            i += 1
        self.popup_manager.update_will_play_soon(soon_set)

        # V9.1：旋律乐器锚点切换（每 8~16 秒随机）
        self.popup_manager.maybe_switch_anchors(current_time)

        # V9.4：推进旋律乐器曲线相位（连续时间驱动，音符间断不重置）
        self.popup_manager.update_melodic_phase(current_time)

        if self.event_index >= len(self.events) and current_time > self.total_time:
            self._finish()
            return

        self.root.after(10, self._tick)

    def _progress_width(self):
        """V9.5：进度条可用宽度 = 进度外框实际宽度（修复硬编码 500px）"""
        w = self.progress_outer.winfo_width()
        return max(10, w - 4) if w and w > 4 else 500

    def _update_status_display(self):
        """V9.5：刷新状态显示区域（上=统计 / 中=MVP排名 / 下=最近事件明细）"""
        if not self.is_playing:
            return

        current_time = time.perf_counter() - self.start_time
        self.recent_events = [e for e in self.recent_events
                              if current_time - e["time"] < STATUS_WINDOW_SECONDS]

        active_instruments = set(e["instrument"] for e in self.recent_events)

        lines = []
        # --- 上部：原有统计信息 ---
        lines.append("=" * 52)
        lines.append(f"  时间: {current_time:.1f}s / {self.total_time:.1f}s")
        lines.append(f"  同时活跃乐器: {len(active_instruments)} 种")
        lines.append(f"  最近 {STATUS_WINDOW_SECONDS}s 内事件: {len(self.recent_events)} 个")
        lines.append(f"  主音量: {int(self.sound_engine.master_volume * 100)}%")
        lines.append(f"  活跃弹窗: {len(_window_data)} 个")
        lines.append("=" * 52)

        # --- 中部：MVP 排名表（V9.5 新增：最近 1.5 秒发声次数 Top5 + 条形图）---
        lines.append("  【MVP 排名】最近1.5秒发声次数 Top5")
        counter = Counter(e["instrument"] for e in self.recent_events)
        if counter:
            for rank, (inst, cnt) in enumerate(counter.most_common(5), 1):
                bar = "#" * min(cnt, 20)
                lines.append(f"  {rank}. {inst:8s} {cnt:3d}次 {bar}")
        else:
            lines.append("  (暂无活跃乐器)")
        lines.append("=" * 52)

        # --- 下部：每种乐器最新音符 + 最近 5 条事件明细 ---
        latest_by_instrument = {}
        for e in self.recent_events:
            inst = e["instrument"]
            if inst not in latest_by_instrument or e["time"] > latest_by_instrument[inst]["time"]:
                latest_by_instrument[inst] = e

        for inst in sorted(latest_by_instrument.keys()):
            e = latest_by_instrument[inst]
            lines.append(f"  {inst:8s} | {e['note']:8s} | "
                         f"{e['freq']:7.1f}Hz | shift={e['shift']:+6.1f}")

        lines.append("-" * 52)
        for e in self.recent_events[-5:]:
            lines.append(f"  [{e['time']:.2f}s] {e['instrument']:8s} | "
                         f"{e['note']:8s} | {e['freq']:7.1f}Hz")

        self.status_text.configure(state="normal")
        self.status_text.delete("1.0", "end")
        self.status_text.insert("1.0", "\n".join(lines))
        self.status_text.configure(state="disabled")

        self.root.after(STATUS_REFRESH_MS, self._update_status_display)

    def _set_status(self, text):
        """显示临时消息"""
        self.status_text.configure(state="normal")
        self.status_text.delete("1.0", "end")
        self.status_text.insert("1.0", text)
        self.status_text.configure(state="disabled")

    def _stop(self):
        """手动停止"""
        self.is_playing = False
        self.sound_engine.stop_all()
        if self.vocals_player is not None:
            self.vocals_player.stop()
        if self.mv_player is not None:
            self.mv_player.stop()
        self.popup_manager.stop()
        self._set_status("已停止")
        self.logger.info("用户手动停止播放")
        self.root.after(1000, self.root.quit)

    def _finish(self):
        """播放结束"""
        self.is_playing = False
        self.sound_engine.stop_all()
        if self.vocals_player is not None:
            self.vocals_player.stop()
        if self.mv_player is not None:
            self.mv_player.stop()
        self.popup_manager.stop()
        self._set_status("播放完毕！")
        # V9.5：进度条满格按面板实际宽度（修复硬编码 500px）
        self.progress_bar.config(width=self._progress_width())
        self.logger.info("========== 播放结束 ==========")
        self.root.after(3000, self.root.quit)


# ============================================================
# 第十七部分：主程序入口
# ============================================================

def main():
    """主程序入口"""
    logger = setup_logger()
    logger.info("=" * 50)
    logger.info("  《人是猫》弹窗音乐演奏器 v10.0 正式版")
    logger.info("  GUI嵌入视频(25%缩放) + 1.0倍速 + 多区域避让 + 乐器拉满 + 人声50% + 窗口350×190")
    logger.info("  V9.1 新增: 打击乐边缘物理弹跳 | 旋律动态分区 | 歌词悬浮窗")
    logger.info("  V9.2 修复: 物理弹跳出生点空区间 BUG | 工作线程全面容错")
    logger.info("  V9.3 改进: 预定轨迹弹跳（无瞬移）| 歌词打点工具对齐修复")
    logger.info("  V9.4 新增: 旋律音高动态映射 | 大提琴优美曲线 | 非军鼓炫技掉落")
    logger.info("  V9.5 新增: MVP排名表 | 禁区避让补全 | 旋律随机游走 | 非军鼓撞墙摆动 | 进度条修复")
    logger.info("  V10.0 收尾: 丢弃标记 | 歌词禁区 | 大步长蛇形错开 | 打击乐六边位置池")
    logger.info("=" * 50)

    # 开源降级逻辑：
    # 1) 原曲音符表存在 → 正常使用；
    # 2) 缺失但有内置演示曲（原创、无版权）→ 自动切换，克隆仓库即可直接运行；
    # 3) 两者都没有 → 给出清晰的准备素材指引后退出（不再甩 traceback）。
    midi_json_path = MIDI_JSON_PATH
    if not os.path.exists(midi_json_path):
        if os.path.exists(DEMO_MIDI_JSON_PATH):
            midi_json_path = DEMO_MIDI_JSON_PATH
            logger.warning("未找到原曲音符表（data/midi_analysis.json），"
                           "已自动切换为内置演示曲（原创、无版权）")
        else:
            logger.error("找不到 MIDI 音符表（data/midi_analysis.json），也没有内置演示曲。")
            logger.error("请先用你自己的 MIDI 生成音符表：")
            logger.error("  python tools\\midi_analyzer.py 你的歌曲.mid data\\midi_analysis.json")
            logger.error("（详见 README「素材准备」一节）")
            sys.exit(2)

    try:
        events = build_events(midi_json_path, logger)
    except FileNotFoundError:
        logger.error(f"音符表文件不存在: {midi_json_path}")
        sys.exit(2)
    if not events:
        logger.error("没有找到任何事件！")
        return

    vocals_player = VocalsPlayer(logger)
    player = Player(events, logger, vocals_player)
    player.run()
    logger.info("程序退出")


if __name__ == "__main__":
    main()
