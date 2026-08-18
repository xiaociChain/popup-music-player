# -*- coding: utf-8 -*-
"""
弹窗音乐演奏器 v7.2 — 数学曲线之舞 + 物理沙盒
=====================================================
功能：用 Windows 原生窗口沿数学曲线/物理轨迹运动 + 系统声音 + 人声
日期：2026-08-15

v7.2 相比 v7.1 的改动：
    1. 数学曲线动画（旋律乐器）：
       大提琴 → 正弦波：从左到右水平移动，Y 轴按 sin 上下起伏
       音乐盒 → 利萨如曲线：8 字形/螺旋形轨迹
       陶笛 & 音栓风琴 → 螺旋上升：围绕中心点旋转并缓慢上升（DNA 螺旋）

    2. 物理沙盒（打击乐器）：
       低音鼓 → 桌面弹珠：从顶部落下，碰任务栏反弹，最终滚出边缘
       军鼓组 → 粒子喷泉：从底部中央向上喷射，受重力呈抛物线落下
       牛铃 → 同心圆：围绕屏幕中心按圆形轨迹运动
       其余打击乐 → Toast 通知：右下角滑入 + 旋转抖动 + 融化消失

    3. 性能优化：
       使用 DeferWindowPos 批量更新窗口位置（60fps 动画循环）
       AnimationState 类管理每个窗口的动画状态
       非阻塞消息泵处理 WM_PAINT

    4. Toast 通知窗口：
       深色背景（RGB 30,30,30）+ 白色文字
       出现时 2-3 圈旋转抖动 + 从右滑入
       消失时从顶部"融化"塌陷

v7.1 修复（继承）：
    CreateFont→LOGFONT+CreateFontIndirect
    SetTimer/KillTimer→ctypes
    TextOut→ExtTextOut

v7.0 功能（继承）：
    pywin32 原生窗口 + 集块分区 + 系统图标 + 声音更换 + 音量调节
"""

# ============================================================
# 第一部分：导入库 + 警告抑制
# ============================================================

import tkinter as tk        # GUI 控制面板
from tkinter import ttk     # ttk 控件
import pygame               # 声音播放引擎
import numpy as np          # 数组运算
import json                 # JSON 读写
import os                   # 文件路径
import math                 # 数学运算（sin/cos/pi）
import time                 # 时间计算（perf_counter 高精度计时）
import random               # 随机数（弹珠初始位置等）
import logging              # 日志系统
import warnings             # 警告控制
import sys                  # 系统操作
import glob                 # 文件通配符
import threading            # 多线程（动画工作线程）
import queue as _queue      # 线程安全队列
import ctypes               # 调用 user32/gdi32 中 pywin32 缺失的 API

import win32gui             # 窗口创建、消息泵、GDI 绘制
import win32con             # Windows 常量
import win32api             # 系统信息

import librosa              # 音频分析
from pydub import AudioSegment
from pydub.silence import detect_leading_silence

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

# ============================================================
# 第二部分：配置常量
# ============================================================

MEDIA_DIR = r"C:\Windows\Media"
MIDI_JSON_PATH = r"F:\tranffg\midi_analysis.json"
VOCALS_PATH = r"D:\FFOutput\人是猫_人声.wav"
VOCALS_TRIMMED_PATH = r"F:\tranffg\vocals_trimmed.wav"
LOG_PATH = r"F:\tranffg\player_v7_2.log"

VOCALS_VOLUME = 0.7
MASTER_VOLUME = 0.8

SILENCE_THRESHOLD_DB = -40.0
SILENCE_CHUNK_MS = 10

STATUS_WINDOW_SECONDS = 1.5
STATUS_REFRESH_MS = 200

# V7.2 弹窗参数
MAX_POPUPS = 30              # 最大同时活跃窗口数
POPUP_WIDTH = 300
POPUP_HEIGHT = 100
WS_EX_NOACTIVATE = 0x08000000

# V7.2 动画参数
TARGET_FPS = 60              # 动画帧率
FRAME_TIME = 1.0 / TARGET_FPS

# V7.2 物理常量（桌面弹珠 & 粒子喷泉）
GRAVITY = 0.8                # 每帧重力加速度（px/frame²）
FRICTION = 0.99              # 空气阻力系数（每帧水平速度乘以 0.99）
BOUNCE = 0.75                # 弹性系数（反弹时保留 75% 能量）
TASKBAR_HEIGHT = 48          # 任务栏高度估算

# V7.2 SWP 常量（SetWindowPos / DeferWindowPos 用）
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

# ============================================================
# 第三部分：乐器 → 声音映射表（继承 v6.0）
# ============================================================

MELODIC_MAP = {
    "Cello":           ("Windows Balloon.wav",            "大提琴"),
    "Ocarina":         ("Windows Notify.wav",             "陶笛"),
    "Music Box":       ("chimes.wav",                     "音乐盒"),
    "Drawbar Organ":   ("Windows Battery Critical.wav",   "音栓风琴"),
}

PERCUSSION_MAP = {
    35: ("Windows Default.wav",       "低音鼓"),
    36: ("Windows Default.wav",       "低音鼓"),
    38: ("Windows Critical Stop.wav", "军鼓"),
    40: ("Windows Critical Stop.wav", "电子军鼓"),
    37: ("Windows Critical Stop.wav", "边击"),
    39: ("Windows Critical Stop.wav", "拍手"),
    42: ("Windows Critical Stop.wav", "踩镲"),
    56: ("Windows Ding.wav",          "牛铃"),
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

SOUND_WINDOW_MAP = {
    "Windows Error.wav":            ("error", "错误"),
    "Windows Critical Stop.wav":    ("error", "严重错误"),
    "Windows Hardware Fail.wav":    ("error", "硬件故障"),
    "Windows Battery Critical.wav": ("error", "电量严重不足"),
    "Windows Exclamation.wav":      ("warning", "警告"),
    "Windows Battery Low.wav":      ("warning", "电量低"),
    "Windows Pop-up Blocked.wav":   ("warning", "弹出窗口已阻止"),
    "Windows Default.wav":          ("info", "消息"),
    "Windows Ding.wav":              ("info", "提示"),
    "Windows Balloon.wav":          ("info", "气球通知"),
    "Windows Notify.wav":           ("info", "通知"),
    "chimes.wav":                   ("info", "系统提示"),
}

# ============================================================
# 第四部分（V7.2 新增）：乐器 → 动画类型映射
# ============================================================

# 动画类型常量
ANIM_SINE_WAVE = "sine_wave"      # 正弦波（大提琴）
ANIM_LISSAJOUS = "lissajous"      # 利萨如曲线（音乐盒）
ANIM_SPIRAL_UP = "spiral_up"      # 螺旋上升（陶笛 & 音栓风琴）
ANIM_PINBALL   = "pinball"        # 桌面弹珠（低音鼓）
ANIM_FOUNTAIN  = "fountain"       # 粒子喷泉（军鼓组）
ANIM_CIRCLE    = "circle"         # 同心圆（牛铃）
ANIM_TOAST     = "toast"          # Toast 通知（其余打击乐）

# 旋律乐器 → 动画类型
MELODIC_ANIM_MAP = {
    "大提琴":     ANIM_SINE_WAVE,
    "音乐盒":     ANIM_LISSAJOUS,
    "陶笛":       ANIM_SPIRAL_UP,
    "音栓风琴":   ANIM_SPIRAL_UP,
}

# 打击乐器 → 动画类型
PERCUSSION_ANIM_MAP = {
    "低音鼓":     ANIM_PINBALL,
    "军鼓":       ANIM_FOUNTAIN,
    "电子军鼓":   ANIM_FOUNTAIN,
    "边击":       ANIM_FOUNTAIN,
    "拍手":       ANIM_FOUNTAIN,
    "踩镲":       ANIM_FOUNTAIN,
    "牛铃":       ANIM_CIRCLE,
    "高音地嗵":   ANIM_TOAST,
    "打点镲1":    ANIM_TOAST,
    "铃铛":       ANIM_TOAST,
    "铃鼓":       ANIM_TOAST,
    "飞溅镲":     ANIM_TOAST,
    "击碎镲2":    ANIM_TOAST,
    "击木":       ANIM_TOAST,
    "未知打击乐": ANIM_TOAST,
    "闷音三角铁": ANIM_TOAST,
    "开音三角铁": ANIM_TOAST,
    "沙锤":       ANIM_TOAST,
}

# 每种动画的持续时间（秒）
ANIM_DURATIONS = {
    ANIM_SINE_WAVE: 1.5,
    ANIM_LISSAJOUS: 1.5,
    ANIM_SPIRAL_UP: 1.5,
    ANIM_PINBALL:   2.0,
    ANIM_FOUNTAIN:  1.5,
    ANIM_CIRCLE:    2.0,
    ANIM_TOAST:     2.5,
}

# ============================================================
# 第五部分：全局变量（窗口过程 + 窗口数据）
# ============================================================

_window_data = {}
_popup_font = None
_system_icons = {}
_wnd_proc_ref = None


def _popup_wnd_proc(hwnd, msg, wparam, lparam):
    """
    原生弹窗的窗口过程函数（V7.2 增强：Toast 深色背景）

    V7.2 改动：
        - WM_PAINT 增加 Toast 窗口特殊绘制（深色背景 + 白色文字）
        - 移除 WM_TIMER 处理（动画循环管理生命周期，不再需要定时器）
        - 新增 WM_CLOSE 处理（用户点击关闭按钮时销毁窗口）
    """
    if msg == win32con.WM_PAINT:
        hdc, ps = win32gui.BeginPaint(hwnd)
        data = _window_data.get(hwnd, {})
        icon = data.get("icon", 0)
        text = data.get("text", "")
        is_toast = data.get("is_toast", False)

        # Toast 窗口：深色背景 + 白色文字
        if is_toast:
            try:
                rect = win32gui.GetClientRect(hwnd)
                dark_brush = win32gui.CreateSolidBrush(win32api.RGB(30, 30, 30))
                win32gui.FillRect(hdc, rect, dark_brush)
                win32gui.DeleteObject(dark_brush)
                win32gui.SetTextColor(hdc, win32api.RGB(255, 255, 255))
            except Exception:
                pass  # GDI 失败时使用默认背景

        # 选择字体
        old_font = None
        if _popup_font:
            old_font = win32gui.SelectObject(hdc, _popup_font)

        # 绘制系统图标
        if icon:
            win32gui.DrawIcon(hdc, 10, 15, icon)

        # 绘制文字（ExtTextOut，V7.1 修复）
        win32gui.SetBkMode(hdc, win32con.TRANSPARENT)
        y = 8
        for line in text.split("\n"):
            win32gui.ExtTextOut(hdc, 55, y, 0, None, line, None)
            y += 18

        if old_font:
            win32gui.SelectObject(hdc, old_font)
        win32gui.EndPaint(hwnd, ps)
        return 0

    elif msg == win32con.WM_CLOSE:
        win32gui.DestroyWindow(hwnd)
        return 0

    elif msg == win32con.WM_DESTROY:
        _window_data.pop(hwnd, None)
        return 0

    else:
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)


# ============================================================
# 第六部分（V7.2 新增）：AnimationState 类
# ============================================================

class AnimationState:
    """
    每个活跃窗口的动画状态（V7.2 核心）

    7 种动画类型：
        sine_wave  : 正弦波 — X 线性推进，Y = center_y + amp * sin(2π·f·t)
        lissajous  : 利萨如 — X = cx + Ax·sin(a·2π·f·t+δ), Y = cy + Ay·sin(b·2π·f·t)
        spiral_up  : 螺旋上升 — 围绕中心旋转 + 缓慢上升 + 半径增长
        pinball    : 桌面弹珠 — 重力下落 + 地面反弹 + 摩擦减速
        fountain   : 粒子喷泉 — 向上喷射 + 重力下落（抛物线）
        circle     : 同心圆 — 围绕中心匀速圆周运动
        toast      : Toast — 滑入 + 旋转抖动 + 融化消失
    """

    def __init__(self, hwnd, anim_type, start_time, duration, screen_w, screen_h, params):
        self.hwnd = hwnd
        self.anim_type = anim_type
        self.start_time = start_time
        self.duration = duration
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.params = params

        # 当前位置和尺寸
        self.x = float(params.get("start_x", 100))
        self.y = float(params.get("start_y", 100))
        self.width = POPUP_WIDTH
        self.height = POPUP_HEIGHT

        # 速度（物理动画用）
        self.vx = float(params.get("vx", 0))
        self.vy = float(params.get("vy", 0))

        # 动画参数
        self.center_x = params.get("center_x", screen_w // 2)
        self.center_y = params.get("center_y", screen_h // 2)
        self.amplitude = params.get("amplitude", 100)
        self.frequency = params.get("frequency", 0.5)
        self.radius = params.get("radius", 100)
        self.start_angle = params.get("start_angle", 0)

        # Toast 融化状态
        self.melting = False
        self._melt_amount = 0

        # 初始化位置
        self._init_position()

    def _init_position(self):
        """根据动画类型设置初始位置"""
        at = self.anim_type
        if at == ANIM_SINE_WAVE:
            self.x = 0.0
            self.y = self.center_y - POPUP_HEIGHT / 2
        elif at == ANIM_LISSAJOUS:
            self.x = self.center_x - POPUP_WIDTH / 2
            self.y = self.center_y - POPUP_HEIGHT / 2
        elif at == ANIM_SPIRAL_UP:
            self.x = self.center_x - POPUP_WIDTH / 2
            self.y = self.center_y - POPUP_HEIGHT / 2
        elif at == ANIM_PINBALL:
            pass  # 已在 params 中设置 start_x, start_y
        elif at == ANIM_FOUNTAIN:
            pass  # 已在 params 中设置
        elif at == ANIM_CIRCLE:
            a = self.start_angle
            self.x = self.center_x + self.radius * math.cos(a) - POPUP_WIDTH / 2
            self.y = self.center_y + self.radius * math.sin(a) - POPUP_HEIGHT / 2
        elif at == ANIM_TOAST:
            # 从屏幕右侧外滑入
            self.x = float(self.screen_w)
            self.y = float(self.params.get("target_y", self.screen_h - POPUP_HEIGHT - 60))

    def update(self, current_time):
        """
        更新动画状态（每帧调用）

        返回：
            (x, y, width, height) — 当前窗口位置和尺寸
            None — 动画结束，应销毁窗口
        """
        elapsed = current_time - self.start_time

        if elapsed >= self.duration:
            return None

        at = self.anim_type

        if at == ANIM_SINE_WAVE:
            self._update_sine_wave(elapsed)
        elif at == ANIM_LISSAJOUS:
            self._update_lissajous(elapsed)
        elif at == ANIM_SPIRAL_UP:
            self._update_spiral_up(elapsed)
        elif at == ANIM_PINBALL:
            if self._update_pinball():
                return None  # 滚出屏幕
        elif at == ANIM_FOUNTAIN:
            if self._update_fountain():
                return None  # 落出屏幕
        elif at == ANIM_CIRCLE:
            self._update_circle(elapsed)
        elif at == ANIM_TOAST:
            if not self._update_toast(elapsed):
                return None  # 完全融化

        return (int(self.x), int(self.y), self.width, self.height)

    @property
    def needs_resize(self):
        """是否需要更新窗口尺寸（融化时为 True）"""
        return self.melting

    # --- 旋律乐器动画 ---

    def _update_sine_wave(self, t):
        """
        正弦波运动（大提琴）

        思路：
            X 轴：从左到右匀速水平移动
            Y 轴：围绕中心线做正弦波上下起伏
            视觉效果：像一条游动的蛇
        """
        speed = self.params.get("speed", 80)
        zone_w = self.params.get("zone_width", self.screen_w)
        self.x = (t * speed) % (zone_w - POPUP_WIDTH)
        self.y = self.center_y + self.amplitude * math.sin(
            2 * math.pi * self.frequency * t) - POPUP_HEIGHT / 2

    def _update_lissajous(self, t):
        """
        利萨如曲线运动（音乐盒）

        思路：
            X = center_x + amplitude_x * sin(freq_a * 2π * f * t + delta)
            Y = center_y + amplitude_y * sin(freq_b * 2π * f * t)
            当 freq_a:freq_b = 3:2 时形成复杂的 8 字形/花瓣形轨迹
        """
        ax = self.params.get("amplitude_x", 120)
        ay = self.params.get("amplitude_y", 80)
        fa = self.params.get("freq_a", 3)
        fb = self.params.get("freq_b", 2)
        delta = self.params.get("delta", math.pi / 2)
        phase = 2 * math.pi * self.frequency * t
        self.x = self.center_x + ax * math.sin(fa * phase + delta) - POPUP_WIDTH / 2
        self.y = self.center_y + ay * math.sin(fb * phase) - POPUP_HEIGHT / 2

    def _update_spiral_up(self, t):
        """
        螺旋上升运动（陶笛 & 音栓风琴）

        思路：
            angle = angular_speed * t（匀速旋转）
            radius = radius_start + radius_growth * t（半径缓慢增大）
            x = center_x + radius * cos(angle) - width/2
            y = center_y - ascent_speed * t + radius * sin(angle) - height/2
            视觉效果：像 DNA 螺旋一样盘旋上升
        """
        ang_speed = self.params.get("angular_speed", 3.0)
        r_start = self.params.get("radius_start", 50)
        r_growth = self.params.get("radius_growth", 15)
        ascent = self.params.get("ascent_speed", 25)

        angle = ang_speed * t
        radius = r_start + r_growth * t
        self.x = self.center_x + radius * math.cos(angle) - POPUP_WIDTH / 2
        self.y = self.center_y - ascent * t + radius * math.sin(angle) - POPUP_HEIGHT / 2

    # --- 打击乐器动画（物理沙盒）---

    def _update_pinball(self):
        """
        桌面弹珠（低音鼓）

        思路：
            1. 每帧 vy += GRAVITY（重力加速）
            2. 每帧 vx *= FRICTION（空气阻力）
            3. 碰到地面（任务栏上方）时 vy = -vy * BOUNCE（反弹+能量损耗）
            4. 滚出屏幕左右边缘时返回 True（销毁窗口）
        """
        self.vy += GRAVITY
        self.vx *= FRICTION
        self.x += self.vx
        self.y += self.vy

        ground = self.screen_h - TASKBAR_HEIGHT - self.height
        if self.y >= ground:
            self.y = ground
            self.vy = -self.vy * BOUNCE

        if self.x < -self.width or self.x > self.screen_w:
            return True  # 销毁
        return False

    def _update_fountain(self):
        """
        粒子喷泉（军鼓组）

        思路：
            1. 初始向上喷射（vy 为负值）
            2. 每帧 vy += GRAVITY（重力减速然后下落）
            3. 每帧 vx *= FRICTION（水平减速）
            4. 落出屏幕底部时返回 True（销毁窗口）
        """
        self.vy += GRAVITY
        self.vx *= FRICTION
        self.x += self.vx
        self.y += self.vy

        if self.y > self.screen_h:
            return True  # 销毁
        return False

    def _update_circle(self, t):
        """
        同心圆运动（牛铃）

        思路：
            angle = start_angle + angular_speed * t
            x = center_x + radius * cos(angle) - width/2
            y = center_y + radius * sin(angle) - height/2
            视觉效果：像旋转的雷达扫描线
        """
        ang_speed = self.params.get("angular_speed", 1.5)
        angle = self.start_angle + ang_speed * t
        self.x = self.center_x + self.radius * math.cos(angle) - POPUP_WIDTH / 2
        self.y = self.center_y + self.radius * math.sin(angle) - POPUP_HEIGHT / 2

    # --- Toast 通知动画 ---

    def _update_toast(self, t):
        """
        Toast 通知动画（其余打击乐）

        三阶段动画：
            1. 滑入阶段（0 ~ slide_duration）：
               从屏幕右侧滑入 + 快速旋转抖动（模拟 2-3 圈旋转）
            2. 显示阶段（slide_duration ~ duration - melt_duration）：
               静止在右下角
            3. 融化阶段（最后 melt_duration 秒）：
               窗口从顶部开始"融化"塌陷（高度逐渐减小，顶部向下移动）

        返回：
            True — 窗口仍在显示
            False — 完全融化，应销毁
        """
        slide_dur = 0.3
        melt_dur = 0.5
        target_x = self.params.get("target_x", self.screen_w - POPUP_WIDTH - 20)
        target_y = self.params.get("target_y", self.screen_h - POPUP_HEIGHT - 60)

        if t < slide_dur:
            # 阶段 1：滑入 + 旋转抖动
            progress = t / slide_dur
            start_x = float(self.screen_w)
            self.x = start_x + (target_x - start_x) * progress
            # 旋转抖动：高频 Y 轴振荡，振幅随进度衰减
            rot_speed = 4 * math.pi  # 2 圈
            rot_amp = 25 * (1 - progress)
            self.y = target_y + math.sin(t * rot_speed * 2) * rot_amp
            self.melting = False

        elif t < self.duration - melt_dur:
            # 阶段 2：静止显示
            self.x = float(target_x)
            self.y = float(target_y)
            self.melting = False

        else:
            # 阶段 3：融化消失
            melt_progress = (t - (self.duration - melt_dur)) / melt_dur
            if melt_progress >= 1.0:
                return False  # 完全融化

            self.melting = True
            self._melt_amount = int(POPUP_HEIGHT * melt_progress)
            self.x = float(target_x)
            # 顶部向下移动（y 增大），高度减小 → 底部固定
            self.y = float(target_y) + self._melt_amount
            self.height = POPUP_HEIGHT - self._melt_amount

        return True


# ============================================================
# 第七部分（V7.2 新增）：Win32AnimationManager 类
# ============================================================

class Win32AnimationManager:
    """
    原生 Windows 动画弹窗管理器（V7.2 新增）

    核心设计：
        1. 独立工作线程运行 60fps 动画循环
        2. 每帧：计算所有活跃窗口的新位置 → DeferWindowPos 批量更新
        3. 动画结束时自动销毁窗口
        4. 主线程通过队列提交新弹窗请求

    性能优化：
        使用 BeginDeferWindowPos / DeferWindowPos / EndDeferWindowPos
        批量更新所有窗口位置，避免逐个 SetWindowPos 的性能开销
    """

    WND_CLASS_NAME = "V72PopupWindow"

    def __init__(self, logger):
        self.logger = logger
        self.screen_w = win32api.GetSystemMetrics(0)
        self.screen_h = win32api.GetSystemMetrics(1)

        self._queue = _queue.Queue()
        self._worker_thread = None
        self._running = False

        # 活跃窗口字典：hwnd → AnimationState
        self._active_windows = {}

        global _wnd_proc_ref
        _wnd_proc_ref = _popup_wnd_proc

    def _load_icons(self):
        """加载 Windows 系统图标（4 种）"""
        global _system_icons
        _system_icons = {
            "error": win32gui.LoadIcon(0, win32con.IDI_ERROR),
            "warning": win32gui.LoadIcon(0, win32con.IDI_WARNING),
            "info": win32gui.LoadIcon(0, win32con.IDI_INFORMATION),
            "application": win32gui.LoadIcon(0, win32con.IDI_APPLICATION),
        }
        self.logger.info("系统图标加载完成（4 种）")

    def _create_font(self):
        """创建微软雅黑字体（V7.1 修复版：LOGFONT + CreateFontIndirect）"""
        global _popup_font
        try:
            lf = win32gui.LOGFONT()
            lf.lfHeight = 14
            lf.lfWeight = 400
            lf.lfCharSet = win32con.DEFAULT_CHARSET
            lf.lfFaceName = "Microsoft YaHei"
            _popup_font = win32gui.CreateFontIndirect(lf)
            self.logger.info("弹窗字体创建成功（微软雅黑 14px）")
        except Exception as e:
            self.logger.warning(f"字体创建失败，将使用默认字体: {e}")
            _popup_font = None

    def _register_class(self):
        """注册窗口类"""
        wc = win32gui.WNDCLASS()
        wc.style = win32con.CS_HREDRAW | win32con.CS_VREDRAW
        wc.lpfnWndProc = _popup_wnd_proc
        wc.hInstance = win32api.GetModuleHandle(None)
        wc.hIcon = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
        wc.hCursor = win32gui.LoadCursor(0, win32con.IDC_ARROW)
        wc.hbrBackground = win32con.COLOR_WINDOW + 1
        wc.lpszClassName = self.WND_CLASS_NAME
        try:
            win32gui.RegisterClass(wc)
            self.logger.info(f"窗口类注册成功: {self.WND_CLASS_NAME}")
        except Exception as e:
            self.logger.warning(f"窗口类注册失败（可能已注册）: {e}")

    def _calc_params(self, anim_type):
        """
        根据动画类型计算初始参数

        屏幕分区（继承 V7.0 集块思路）：
            左 1/3：大提琴正弦波
            中 1/3：陶笛 & 音栓风琴螺旋
            右 1/3：音乐盒利萨如
        """
        zone_w = self.screen_w // 3

        if anim_type == ANIM_SINE_WAVE:
            # 大提琴：正弦波，左 1/3 区域
            return {
                "center_y": self.screen_h // 2,
                "amplitude": min(self.screen_h * 0.15, 120),
                "frequency": 0.4,
                "speed": zone_w / 1.5,
                "zone_width": zone_w,
            }
        elif anim_type == ANIM_LISSAJOUS:
            # 音乐盒：利萨如，右 1/3 中心
            return {
                "center_x": zone_w * 2 + zone_w // 2,
                "center_y": self.screen_h // 2,
                "amplitude_x": 120,
                "amplitude_y": 80,
                "freq_a": 3,
                "freq_b": 2,
                "delta": math.pi / 2,
                "frequency": 0.35,
            }
        elif anim_type == ANIM_SPIRAL_UP:
            # 陶笛 & 音栓风琴：螺旋上升，中 1/3 中心
            return {
                "center_x": zone_w + zone_w // 2,
                "center_y": self.screen_h // 2,
                "radius_start": 50,
                "radius_growth": 15,
                "angular_speed": 3.0,
                "ascent_speed": 25,
            }
        elif anim_type == ANIM_PINBALL:
            # 低音鼓：桌面弹珠，从顶部随机位置落下
            return {
                "start_x": random.randint(0, self.screen_w - POPUP_WIDTH),
                "start_y": 0,
                "vx": random.uniform(-4, 4),
                "vy": 0,
            }
        elif anim_type == ANIM_FOUNTAIN:
            # 军鼓组：粒子喷泉，从底部中央向上喷射
            return {
                "start_x": self.screen_w // 2 - POPUP_WIDTH // 2 + random.randint(-60, 60),
                "start_y": self.screen_h - POPUP_HEIGHT - 50,
                "vx": random.uniform(-4, 4),
                "vy": random.uniform(-28, -20),
            }
        elif anim_type == ANIM_CIRCLE:
            # 牛铃：同心圆，围绕屏幕中心
            return {
                "center_x": self.screen_w // 2,
                "center_y": self.screen_h // 2 - 80,
                "radius": 200,
                "angular_speed": 1.5,
                "start_angle": random.uniform(0, 2 * math.pi),
            }
        elif anim_type == ANIM_TOAST:
            # Toast 通知：右下角
            return {
                "target_x": self.screen_w - POPUP_WIDTH - 20,
                "target_y": self.screen_h - POPUP_HEIGHT - 60,
            }
        return {}

    def create_animated_popup(self, text, icon_type, instrument_name, is_percussion):
        """
        请求创建一个动画弹窗（线程安全）

        参数：
            text: 窗口内容
            icon_type: 图标类型（"error"/"warning"/"info"）
            instrument_name: 乐器名（确定动画类型）
            is_percussion: 是否为打击乐
        """
        if not self._running:
            return

        if is_percussion:
            anim_type = PERCUSSION_ANIM_MAP.get(instrument_name, ANIM_TOAST)
        else:
            anim_type = MELODIC_ANIM_MAP.get(instrument_name, ANIM_SINE_WAVE)

        duration = ANIM_DURATIONS.get(anim_type, 1.5)
        params = self._calc_params(anim_type)

        self._queue.put((text, icon_type, anim_type, duration, params))

    def start(self):
        """启动工作线程"""
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def stop(self):
        """停止工作线程"""
        self._running = False
        self._queue.put(None)

    def _worker_loop(self):
        """
        工作线程主循环（60fps 动画引擎）

        每帧执行：
            1. 从队列取出新弹窗请求 → 创建窗口 + AnimationState
            2. 对每个活跃窗口调用 state.update() → 计算新位置
            3. 用 DeferWindowPos 批量更新所有窗口位置
            4. 销毁动画结束的窗口
            5. 处理消息泵（WM_PAINT / WM_DESTROY 等）
        """
        # 初始化
        self._load_icons()
        self._create_font()
        self._register_class()
        self.logger.info("Win32AnimationManager 工作线程已启动 (60fps)")

        user32 = ctypes.windll.user32

        while self._running:
            frame_start = time.perf_counter()

            # 1. 处理新弹窗请求
            self._process_creation_queue()

            # 2. 动画更新
            current_time = time.perf_counter()
            updates = []
            expired = []

            for hwnd, state in list(self._active_windows.items()):
                result = state.update(current_time)
                if result is None:
                    expired.append(hwnd)
                else:
                    x, y, w, h = result
                    if state.needs_resize:
                        # 融化窗口：更新位置 + 尺寸
                        updates.append((hwnd, x, y, w, h,
                                        SWP_NOACTIVATE | SWP_NOZORDER))
                    else:
                        # 普通窗口：仅更新位置
                        updates.append((hwnd, x, y, 0, 0,
                                        SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE))

            # 3. 批量更新窗口位置
            if updates:
                self._batch_update_positions(updates, user32)

            # 4. 销毁过期窗口
            for hwnd in expired:
                self._active_windows.pop(hwnd, None)
                try:
                    win32gui.DestroyWindow(hwnd)
                except Exception:
                    pass

            # 5. 消息泵（非阻塞）
            try:
                win32gui.PumpWaitingMessages()
            except Exception:
                pass

            # 6. 帧率控制
            elapsed = time.perf_counter() - frame_start
            sleep_time = FRAME_TIME - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

        # 清理
        for hwnd in list(self._active_windows.keys()):
            try:
                win32gui.DestroyWindow(hwnd)
            except Exception:
                pass
        self._active_windows.clear()
        _window_data.clear()
        self.logger.info("Win32AnimationManager 工作线程已停止")

    def _process_creation_queue(self):
        """从队列取出新弹窗请求并创建窗口"""
        while True:
            try:
                item = self._queue.get_nowait()
            except _queue.Empty:
                break

            if item is None:
                self._running = False
                break

            if len(self._active_windows) >= MAX_POPUPS:
                continue

            text, icon_type, anim_type, duration, params = item

            # 创建 AnimationState（先用初始位置）
            start_time = time.perf_counter()
            state = AnimationState(
                hwnd=None,
                anim_type=anim_type,
                start_time=start_time,
                duration=duration,
                screen_w=self.screen_w,
                screen_h=self.screen_h,
                params=params,
            )

            try:
                # 在初始位置创建窗口
                hwnd = win32gui.CreateWindowEx(
                    win32con.WS_EX_TOPMOST | WS_EX_NOACTIVATE,
                    self.WND_CLASS_NAME,
                    "人是猫",
                    win32con.WS_OVERLAPPED | win32con.WS_CAPTION | win32con.WS_SYSMENU,
                    int(state.x), int(state.y),
                    POPUP_WIDTH, POPUP_HEIGHT,
                    0, 0,
                    win32api.GetModuleHandle(None),
                    None
                )

                # 设置图标
                icon = _system_icons.get(icon_type,
                        _system_icons.get("info", 0))
                if icon:
                    win32gui.SendMessage(hwnd, win32con.WM_SETICON, 0, icon)
                    win32gui.SendMessage(hwnd, win32con.WM_SETICON, 1, icon)

                # 存储窗口数据（WM_PAINT 用）
                is_toast = (anim_type == ANIM_TOAST)
                _window_data[hwnd] = {
                    "text": text,
                    "icon": icon,
                    "is_toast": is_toast,
                }

                # 显示窗口
                win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)

                # 绑定 hwnd 到 AnimationState
                state.hwnd = hwnd
                self._active_windows[hwnd] = state

            except Exception as e:
                self.logger.error(f"创建窗口失败: {e}")

    def _batch_update_positions(self, updates, user32):
        """
        使用 DeferWindowPos 批量更新窗口位置

        思路：
            BeginDeferWindowPos(n) → 分配 n 个窗口的更新结构
            DeferWindowPos(hdwp, hwnd, ...) → 逐个添加更新项
            EndDeferWindowPos(hdwp) → 一次性提交所有更新

        如果 DeferWindowPos 失败，回退到逐个 SetWindowPos
        """
        try:
            hdwp = user32.BeginDeferWindowPos(len(updates))
            if hdwp:
                for hwnd, x, y, w, h, flags in updates:
                    user32.DeferWindowPos(hdwp, int(hwnd), 0, x, y, w, h, flags)
                user32.EndDeferWindowPos(hdwp)
                return
        except Exception as e:
            self.logger.warning(f"DeferWindowPos 失败，回退到逐个更新: {e}")

        # 回退：逐个更新
        for hwnd, x, y, w, h, flags in updates:
            try:
                user32.SetWindowPos(int(hwnd), 0, x, y, w, h, flags)
            except Exception:
                pass


# ============================================================
# 第八部分：获取可用的 Windows WAV 文件列表
# ============================================================

def get_available_wav_files():
    """扫描 C:\\Windows\\Media 目录，返回 WAV 文件列表"""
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
    logger = logging.getLogger("player_v7_2")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    file_handler = logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(console_handler)
    return logger


# ============================================================
# 第十部分：WAV 频率分析
# ============================================================

_wav_freq_cache = {}

def analyze_wav_frequency(wav_path, logger):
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
    if freq <= 0:
        return 69.0
    return 69.0 + 12.0 * math.log2(freq / 440.0)


# ============================================================
# 第十一部分：构建事件列表
# ============================================================

def build_events(midi_json_path, logger):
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
# 第十二部分：声音引擎（继承 v4）
# ============================================================

class SoundEngine:
    def __init__(self, logger):
        self.logger = logger
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(64)
        self._sound_cache = {}
        self._audio_cache = {}
        self.master_volume = MASTER_VOLUME
        self.logger.info(f"声音引擎初始化完成 (64 声道, 主音量={self.master_volume})")

    def _load_audio(self, wav_path):
        if wav_path in self._audio_cache:
            return self._audio_cache[wav_path]
        y, sr = librosa.load(wav_path, sr=44100, mono=True)
        self._audio_cache[wav_path] = (y, sr)
        return y, sr

    def _get_sound(self, wav_path, pitch_shift):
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
        y_int16 = np.ascontiguousarray(y_int16)
        sound = pygame.sndarray.make_sound(y_int16)
        self._sound_cache[cache_key] = sound
        return sound

    def preload(self, events):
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
        sound = self._get_sound(event["sound_file"], event["pitch_shift"])
        volume = max(0.0, min(event["volume"] * self.master_volume, 1.0))
        sound.set_volume(volume)
        sound.play()

    def stop_all(self):
        pygame.mixer.stop()

    def clear_cache_for_wav(self, old_wav_path):
        keys_to_remove = [k for k in self._sound_cache if k[0] == old_wav_path]
        for k in keys_to_remove:
            del self._sound_cache[k]
        if old_wav_path in self._audio_cache:
            del self._audio_cache[old_wav_path]
        self.logger.info(f"已清除 {len(keys_to_remove)} 个缓存条目: {os.path.basename(old_wav_path)}")

    def preload_for_wav(self, events, wav_path, logger):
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
        self.master_volume = max(0.0, min(volume, 1.0))
        self.logger.info(f"主音量已设置为: {self.master_volume:.0%}")


# ============================================================
# 第十三部分：人声播放器（继承 v3）
# ============================================================

class VocalsPlayer:
    def __init__(self, logger):
        self.logger = logger
        self.sound = None
        self.is_loaded = False
        self.is_playing = False

    def load(self, wav_path):
        if not os.path.exists(wav_path):
            self.logger.error(f"人声文件不存在: {wav_path}")
            return False
        try:
            self.logger.info(f"正在加载人声文件: {wav_path}")
            audio = AudioSegment.from_wav(wav_path)
            original_duration_ms = len(audio)
            self.logger.info(f"原始时长: {original_duration_ms} ms ({original_duration_ms/1000:.2f} 秒)")

            self.leading_silence_ms = detect_leading_silence(
                audio, silence_threshold=SILENCE_THRESHOLD_DB, chunk_size=SILENCE_CHUNK_MS)
            self.logger.info(f"前导静音: {self.leading_silence_ms} ms")

            reversed_audio = audio.reverse()
            self.trailing_silence_ms = detect_leading_silence(
                reversed_audio, silence_threshold=SILENCE_THRESHOLD_DB, chunk_size=SILENCE_CHUNK_MS)
            self.logger.info(f"尾部静音: {self.trailing_silence_ms} ms")

            trimmed = audio[self.leading_silence_ms : original_duration_ms - self.trailing_silence_ms]
            self.logger.info(f"裁剪后时长: {len(trimmed)} ms ({len(trimmed)/1000:.2f} 秒)")

            trimmed.export(VOCALS_TRIMMED_PATH, format="wav")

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

            samples = np.ascontiguousarray(samples)
            self.sound = pygame.sndarray.make_sound(samples)
            self.sound.set_volume(VOCALS_VOLUME)
            self.is_loaded = True
            self.logger.info("人声文件加载完成（已裁剪静音）")
            return True
        except Exception as e:
            self.logger.error(f"人声文件加载失败: {e}")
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
# 第十四部分：声音更换对话框（继承 v4.1）
# ============================================================

class SoundReplaceDialog:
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
        tk.Label(self.dialog, text="更换乐器声音", font=("Microsoft YaHei", 13, "bold")).pack(pady=10)
        tk.Label(self.dialog, text="点击列表中的文件名选择新的声音",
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
                                       font=("Microsoft YaHei", 10, "bold"), padx=5, pady=5)
            inst_frame.pack(fill="x", padx=5, pady=6)

            current = self.current_wav[inst]
            sel_label = tk.Label(inst_frame, text=f"当前选择: {current}",
                                 font=("Consolas", 9), fg="blue", anchor="w")
            sel_label.pack(fill="x", pady=2)
            self.selection_labels[inst] = sel_label

            list_frame = tk.Frame(inst_frame)
            list_frame.pack(fill="x")
            listbox = tk.Listbox(list_frame, height=4, font=("Consolas", 8),
                                 selectmode="single", exportselection=False)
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
                e["instrument"] == inst and not e["is_percussion"] for e in self.events)
            if is_melodic:
                new_base_freq = analyze_wav_frequency(new_wav_path, self.logger)
                new_base_midi = freq_to_midi(new_base_freq)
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
# 第十五部分：音量调节面板（继承 v4）
# ============================================================

class VolumeControlDialog:
    def __init__(self, parent, sound_engine, vocals_player, logger):
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("音量调节")
        self.dialog.geometry("350x200+600+200")
        self.dialog.attributes("-topmost", True)
        self.sound_engine = sound_engine
        self.vocals_player = vocals_player

        tk.Label(self.dialog, text="音量调节", font=("Microsoft YaHei", 13, "bold")).pack(pady=10)

        inst_frame = tk.Frame(self.dialog)
        inst_frame.pack(fill="x", padx=20, pady=5)
        tk.Label(inst_frame, text="乐器总音量", font=("Microsoft YaHei", 10)).pack(anchor="w")
        self.inst_value_label = tk.Label(inst_frame,
            text=f"{int(sound_engine.master_volume * 100)}%",
            font=("Microsoft YaHei", 9), fg="gray")
        self.inst_value_label.pack(anchor="e")
        self.inst_scale = ttk.Scale(inst_frame, from_=0, to=100,
            value=int(sound_engine.master_volume * 100),
            command=self._on_inst_change, length=300)
        self.inst_scale.pack(fill="x", pady=2)

        voc_frame = tk.Frame(self.dialog)
        voc_frame.pack(fill="x", padx=20, pady=5)
        tk.Label(voc_frame, text="人声音量", font=("Microsoft YaHei", 10)).pack(anchor="w")
        current_voc_vol = VOCALS_VOLUME
        if vocals_player is not None and vocals_player.sound is not None:
            current_voc_vol = vocals_player.sound.get_volume()
        self.voc_value_label = tk.Label(voc_frame,
            text=f"{int(current_voc_vol * 100)}%",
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
# 第十六部分：播放器（V7.2：使用 Win32AnimationManager）
# ============================================================

class Player:
    """
    播放器类（V7.2）

    V7.2 改动：
        1. 用 Win32AnimationManager 替代 Win32PopupManager
        2. 所有事件创建带数学曲线/物理动画的弹窗
        3. 状态显示新增"活跃动画窗口"计数
    """

    def __init__(self, events, logger, vocals_player=None):
        self.events = events
        self.event_index = 0
        self.start_time = 0.0
        self.logger = logger
        self.vocals_player = vocals_player

        self.total_time = events[-1]["start_time"] + 2.0 if events else 0.0
        self.recent_events = []

        self.sound_engine = SoundEngine(logger)
        self.wav_files, self.wav_path_map = get_available_wav_files()
        logger.info(f"可用 WAV 文件: {len(self.wav_files)} 个")

        # V7.2：创建动画弹窗管理器
        self.popup_manager = Win32AnimationManager(logger)

        self.root = tk.Tk()
        self.root.title("人是猫 - 弹窗音乐演奏器 v7.2")
        self.root.geometry("560x650+450+500")
        self.root.minsize(500, 520)

        tk.Label(self.root, text="弹窗音乐演奏器 v7.2（数学曲线之舞 + 物理沙盒）",
                font=("Microsoft YaHei", 13, "bold")).pack(pady=(10, 2))

        self.vocals_label = tk.Label(self.root, text="人声: 待加载",
                                     font=("Microsoft YaHei", 9), fg="gray")
        self.vocals_label.pack(pady=2)

        # 状态显示
        status_frame = tk.Frame(self.root)
        status_frame.pack(fill="both", expand=True, padx=15, pady=5)
        tk.Label(status_frame, text="当前正在演奏的乐器（最近 1.5 秒）",
                font=("Microsoft YaHei", 10, "bold")).pack(anchor="w")

        text_frame = tk.Frame(status_frame)
        text_frame.pack(fill="both", expand=True)
        self.status_text = tk.Text(text_frame, height=13, width=60,
                                   font=("Consolas", 9), bg="#1e1e1e", fg="#d4d4d4",
                                   insertontime=0, wrap="word")
        status_scrollbar = tk.Scrollbar(text_frame, command=self.status_text.yview)
        self.status_text.configure(yscrollcommand=status_scrollbar.set)
        self.status_text.pack(side="left", fill="both", expand=True)
        status_scrollbar.pack(side="right", fill="y")
        self.status_text.configure(state="disabled")

        # 进度条
        progress_outer = tk.Frame(self.root, bg="#e0e0e0", height=16)
        progress_outer.pack(fill="x", padx=30, pady=2)
        self.progress_bar = tk.Frame(progress_outer, bg="#4B3FE3", width=0, height=16)
        self.progress_bar.pack(side="left", fill="y")

        self.time_label = tk.Label(self.root, text="0.0 / 0.0 秒",
                                   font=("Microsoft YaHei", 9), fg="gray")
        self.time_label.pack(pady=2)

        # 按钮区
        btn_frame = tk.Frame(self.root)
        btn_frame.pack(pady=8)
        tk.Button(btn_frame, text="停止", command=self._stop,
                  font=("Microsoft YaHei", 10), bg="#ffcccc", width=10).pack(side="left", padx=5)
        tk.Button(btn_frame, text="更换声音", command=self._open_sound_replace,
                  font=("Microsoft YaHei", 10), bg="#c8e6c9", width=12).pack(side="left", padx=5)
        tk.Button(btn_frame, text="音量调节", command=self._open_volume_control,
                  font=("Microsoft YaHei", 10), bg="#bbdefb", width=12).pack(side="left", padx=5)

        self.is_playing = False
        self.vocals_started = False

    def run(self):
        """启动播放器"""
        self.popup_manager.start()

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

        self.start_time = time.time()
        self.event_index = 0
        self.is_playing = True
        self.vocals_started = False
        self.logger.info("========== 播放开始 ==========")

        self.root.after(10, self._tick)
        self.root.after(STATUS_REFRESH_MS, self._update_status_display)
        self.root.mainloop()

    def _open_sound_replace(self):
        SoundReplaceDialog(self.root, self.events, self.sound_engine, self.logger,
                           self.wav_files, self.wav_path_map)

    def _open_volume_control(self):
        VolumeControlDialog(self.root, self.sound_engine, self.vocals_player, self.logger)

    def _tick(self):
        """定时检查并触发到期的事件"""
        if not self.is_playing:
            return

        current_time = time.time() - self.start_time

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

            # 第一个事件触发时播放人声
            if not self.vocals_started:
                if self.vocals_player is not None and self.vocals_player.is_loaded:
                    self.vocals_player.play()
                self.vocals_started = True
                self.logger.info(f"第一个事件触发，人声已开始播放 (t={current_time:.2f}s)")

            if self.event_index < 5 or self.event_index % 100 == 0:
                self.logger.debug(f"事件 #{self.event_index}: {event['instrument']} | "
                                   f"{event['note_name']} | {event['frequency']:.1f}Hz | "
                                   f"shift={event['pitch_shift']:+.1f} | t={current_time:.2f}s")

            # V7.2：创建动画弹窗
            sound_file_name = os.path.basename(event["sound_file"])
            icon_type, _ = SOUND_WINDOW_MAP.get(sound_file_name, ("info", "消息"))

            popup_text = (f"乐器：{event['instrument']}\n"
                          f"音符：{event['note_name']}\n"
                          f"频率：{event['frequency']:.1f} Hz\n"
                          f"变调：{event['pitch_shift']:+.1f} 半音")

            self.popup_manager.create_animated_popup(
                text=popup_text,
                icon_type=icon_type,
                instrument_name=event["instrument"],
                is_percussion=event["is_percussion"],
            )

            self.event_index += 1

        # 更新进度条
        if self.total_time > 0:
            progress = min(current_time / self.total_time, 1.0)
            self.progress_bar.config(width=int(progress * 500))
        self.time_label.config(text=f"{current_time:.1f} / {self.total_time:.1f} 秒")

        if self.event_index >= len(self.events) and current_time > self.total_time:
            self._finish()
            return

        self.root.after(10, self._tick)

    def _update_status_display(self):
        """刷新状态显示区域"""
        if not self.is_playing:
            return

        current_time = time.time() - self.start_time
        self.recent_events = [e for e in self.recent_events
                              if current_time - e["time"] < STATUS_WINDOW_SECONDS]

        active_instruments = set(e["instrument"] for e in self.recent_events)

        lines = []
        lines.append("=" * 52)
        lines.append(f"  时间: {current_time:.1f}s / {self.total_time:.1f}s")
        lines.append(f"  同时活跃乐器: {len(active_instruments)} 种")
        lines.append(f"  最近 {STATUS_WINDOW_SECONDS}s 内事件: {len(self.recent_events)} 个")
        lines.append(f"  主音量: {int(self.sound_engine.master_volume * 100)}%")
        lines.append(f"  活跃动画窗口: {len(_window_data)} 个")
        lines.append("=" * 52)

        latest_by_instrument = {}
        for e in self.recent_events:
            inst = e["instrument"]
            if inst not in latest_by_instrument or e["time"] > latest_by_instrument[inst]["time"]:
                latest_by_instrument[inst] = e

        for inst in sorted(latest_by_instrument.keys()):
            e = latest_by_instrument[inst]
            anim = MELODIC_ANIM_MAP.get(inst) or PERCUSSION_ANIM_MAP.get(inst, "?")
            lines.append(f"  {inst:8s} | {e['note']:8s} | "
                         f"{e['freq']:7.1f}Hz | {anim}")

        if not self.recent_events:
            lines.append("  (当前无活跃乐器)")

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
        self.status_text.configure(state="normal")
        self.status_text.delete("1.0", "end")
        self.status_text.insert("1.0", text)
        self.status_text.configure(state="disabled")

    def _stop(self):
        self.is_playing = False
        self.sound_engine.stop_all()
        if self.vocals_player is not None:
            self.vocals_player.stop()
        self.popup_manager.stop()
        self._set_status("已停止")
        self.logger.info("用户手动停止播放")
        self.root.after(1000, self.root.quit)

    def _finish(self):
        self.is_playing = False
        self.sound_engine.stop_all()
        if self.vocals_player is not None:
            self.vocals_player.stop()
        self.popup_manager.stop()
        self._set_status("播放完毕！")
        self.progress_bar.config(width=500)
        self.logger.info("========== 播放结束 ==========")
        self.root.after(3000, self.root.quit)


# ============================================================
# 第十七部分：主程序入口
# ============================================================

def main():
    logger = setup_logger()
    logger.info("=" * 50)
    logger.info("  《人是猫》弹窗音乐演奏器 v7.2")
    logger.info("  数学曲线之舞 + 物理沙盒 + Toast 通知 + 系统声音 + 人声")
    logger.info("=" * 50)

    events = build_events(MIDI_JSON_PATH, logger)
    if not events:
        logger.error("没有找到任何事件！")
        return

    vocals_player = VocalsPlayer(logger)
    player = Player(events, logger, vocals_player)
    player.run()
    logger.info("程序退出")


if __name__ == "__main__":
    main()
