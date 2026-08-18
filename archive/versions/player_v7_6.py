# -*- coding: utf-8 -*-
"""
弹窗音乐演奏器 v7.6 — Bug 修复 + 大提琴正弦 + 旋律漂移
=====================================================
功能：用 Windows 原生窗口 + 系统声音 + 人声演奏《人是猫》
日期：2026-08-15

v7.6 相比 v7.5 的改动：
    1. 修复地面卡死 Bug：
       窗口落地后不弹跳时直接 return None 销毁，不再设置 y+5/vy=2
       活跃窗口超限时也直接 return None

    2. 修正弹跳计数逻辑：
       count_active_bouncing() 排除 APPEARING 状态
       只统计 FALLING 和 THROWN_UP（真正在弹跳的窗口）

    3. 增大 Toast 窗口尺寸：
       TOAST_WIDTH 280→300, TOAST_HEIGHT 70→100
       与普通弹窗一致

    4. 打击乐位置动态化：
       随机偏移范围增大（水平 -100~0，垂直 -150~0）
       视觉上散落感更强

    5. 大提琴正弦水平运动：
       不再受重力下落，改为水平匀速 + 垂直正弦
       窗口从左到右移动，到达右边缘后从左侧重新出现
       最大生命周期 10 秒，到期自动销毁

    6. 其他旋律乐器漂移模式：
       陶笛/音栓风琴/音乐盒 改为水平匀速 + 垂直正弦漂移
       各窗口随机相位，避免同步
       最大生命周期 8 秒

    7. 生命周期管理：
       大提琴 10 秒，其他旋律 8 秒，到期自动销毁
       防止窗口无限堆积

v7.5 继承：
    动态偏移 + 智能弹跳 + Toast 倒塌 + 分区调整
v7.4 继承：
    多窗口系统 + 物理反弹 + 自定义 Toast 堆叠 + DeferWindowPos
v7.1 修复继承：
    LOGFONT+CreateFontIndirect / ctypes.SetTimer / ExtTextOut
"""

# ============================================================
# 第一部分：导入库
# ============================================================

import tkinter as tk
from tkinter import ttk
import pygame
import numpy as np
import json
import os
import math
import time
import random
import logging
import warnings
import sys
import glob
import threading
import queue as _queue
import ctypes

import win32gui
import win32con
import win32api

import librosa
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
LOG_PATH = r"F:\tranffg\player_v7_6.log"

VOCALS_VOLUME = 0.7
MASTER_VOLUME = 0.8

SILENCE_THRESHOLD_DB = -40.0
SILENCE_CHUNK_MS = 10

STATUS_WINDOW_SECONDS = 1.5
STATUS_REFRESH_MS = 200

# 弹窗参数
POPUP_WIDTH = 300
POPUP_HEIGHT = 100
WS_EX_NOACTIVATE = 0x08000000
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

# 动画参数
TARGET_FPS = 60
FRAME_TIME = 1.0 / TARGET_FPS

# 物理常量
GRAVITY = 0.6
TASKBAR_HEIGHT = 48
DISPLAY_TIME = 0.4
LOOKAHEAD_TIME = 1.0
BOUNCE_DAMPING = 0.7

# V7.5 新增：弹跳控制
MAX_WINDOWS = 50
MAX_BOUNCE_WINDOWS_PER_INSTRUMENT = 2   # 每乐器最多弹跳窗口数
BOUNCE_VX_RANGE = 4                    # 反弹水平速度范围 (±4)
GEN_OFFSET_RANDOM = 5                  # 生成位置随机偏移 (±5px)

# V7.6 Toast 参数（尺寸增大，与普通窗口一致）
TOAST_WIDTH = 300
TOAST_HEIGHT = 100
TOAST_SPACING = 5
TOAST_MAX_STACK = 8
TOAST_DISPLAY_TIME = 2.0

# V7.5 新增：Toast 倒塌
TOAST_AVALANCHE_THRESHOLD = 5          # 触发倒塌的最小堆叠数
TOAST_AVALANCHE_PROBABILITY = 0.15     # 倒塌概率

# V7.5 分区调整：旋律乐器位置（蛇形布局 + 各自步长）
MELODIC_POSITIONS = {
    "大提琴":     {"base_x": 50,   "base_y": 50,  "offset_x": 60, "offset_y": 40},
    "陶笛":       {"base_x": 700,  "base_y": 50,  "offset_x": 50, "offset_y": 30},
    "音栓风琴":   {"base_x": 900,  "base_y": 150, "offset_x": 40, "offset_y": 30},
    "音乐盒":     {"base_x": 1350, "base_y": 50,  "offset_x": 50, "offset_y": 40},
}

# V7.5 打击乐位置（右下角斜向延伸）
PINBALL_BASE_X_OFFSET = 350   # 距右边缘
PINBALL_BASE_Y_OFFSET = 100   # 距任务栏
PINBALL_STEP_X = -20          # 向左偏移
PINBALL_STEP_Y = -30          # 向上偏移

# V7.6 打击乐随机偏移范围（增大散落感）
PINBALL_RANDOM_X = 100        # 水平随机偏移范围 (0~100 向左)
PINBALL_RANDOM_Y = 150        # 垂直随机偏移范围 (0~150 向上)

# V7.6 大提琴正弦运动参数
CELLO_SPEED = 200             # 水平速度 px/s
CELLO_AMPLITUDE = 150         # 垂直振幅 px
CELLO_FREQUENCY = 1.2         # 振动频率 Hz
CELLO_LIFETIME = 10.0         # 最大生命周期 秒

# V7.6 其他旋律乐器漂移参数
MELODIC_DRIFT_SPEED = 100     # 水平速度 px/s
MELODIC_DRIFT_AMPLITUDE = 60  # 垂直振幅 px
MELODIC_DRIFT_FREQUENCY = 0.7 # 振动频率 Hz
MELODIC_LIFETIME = 8.0        # 最大生命周期 秒

# ============================================================
# 第三部分：乐器 → 声音映射表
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

PERCUSSION_ANIM_MAP = {
    "低音鼓":     "pinball",
    "军鼓":       "pinball",
    "电子军鼓":   "pinball",
    "边击":       "pinball",
    "拍手":       "pinball",
    "踩镲":       "pinball",
    "牛铃":       "pinball",
    "高音地嗵":   "toast",
    "打点镲1":    "toast",
    "铃铛":       "toast",
    "铃鼓":       "toast",
    "飞溅镲":     "toast",
    "击碎镲2":    "toast",
    "击木":       "toast",
    "未知打击乐": "toast",
    "闷音三角铁": "toast",
    "开音三角铁": "toast",
    "沙锤":       "toast",
}

# ============================================================
# 第四部分：全局变量（窗口过程）
# ============================================================

_window_data = {}
_popup_font = None
_system_icons = {}
_wnd_proc_ref = None


def _popup_wnd_proc(hwnd, msg, wparam, lparam):
    """原生弹窗窗口过程（继承 V7.4，含 Toast 深色背景）"""
    if msg == win32con.WM_PAINT:
        hdc, ps = win32gui.BeginPaint(hwnd)
        data = _window_data.get(hwnd, {})
        icon = data.get("icon", 0)
        text = data.get("text", "")
        is_toast = data.get("is_toast", False)

        if is_toast:
            try:
                rect = win32gui.GetClientRect(hwnd)
                dark_brush = win32gui.CreateSolidBrush(win32api.RGB(30, 30, 30))
                win32gui.FillRect(hdc, rect, dark_brush)
                win32gui.DeleteObject(dark_brush)
                win32gui.SetTextColor(hdc, win32api.RGB(255, 255, 255))
            except Exception:
                pass

        old_font = None
        if _popup_font:
            old_font = win32gui.SelectObject(hdc, _popup_font)

        if icon:
            win32gui.DrawIcon(hdc, 10, 10, icon)

        win32gui.SetBkMode(hdc, win32con.TRANSPARENT)
        y = 8
        for line in text.split("\n"):
            win32gui.ExtTextOut(hdc, 45, y, 0, None, line, None)
            y += 16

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
# 第五部分（V7.5 核心）：AnimationState 类
# ============================================================

class AnimationState:
    """
    每个窗口的动画状态（V7.6 增强）

    V7.6 新增：
        - 大提琴正弦水平运动（不受重力，水平匀速 + 垂直正弦）
        - 其他旋律乐器漂移模式（水平匀速 + 垂直正弦漂移）
        - 生命周期管理（大提琴10秒，其他旋律8秒）
        - 修复地面卡死 Bug（不弹跳时直接 return None）

    V7.5 继承：
        - manager 引用（用于查询活跃窗口数）
        - 反弹时赋予水平速度（游走效果）
        - Toast 倒塌摇摆（X 轴正弦摇摆）
        - 落地时检查弹跳窗口数限制

    状态：
        APPEARING → 旋律固定显示 → FALLING（大提琴/漂移转为正弦/漂移运动）
        THROWN_UP → 打击向上飞 → FALLING
        TOAST_STATIC → Toast 显示 → TOAST_FALLING
        TOAST_FALLING → Toast 下落（带摇摆）→ 销毁
    """

    APPEARING = "appearing"
    FALLING = "falling"
    THROWN_UP = "thrown_up"
    TOAST_STATIC = "toast_static"
    TOAST_FALLING = "toast_falling"

    def __init__(self, hwnd, mode, start_time, screen_w, screen_h, params, manager=None):
        self.hwnd = hwnd
        self.mode = mode
        self.start_time = start_time
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.params = params
        self.manager = manager  # V7.5：管理器引用

        # 位置
        self.x = float(params.get("start_x", 100))
        self.y = float(params.get("start_y", 100))

        # 速度
        self.vx = float(params.get("vx", 0))
        self.vy = float(params.get("vy", 0))

        # 状态
        if mode == "melodic":
            self.state = self.APPEARING
        elif mode == "pinball":
            self.state = self.THROWN_UP
        elif mode == "toast":
            self.state = self.TOAST_STATIC
        else:
            self.state = self.FALLING

        self.state_start = start_time

        # 乐器名
        self.instrument = params.get("instrument", "")

        # V7.6：大提琴正弦 / 旋律漂移模式
        self.is_cello = (mode == "melodic" and self.instrument == "大提琴")
        self.is_drift_melodic = (mode == "melodic"
                                  and self.instrument not in ("大提琴",))
        self._drift_phase = random.uniform(0, 2 * math.pi)
        self._drift_base_y = float(params.get("base_y", self.y))
        self._motion_start_x = self.x + POPUP_WIDTH  # 水平运动起始偏移
        self.max_lifetime = CELLO_LIFETIME if self.is_cello else MELODIC_LIFETIME

        # 地面
        if mode == "toast":
            self.ground_y = screen_h
        else:
            self.ground_y = screen_h - TASKBAR_HEIGHT - POPUP_HEIGHT

        # Toast 参数
        self.toast_target_y = params.get("toast_target_y", 0)
        self.toast_width = TOAST_WIDTH
        self.toast_height = TOAST_HEIGHT

        # V7.5：Toast 倒塌参数
        self.avalanche_start_time = 0    # 倒塌开始时间（用于摇摆计算）
        self.avalanche_base_x = 0        # 倒塌时的基准 X（摇摆中心）

        self.destroyed = False

    def update(self, current_time, will_play_soon):
        """更新动画状态（每帧调用）"""
        if self.destroyed:
            return None

        flags = SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE

        if self.state == self.APPEARING:
            elapsed = current_time - self.state_start
            if elapsed >= DISPLAY_TIME:
                self.state = self.FALLING
                self.state_start = current_time
                self.vy = 0
            return (int(self.x), int(self.y), 0, 0, flags)

        elif self.state == self.FALLING:
            elapsed_falling = current_time - self.state_start
            elapsed_total = current_time - self.start_time

            # V7.6：大提琴正弦水平运动（不受重力）
            if self.is_cello:
                total_x = elapsed_falling * CELLO_SPEED + self._motion_start_x
                self.x = total_x % (self.screen_w + POPUP_WIDTH) - POPUP_WIDTH
                center_y = self.screen_h // 2 - POPUP_HEIGHT // 2
                self.y = center_y + CELLO_AMPLITUDE * math.sin(
                    elapsed_falling * 2 * math.pi * CELLO_FREQUENCY)
                if elapsed_total > self.max_lifetime:
                    return None
                if not will_play_soon and elapsed_falling > 1.0:
                    return None
                return (int(self.x), int(self.y), 0, 0, flags)

            # V7.6：其他旋律乐器漂移模式（水平匀速 + 垂直正弦）
            if self.is_drift_melodic:
                total_x = elapsed_falling * MELODIC_DRIFT_SPEED + self._motion_start_x
                self.x = total_x % (self.screen_w + POPUP_WIDTH) - POPUP_WIDTH
                self.y = self._drift_base_y + MELODIC_DRIFT_AMPLITUDE * math.sin(
                    elapsed_falling * 2 * math.pi * MELODIC_DRIFT_FREQUENCY
                    + self._drift_phase)
                if elapsed_total > self.max_lifetime:
                    return None
                if not will_play_soon and elapsed_falling > 1.0:
                    return None
                return (int(self.x), int(self.y), 0, 0, flags)

            # 以下为打击乐（pinball）的物理下落逻辑
            self.vy += GRAVITY
            self.y += self.vy

            # 到达地面
            if self.y >= self.ground_y:
                self.y = self.ground_y

                if self.mode == "pinball":
                    # V7.6：打击落地逻辑（修复地面卡死 Bug）
                    if will_play_soon:
                        active_count = 0
                        if self.manager:
                            active_count = self.manager.count_active_bouncing(
                                self.instrument, exclude=self)
                        if active_count >= MAX_BOUNCE_WINDOWS_PER_INSTRUMENT:
                            return None  # V7.6：直接销毁，不卡在地面
                        # V7.6：动态化重置位置（增大随机范围）
                        self.x = float(self.screen_w - PINBALL_BASE_X_OFFSET
                                       - random.randint(0, PINBALL_RANDOM_X))
                        self.y = float(self.screen_h - TASKBAR_HEIGHT
                                       - PINBALL_BASE_Y_OFFSET
                                       - random.randint(0, PINBALL_RANDOM_Y))
                        self.vy = random.uniform(-22, -16)
                        self.vx = random.uniform(-3, 3)
                        self.state = self.THROWN_UP
                        self.state_start = current_time
                    else:
                        return None  # V7.6：直接销毁

            return (int(self.x), int(self.y), 0, 0, flags)

        elif self.state == self.THROWN_UP:
            self.vy += GRAVITY
            self.y += self.vy
            self.x += self.vx

            if self.x < 0:
                self.x = 0
                self.vx = -self.vx * 0.8
            elif self.x > self.screen_w - POPUP_WIDTH:
                self.x = self.screen_w - POPUP_WIDTH
                self.vx = -self.vx * 0.8

            if self.vy > 0:
                self.state = self.FALLING
                self.state_start = current_time

            return (int(self.x), int(self.y), 0, 0, flags)

        elif self.state == self.TOAST_STATIC:
            elapsed = current_time - self.state_start

            # 从右侧滑入
            target_x = self.params.get("target_x",
                                        self.screen_w - TOAST_WIDTH - 20)
            if elapsed < 0.3:
                progress = elapsed / 0.3
                start_x = float(self.screen_w)
                self.x = start_x + (target_x - start_x) * progress
            else:
                self.x = float(target_x)

            self.y = float(self.toast_target_y)

            if elapsed >= TOAST_DISPLAY_TIME:
                self.state = self.TOAST_FALLING
                self.state_start = current_time
                self.vy = 0
                self.avalanche_start_time = current_time
                self.avalanche_base_x = self.x

            return (int(self.x), int(self.y), 0, 0, flags)

        elif self.state == self.TOAST_FALLING:
            # V7.5：Toast 下落 + 摇摆效果
            self.vy += GRAVITY
            self.y += self.vy

            # 倒塌摇摆：X 轴正弦波动（模拟慌乱感）
            if self.avalanche_start_time > 0:
                t_since = current_time - self.avalanche_start_time
                # 摇摆频率 3Hz，振幅 20px，随时间衰减
                sway = 20 * math.exp(-t_since * 0.5) * math.sin(2 * math.pi * 3 * t_since)
                self.x = self.avalanche_base_x + sway + self.vx * t_since

            if self.y > self.screen_h:
                return None

            return (int(self.x), int(self.y), 0, 0, flags)

        return (int(self.x), int(self.y), 0, 0, flags)

    def trigger_avalanche(self, current_time):
        """V7.5：触发倒塌（向上飘再下落 + 摇摆）"""
        if self.state == self.TOAST_STATIC:
            self.state = self.TOAST_FALLING
            self.state_start = current_time
            self.avalanche_start_time = current_time
            self.avalanche_base_x = self.x
            # 向上飘的初速度
            self.vy = random.uniform(-8, -4)
            self.vx = random.uniform(-5, 5)

    def trigger_drop(self, current_time):
        """普通下落（堆到顶部时触发）"""
        if self.state == self.TOAST_STATIC:
            self.state = self.TOAST_FALLING
            self.state_start = current_time
            self.vy = 0
            self.avalanche_start_time = current_time
            self.avalanche_base_x = self.x


# ============================================================
# 第六部分（V7.5 核心）：Win32MultiWindowManager 类
# ============================================================

class Win32MultiWindowManager:
    """
    多窗口管理器（V7.5 增强）

    V7.5 新增：
        1. 生成位置动态偏移（蛇形 + 随机偏移）
        2. count_active_bouncing() 方法
        3. Toast 随机倒塌事件
        4. 分区调整
    """

    WND_CLASS_NAME = "V76PopupWindow"

    def __init__(self, logger):
        self.logger = logger
        self.screen_w = win32api.GetSystemMetrics(0)
        self.screen_h = win32api.GetSystemMetrics(1)

        self._queue = _queue.Queue()
        self._worker_thread = None
        self._running = False

        # 全局窗口列表
        self._windows = []

        # "即将发声"集合
        self._will_play_soon = set()

        # V7.5：生成计数器（用于蛇形偏移）
        self._gen_count = {}

        # Toast 堆叠管理
        self._toast_stack = []

        global _wnd_proc_ref
        _wnd_proc_ref = _popup_wnd_proc

    def _load_icons(self):
        global _system_icons
        _system_icons = {
            "error": win32gui.LoadIcon(0, win32con.IDI_ERROR),
            "warning": win32gui.LoadIcon(0, win32con.IDI_WARNING),
            "info": win32gui.LoadIcon(0, win32con.IDI_INFORMATION),
            "application": win32gui.LoadIcon(0, win32con.IDI_APPLICATION),
        }
        self.logger.info("系统图标加载完成（4 种）")

    def _create_font(self):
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
            self.logger.warning(f"字体创建失败: {e}")
            _popup_font = None

    def _register_class(self):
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
            self.logger.warning(f"窗口类注册失败: {e}")

    # ============================================================
    # V7.5：生成位置动态偏移
    # ============================================================

    def _get_melodic_position(self, instrument):
        """
        V7.5：旋律乐器蛇形布局 + 随机偏移

        布局：5列换行
        x = base_x + (count % 5) * offset_x + random(-5, 5)
        y = base_y + (count // 5) * offset_y + random(-5, 5)
        """
        pos = MELODIC_POSITIONS.get(instrument, MELODIC_POSITIONS["大提琴"])
        count = self._gen_count.get(instrument, 0)
        self._gen_count[instrument] = count + 1

        row = count // 5
        col = count % 5
        x = pos["base_x"] + col * pos["offset_x"] + random.randint(-GEN_OFFSET_RANDOM, GEN_OFFSET_RANDOM)
        y = pos["base_y"] + row * pos["offset_y"] + random.randint(-GEN_OFFSET_RANDOM, GEN_OFFSET_RANDOM)

        x = max(10, min(x, self.screen_w - POPUP_WIDTH - 10))
        y = max(10, min(y, self.screen_h // 2))

        return x, y

    def _get_pinball_position(self, instrument):
        """
        V7.6：打击乐右下角动态位置 + 大范围随机偏移

        V7.6 改动：随机偏移范围从 ±5px 增大到 水平 0~100px / 垂直 0~150px
        视觉上散落感更强
        """
        count = self._gen_count.get(instrument, 0)
        self._gen_count[instrument] = count + 1

        row = count // 5
        col = count % 5
        base_x = self.screen_w - PINBALL_BASE_X_OFFSET
        base_y = self.screen_h - TASKBAR_HEIGHT - PINBALL_BASE_Y_OFFSET

        # V7.6：增大随机偏移范围
        x = base_x + col * PINBALL_STEP_X - random.randint(0, PINBALL_RANDOM_X)
        y = base_y + row * PINBALL_STEP_Y - random.randint(0, PINBALL_RANDOM_Y)

        x = max(10, min(x, self.screen_w - POPUP_WIDTH - 10))
        y = max(10, min(y, self.screen_h - TASKBAR_HEIGHT - POPUP_HEIGHT - 10))

        return x, y

    # ============================================================
    # V7.5：弹跳窗口计数
    # ============================================================

    def count_active_bouncing(self, instrument, exclude=None):
        """
        V7.6：返回该乐器当前处于弹跳状态的窗口数

        修复：排除 APPEARING 状态（该阶段窗口未开始下落，不应占用弹跳名额）
        只统计 FALLING 和 THROWN_UP（真正在弹跳/飞行的窗口）
        """
        count = 0
        for state in self._windows:
            if (state.instrument == instrument
                    and not state.destroyed
                    and state is not exclude
                    and state.state in (state.FALLING, state.THROWN_UP)):
                count += 1
        return count

    # ============================================================
    # V7.5：Toast 倒塌事件
    # ============================================================

    def _trigger_toast_avalanche(self):
        """
        V7.5：触发 Toast 堆叠倒塌

        所有 Toast 窗口：
        - 向上飘（vy = -8 ~ -4）
        - 左右摇摆（vx = -5 ~ 5）
        - 进入 TOAST_FALLING 状态
        """
        current_time = time.perf_counter()
        count = len(self._toast_stack)
        for state in self._toast_stack:
            state.trigger_avalanche(current_time)
        self._toast_stack.clear()
        self.logger.info(f"Toast 倒塌事件触发！({count} 个窗口下落)")

    def create_popup(self, text, icon_type, instrument, is_percussion):
        """创建弹窗（V7.5：每次新建）"""
        if not self._running:
            return

        if is_percussion:
            anim_type = PERCUSSION_ANIM_MAP.get(instrument, "toast")
            mode = "pinball" if anim_type == "pinball" else "toast"
        else:
            mode = "melodic"

        self._queue.put(("create", text, icon_type, instrument, mode))

    def update_will_play_soon(self, instruments_set):
        self._will_play_soon = instruments_set

    def start(self):
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def stop(self):
        self._running = False
        self._queue.put(None)

    def _worker_loop(self):
        """工作线程主循环（60fps）"""
        self._load_icons()
        self._create_font()
        self._register_class()
        self.logger.info("Win32MultiWindowManager 工作线程已启动 (60fps)")

        user32 = ctypes.windll.user32

        while self._running:
            frame_start = time.perf_counter()

            # 1. 处理新请求
            self._process_queue()

            # 2. 动画更新
            current_time = time.perf_counter()
            updates = []
            expired = []

            for state in self._windows:
                will_play = state.instrument in self._will_play_soon
                result = state.update(current_time, will_play)
                if result is None:
                    expired.append(state)
                else:
                    x, y, w, h, flags = result
                    updates.append((state.hwnd, x, y, w, h, flags))

            # 3. 批量更新位置
            if updates:
                self._batch_update(updates, user32)

            # 4. 销毁过期窗口
            for state in expired:
                try:
                    win32gui.DestroyWindow(state.hwnd)
                except Exception:
                    pass
                state.destroyed = True
                if state in self._windows:
                    self._windows.remove(state)
                if state in self._toast_stack:
                    self._toast_stack.remove(state)

            # 5. 消息泵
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
        for state in self._windows:
            try:
                win32gui.DestroyWindow(state.hwnd)
            except Exception:
                pass
        self._windows.clear()
        self._toast_stack.clear()
        _window_data.clear()
        self.logger.info("Win32MultiWindowManager 工作线程已停止")

    def _process_queue(self):
        """处理队列中的新请求"""
        while True:
            try:
                item = self._queue.get_nowait()
            except _queue.Empty:
                break

            if item is None:
                self._running = False
                break

            _, text, icon_type, instrument, mode = item

            # 容量检查
            if len(self._windows) >= MAX_WINDOWS:
                self._evict_oldest()

            if mode == "toast":
                self._create_toast_window(text, icon_type, instrument)
            else:
                self._create_window(text, icon_type, instrument, mode)

    def _evict_oldest(self):
        """移除最早的下落中窗口"""
        for state in self._windows[:]:
            if state.state in (state.FALLING, state.TOAST_FALLING):
                try:
                    win32gui.DestroyWindow(state.hwnd)
                except Exception:
                    pass
                state.destroyed = True
                if state in self._windows:
                    self._windows.remove(state)
                if state in self._toast_stack:
                    self._toast_stack.remove(state)
                return

    def _create_window(self, text, icon_type, instrument, mode):
        """创建旋律或打击乐窗口（V7.6：动态位置 + base_y 传递）"""
        if mode == "melodic":
            x, y = self._get_melodic_position(instrument)
            vx, vy = 0, 0
        else:  # pinball
            x, y = self._get_pinball_position(instrument)
            vx = random.uniform(-3, 3)
            vy = random.uniform(-22, -16)

        try:
            hwnd = win32gui.CreateWindowEx(
                win32con.WS_EX_TOPMOST | WS_EX_NOACTIVATE,
                self.WND_CLASS_NAME,
                "人是猫",
                win32con.WS_OVERLAPPED | win32con.WS_CAPTION | win32con.WS_SYSMENU,
                int(x), int(y), POPUP_WIDTH, POPUP_HEIGHT,
                0, 0, win32api.GetModuleHandle(None), None
            )

            icon = _system_icons.get(icon_type, _system_icons.get("info", 0))
            if icon:
                win32gui.SendMessage(hwnd, win32con.WM_SETICON, 0, icon)
                win32gui.SendMessage(hwnd, win32con.WM_SETICON, 1, icon)

            _window_data[hwnd] = {"text": text, "icon": icon, "is_toast": False}
            win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)

            state = AnimationState(
                hwnd=hwnd,
                mode=mode,
                start_time=time.perf_counter(),
                screen_w=self.screen_w,
                screen_h=self.screen_h,
                params={
                    "start_x": x, "start_y": y,
                    "vx": vx, "vy": vy,
                    "instrument": instrument,
                    "base_y": y,  # V7.6：漂移模式基准 Y
                },
                manager=self  # V7.5：传入管理器引用
            )

            self._windows.append(state)

        except Exception as e:
            self.logger.error(f"创建窗口失败: {e}")

    def _create_toast_window(self, text, icon_type, instrument):
        """V7.5：创建 Toast 堆叠窗口 + 随机倒塌检查"""
        current_time = time.perf_counter()

        # 检查堆叠是否到顶
        if len(self._toast_stack) >= TOAST_MAX_STACK:
            for toast_state in self._toast_stack:
                toast_state.trigger_drop(current_time)
            self._toast_stack.clear()
            toast_y = self.screen_h - TASKBAR_HEIGHT - TOAST_HEIGHT - 10
        else:
            num = len(self._toast_stack)
            toast_y = (self.screen_h - TASKBAR_HEIGHT - TOAST_HEIGHT - 10
                       - num * (TOAST_HEIGHT + TOAST_SPACING))

        target_x = self.screen_w - TOAST_WIDTH - 20

        try:
            hwnd = win32gui.CreateWindowEx(
                win32con.WS_EX_TOPMOST | WS_EX_NOACTIVATE,
                self.WND_CLASS_NAME,
                "人是猫",
                win32con.WS_OVERLAPPED | win32con.WS_CAPTION | win32con.WS_SYSMENU,
                self.screen_w, int(toast_y),
                TOAST_WIDTH, TOAST_HEIGHT,
                0, 0, win32api.GetModuleHandle(None), None
            )

            icon = _system_icons.get(icon_type, _system_icons.get("info", 0))
            if icon:
                win32gui.SendMessage(hwnd, win32con.WM_SETICON, 0, icon)

            _window_data[hwnd] = {
                "text": f"{instrument}\n{text}",
                "icon": icon,
                "is_toast": True,
            }

            win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)

            state = AnimationState(
                hwnd=hwnd,
                mode="toast",
                start_time=current_time,
                screen_w=self.screen_w,
                screen_h=self.screen_h,
                params={
                    "start_x": self.screen_w,
                    "start_y": toast_y,
                    "target_x": target_x,
                    "instrument": instrument,
                },
                manager=self
            )
            state.toast_target_y = toast_y

            self._windows.append(state)
            self._toast_stack.append(state)

            # V7.5：随机倒塌检查
            if (len(self._toast_stack) >= TOAST_AVALANCHE_THRESHOLD
                    and random.random() < TOAST_AVALANCHE_PROBABILITY):
                self._trigger_toast_avalanche()

        except Exception as e:
            self.logger.error(f"创建 Toast 窗口失败: {e}")

    def _batch_update(self, updates, user32):
        """DeferWindowPos 批量更新"""
        try:
            hdwp = user32.BeginDeferWindowPos(len(updates))
            if hdwp:
                for hwnd, x, y, w, h, flags in updates:
                    user32.DeferWindowPos(hdwp, int(hwnd), 0, x, y, w, h, flags)
                user32.EndDeferWindowPos(hdwp)
                return
        except Exception:
            pass

        for hwnd, x, y, w, h, flags in updates:
            try:
                user32.SetWindowPos(int(hwnd), 0, x, y, w, h, flags)
            except Exception:
                pass


# ============================================================
# 第七部分：获取可用 WAV 文件列表
# ============================================================

def get_available_wav_files():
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
# 第八部分：日志系统
# ============================================================

def setup_logger():
    logger = logging.getLogger("player_v7_6")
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
# 第九部分：WAV 频率分析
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
# 第十部分：构建事件列表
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
# 第十一部分：声音引擎（继承 v4）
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
# 第十二部分：人声播放器（继承 v3）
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
# 第十三部分：声音更换对话框（继承 v4.1）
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
# 第十四部分：音量调节面板（继承 v4）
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
# 第十五部分：播放器（V7.6）
# ============================================================

class Player:
    """播放器类（V7.6）"""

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

        self.popup_manager = Win32MultiWindowManager(logger)

        self.root = tk.Tk()
        self.root.title("人是猫 - 弹窗音乐演奏器 v7.6")
        self.root.geometry("560x680+450+500")
        self.root.minsize(500, 540)

        tk.Label(self.root, text="弹窗音乐演奏器 v7.6（Bug修复 + 大提琴正弦 + 旋律漂移）",
                font=("Microsoft YaHei", 12, "bold")).pack(pady=(10, 2))

        self.vocals_label = tk.Label(self.root, text="人声: 待加载",
                                     font=("Microsoft YaHei", 9), fg="gray")
        self.vocals_label.pack(pady=2)

        status_frame = tk.Frame(self.root)
        status_frame.pack(fill="both", expand=True, padx=15, pady=5)
        tk.Label(status_frame, text="当前正在演奏的乐器（最近 1.5 秒）",
                font=("Microsoft YaHei", 10, "bold")).pack(anchor="w")

        text_frame = tk.Frame(status_frame)
        text_frame.pack(fill="both", expand=True)
        self.status_text = tk.Text(text_frame, height=14, width=60,
                                   font=("Consolas", 9), bg="#1e1e1e", fg="#d4d4d4",
                                   insertontime=0, wrap="word")
        status_scrollbar = tk.Scrollbar(text_frame, command=self.status_text.yview)
        self.status_text.configure(yscrollcommand=status_scrollbar.set)
        self.status_text.pack(side="left", fill="both", expand=True)
        status_scrollbar.pack(side="right", fill="y")
        self.status_text.configure(state="disabled")

        progress_outer = tk.Frame(self.root, bg="#e0e0e0", height=16)
        progress_outer.pack(fill="x", padx=30, pady=2)
        self.progress_bar = tk.Frame(progress_outer, bg="#4B3FE3", width=0, height=16)
        self.progress_bar.pack(side="left", fill="y")

        self.time_label = tk.Label(self.root, text="0.0 / 0.0 秒",
                                   font=("Microsoft YaHei", 9), fg="gray")
        self.time_label.pack(pady=2)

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

    def _scan_will_play_soon(self, current_time):
        """预扫描未来 1 秒内的事件"""
        soon_set = set()
        i = self.event_index
        lookahead = current_time + LOOKAHEAD_TIME
        while i < len(self.events) and self.events[i]["start_time"] <= lookahead:
            soon_set.add(self.events[i]["instrument"])
            i += 1
        self.popup_manager.update_will_play_soon(soon_set)

    def _tick(self):
        if not self.is_playing:
            return

        current_time = time.time() - self.start_time
        self._scan_will_play_soon(current_time)

        while (self.event_index < len(self.events) and
               self.events[self.event_index]["start_time"] <= current_time):
            event = self.events[self.event_index]

            self.sound_engine.play(event)

            self.recent_events.append({
                "time": current_time,
                "instrument": event["instrument"],
                "note": event["note_name"],
                "freq": event["frequency"],
                "shift": event["pitch_shift"],
            })

            if not self.vocals_started:
                if self.vocals_player is not None and self.vocals_player.is_loaded:
                    self.vocals_player.play()
                self.vocals_started = True
                self.logger.info(f"第一个事件触发，人声已开始播放 (t={current_time:.2f}s)")

            if self.event_index < 5 or self.event_index % 100 == 0:
                self.logger.debug(f"事件 #{self.event_index}: {event['instrument']} | "
                                   f"{event['note_name']} | {event['frequency']:.1f}Hz | "
                                   f"shift={event['pitch_shift']:+.1f} | t={current_time:.2f}s")

            sound_file_name = os.path.basename(event["sound_file"])
            icon_type, _ = SOUND_WINDOW_MAP.get(sound_file_name, ("info", "消息"))

            popup_text = (f"乐器：{event['instrument']}\n"
                          f"音符：{event['note_name']}\n"
                          f"频率：{event['frequency']:.1f} Hz\n"
                          f"变调：{event['pitch_shift']:+.1f} 半音")

            self.popup_manager.create_popup(
                text=popup_text,
                icon_type=icon_type,
                instrument=event["instrument"],
                is_percussion=event["is_percussion"],
            )

            self.event_index += 1

        if self.total_time > 0:
            progress = min(current_time / self.total_time, 1.0)
            self.progress_bar.config(width=int(progress * 500))
        self.time_label.config(text=f"{current_time:.1f} / {self.total_time:.1f} 秒")

        if self.event_index >= len(self.events) and current_time > self.total_time:
            self._finish()
            return

        self.root.after(10, self._tick)

    def _update_status_display(self):
        if not self.is_playing:
            return

        current_time = time.time() - self.start_time
        self.recent_events = [e for e in self.recent_events
                              if current_time - e["time"] < STATUS_WINDOW_SECONDS]

        active_instruments = set(e["instrument"] for e in self.recent_events)

        # V7.5：统计弹跳窗口数
        bounce_count = sum(
            self.popup_manager.count_active_bouncing(inst)
            for inst in active_instruments
        )

        lines = []
        lines.append("=" * 52)
        lines.append(f"  时间: {current_time:.1f}s / {self.total_time:.1f}s")
        lines.append(f"  同时活跃乐器: {len(active_instruments)} 种")
        lines.append(f"  最近 {STATUS_WINDOW_SECONDS}s 内事件: {len(self.recent_events)} 个")
        lines.append(f"  主音量: {int(self.sound_engine.master_volume * 100)}%")
        lines.append(f"  活跃窗口: {len(self.popup_manager._windows)} 个")
        lines.append(f"  弹跳窗口: {bounce_count} 个 (上限 {MAX_BOUNCE_WINDOWS_PER_INSTRUMENT}/乐器)")
        lines.append(f"  Toast 堆叠: {len(self.popup_manager._toast_stack)} 个")
        lines.append(f"  即将发声: {', '.join(sorted(self.popup_manager._will_play_soon)) or '无'}")
        lines.append("=" * 52)

        latest_by_instrument = {}
        for e in self.recent_events:
            inst = e["instrument"]
            if inst not in latest_by_instrument or e["time"] > latest_by_instrument[inst]["time"]:
                latest_by_instrument[inst] = e

        for inst in sorted(latest_by_instrument.keys()):
            e = latest_by_instrument[inst]
            anim = PERCUSSION_ANIM_MAP.get(inst, "旋律")
            if inst == "大提琴":
                anim = "正弦"
            elif anim == "旋律":
                anim = "漂移"
            bounce = self.popup_manager.count_active_bouncing(inst)
            lines.append(f"  {inst:8s} | {e['note']:8s} | "
                         f"{e['freq']:7.1f}Hz | {anim:6s} | 弹跳:{bounce}")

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

    def _open_sound_replace(self):
        SoundReplaceDialog(self.root, self.events, self.sound_engine, self.logger,
                           self.wav_files, self.wav_path_map)

    def _open_volume_control(self):
        VolumeControlDialog(self.root, self.sound_engine, self.vocals_player, self.logger)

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
# 第十六部分：主程序入口
# ============================================================

def main():
    logger = setup_logger()
    logger.info("=" * 50)
    logger.info("  《人是猫》弹窗音乐演奏器 v7.6")
    logger.info("  Bug修复 + 大提琴正弦 + 旋律漂移 + 系统声音 + 人声")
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
