# -*- coding: utf-8 -*-
"""
弹窗音乐演奏器 v7.4 — 多窗口堆叠 + 物理反弹 + 自定义 Toast
=====================================================
功能：用 Windows 原生窗口 + 系统声音 + 人声演奏《人是猫》
日期：2026-08-15

v7.4 相比 v7.3 的改动：
    1. 取消窗口复用，改为每次创建新窗口（带容量限制 MAX_WINDOWS=50）
       旋律乐器连续发声时，多个窗口依次出现，向下堆叠
       不再是每种乐器只有1个窗口

    2. 旋律乐器：物理反弹而非瞬移
       窗口碰到任务栏时 vy = -vy * 0.7（反弹，保留70%能量）
       不再瞬移回原位，而是在任务栏上反复弹跳
       乐器停止发声时，所有该乐器的窗口一起下落消失

    3. 打击乐器（pinball）：每次从右下角创建新窗口
       修复 V7.3 "左脚踩右脚"飞出屏幕的 bug
       落地时如果即将发声 → 重置位置到右下角 + 新初速度
       落地时如果不即将发声 → 销毁

    4. Toast 组：放弃 win10toast，改用自定义堆叠窗口
       模拟系统通知样式（深色背景 + 白色文字）
       从右下角向上堆叠（像病毒一样堆起来）
       堆到屏幕顶部时，全部下落消失，然后重新开始堆叠

    5. "即将发声"预扫描保留（V7.3 逻辑不变）

v7.3 继承：
    pywin32 原生窗口 + DeferWindowPos 批量更新 + 系统图标 + 声音更换 + 音量调节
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
LOG_PATH = r"F:\tranffg\player_v7_4.log"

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

# V7.4 动画参数
TARGET_FPS = 60
FRAME_TIME = 1.0 / TARGET_FPS

# V7.4 物理常量
GRAVITY = 0.6
TASKBAR_HEIGHT = 48
DISPLAY_TIME = 0.4           # 旋律乐器固定显示时间（缩短，让窗口更快开始下落）
LOOKAHEAD_TIME = 1.0          # "即将发声"预扫描窗口
BOUNCE_DAMPING = 0.7         # 反弹能量保留系数

# V7.4 窗口容量
MAX_WINDOWS = 50              # 最大同时活跃窗口数

# V7.4 Toast 堆叠参数
TOAST_WIDTH = 280
TOAST_HEIGHT = 70
TOAST_SPACING = 5             # 堆叠间距
TOAST_MAX_STACK = 8           # 最大堆叠数量（到顶后全部掉落）
TOAST_DISPLAY_TIME = 2.0      # Toast 显示时间（秒）

# 旋律乐器起始位置（分区内偏移递增）
MELODIC_POSITIONS = {
    "大提琴":     {"base_x": 20,  "base_y": 20,  "offset_x": 50, "offset_y": 0},
    "陶笛":       {"base_x": 660, "base_y": 20,  "offset_x": 50, "offset_y": 0},
    "音栓风琴":   {"base_x": 660, "base_y": 160, "offset_x": 50, "offset_y": 0},
    "音乐盒":     {"base_x": 1300, "base_y": 20, "offset_x": 50, "offset_y": 0},
}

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

# V7.4：打击乐组 → 动画类型
# pinball = 从右下角扔出（低音鼓、军鼓组、牛铃）
# toast = 自定义堆叠窗口（其余打击乐）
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
    """
    原生弹窗窗口过程（V7.4 增加 Toast 深色背景）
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
# 第五部分（V7.4 核心）：AnimationState 类
# ============================================================

class AnimationState:
    """
    每个窗口的动画状态（V7.4 重写）

    V7.4 核心改变：
        - 不再瞬移，改为物理反弹
        - 每次事件创建新窗口（不复用）
        - 每个窗口独立生存

    三种模式：
        melodic（旋律乐器）：
            APPEARING → 固定位置显示 0.4s → FALLING → 碰到任务栏
            → will_play_soon ? 物理反弹(vy=-vy*0.7) : 继续掉落销毁

        pinball（打击乐器）：
            THROWN_UP → 向上飞 → 下落(FALLING) → 碰到任务栏
            → will_play_soon ? 重置到右下角重新扔 : 销毁

        toast（Toast 堆叠）：
            TOAST_STATIC → 显示 2s → TOAST_FALLING → 销毁
            或：堆到顶部时全部进入 TOAST_FALLING
    """

    # 状态常量
    APPEARING = "appearing"
    FALLING = "falling"
    THROWN_UP = "thrown_up"
    TOAST_STATIC = "toast_static"
    TOAST_FALLING = "toast_falling"

    def __init__(self, hwnd, mode, start_time, screen_w, screen_h, params):
        self.hwnd = hwnd
        self.mode = mode
        self.start_time = start_time
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.params = params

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

        # 地面 Y 坐标
        if mode == "toast":
            self.ground_y = screen_h  # Toast 不受任务栏限制
        else:
            self.ground_y = screen_h - TASKBAR_HEIGHT - POPUP_HEIGHT

        # Toast 参数
        self.toast_target_y = params.get("toast_target_y", 0)
        self.toast_width = TOAST_WIDTH
        self.toast_height = TOAST_HEIGHT

        # 标记是否已销毁
        self.destroyed = False

    def update(self, current_time, will_play_soon):
        """
        更新动画状态（每帧调用）

        返回：
            (x, y, w, h, flags) — 新位置和 SWP 标志
            None — 窗口应销毁
        """
        if self.destroyed:
            return None

        if self.state == self.APPEARING:
            # 旋律：固定位置显示
            elapsed = current_time - self.state_start
            if elapsed >= DISPLAY_TIME:
                self.state = self.FALLING
                self.state_start = current_time
                self.vy = 0
            return (int(self.x), int(self.y), 0, 0,
                    SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE)

        elif self.state == self.FALLING:
            # 自由落体
            self.vy += GRAVITY
            self.y += self.vy

            # 到达地面
            if self.y >= self.ground_y:
                self.y = self.ground_y

                if self.mode == "melodic":
                    # 旋律：物理反弹（不瞬移）
                    if will_play_soon:
                        # 反弹，保留部分能量
                        self.vy = -abs(self.vy) * BOUNCE_DAMPING
                        # 防止反弹太低（最低速度）
                        if abs(self.vy) < 3:
                            self.vy = -5
                    else:
                        # 不再发声，让窗口从地面滑落
                        self.y = self.ground_y + 5
                        self.vy = 2
                        # 继续下落出屏幕
                        if self.y > self.screen_h:
                            return None

                elif self.mode == "pinball":
                    # 打击：落地时检查
                    if will_play_soon:
                        # 重置位置到右下角 + 新初速度（修复 V7.3 bug）
                        self.x = float(self.screen_w - POPUP_WIDTH - 30
                                       - random.randint(0, 30))
                        self.y = float(self.screen_h - TASKBAR_HEIGHT
                                       - POPUP_HEIGHT - 10)
                        self.vy = random.uniform(-22, -16)
                        self.vx = random.uniform(-3, 3)
                        self.state = self.THROWN_UP
                        self.state_start = current_time
                    else:
                        return None

            return (int(self.x), int(self.y), 0, 0,
                    SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE)

        elif self.state == self.THROWN_UP:
            # 打击：向上飞（受重力减速）
            self.vy += GRAVITY
            self.y += self.vy
            self.x += self.vx

            # 水平边界
            if self.x < 0:
                self.x = 0
                self.vx = -self.vx * 0.8
            elif self.x > self.screen_w - POPUP_WIDTH:
                self.x = self.screen_w - POPUP_WIDTH
                self.vx = -self.vx * 0.8

            # 开始下落时切换状态
            if self.vy > 0:
                self.state = self.FALLING
                self.state_start = current_time

            return (int(self.x), int(self.y), 0, 0,
                    SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE)

        elif self.state == self.TOAST_STATIC:
            # Toast：静态显示，到位后等待
            elapsed = current_time - self.state_start

            # 从右侧滑入
            if elapsed < 0.3:
                progress = elapsed / 0.3
                start_x = float(self.screen_w)
                self.x = start_x + (self.params.get("target_x",
                              self.screen_w - TOAST_WIDTH - 20) - start_x) * progress
            else:
                self.x = float(self.params.get("target_x",
                              self.screen_w - TOAST_WIDTH - 20))

            self.y = float(self.toast_target_y)

            # 显示时间到 → 下落
            if elapsed >= TOAST_DISPLAY_TIME:
                self.state = self.TOAST_FALLING
                self.state_start = current_time
                self.vy = 0

            return (int(self.x), int(self.y), 0, 0,
                    SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE)

        elif self.state == self.TOAST_FALLING:
            # Toast：下落消失
            self.vy += GRAVITY
            self.y += self.vy

            if self.y > self.screen_h:
                return None

            return (int(self.x), int(self.y), 0, 0,
                    SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE)

        return (int(self.x), int(self.y), 0, 0,
                SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE)

    def trigger_drop(self, current_time):
        """强制进入下落状态（用于 Toast 堆到顶部时全部掉落）"""
        if self.state == self.TOAST_STATIC:
            self.state = self.TOAST_FALLING
            self.state_start = current_time
            self.vy = 0


# ============================================================
# 第六部分（V7.4 核心）：Win32MultiWindowManager 类
# ============================================================

class Win32MultiWindowManager:
    """
    多窗口管理器（V7.4 新增，替代 V7.3 的 Win32ReuseManager）

    V7.4 核心改变：
        1. 不再按乐器复用窗口，每次事件创建新窗口
        2. 维护全局窗口列表 _windows（list）
        3. 旋律乐器：物理反弹（不瞬移）
        4. 打击乐器：从右下角创建新窗口，落地时重置位置
        5. Toast：自定义堆叠窗口（不用 win10toast）
    """

    WND_CLASS_NAME = "V74PopupWindow"
    TOAST_CLASS_NAME = "V74ToastWindow"

    def __init__(self, logger):
        self.logger = logger
        self.screen_w = win32api.GetSystemMetrics(0)
        self.screen_h = win32api.GetSystemMetrics(1)

        self._queue = _queue.Queue()
        self._worker_thread = None
        self._running = False

        # V7.4：全局窗口列表（所有活跃窗口）
        self._windows = []

        # "即将发声"乐器集合
        self._will_play_soon = set()

        # V7.4：旋律乐器调用计数（用于偏移递增）
        self._melodic_call_count = {}

        # V7.4：Toast 堆叠管理
        self._toast_stack = []        # 当前堆叠中的 Toast 窗口列表
        self._toast_class_registered = False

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
        """注册弹窗窗口类"""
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

    def _get_melodic_position(self, instrument):
        """计算旋律乐器的出现位置（偏移递增）"""
        pos = MELODIC_POSITIONS.get(instrument, MELODIC_POSITIONS["大提琴"])
        count = self._melodic_call_count.get(instrument, 0)
        self._melodic_call_count[instrument] = count + 1

        # 水平偏移递增，每5个换行（下移一行）
        row = count // 5
        col = count % 5
        x = pos["base_x"] + col * pos["offset_x"]
        y = pos["base_y"] + row * 30  # 每行下移 30px

        # 确保不超出屏幕
        x = min(x, self.screen_w - POPUP_WIDTH - 20)
        y = min(y, self.screen_h // 3)

        return x, y

    def create_popup(self, text, icon_type, instrument, is_percussion):
        """
        V7.4：每次创建新窗口（不复用）

        参数：
            text: 窗口内容
            icon_type: 图标类型
            instrument: 乐器名
            is_percussion: 是否打击乐
        """
        if not self._running:
            return

        if is_percussion:
            anim_type = PERCUSSION_ANIM_MAP.get(instrument, "toast")
            mode = "pinball" if anim_type == "pinball" else "toast"
        else:
            mode = "melodic"

        self._queue.put(("create", text, icon_type, instrument, mode))

    def update_will_play_soon(self, instruments_set):
        """更新"即将发声"集合"""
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

            # V7.4：容量检查
            if len(self._windows) >= MAX_WINDOWS:
                # 移除最早的已过显示期的窗口
                self._evict_oldest()

            if mode == "toast":
                self._create_toast_window(text, icon_type, instrument)
            else:
                self._create_window(text, icon_type, instrument, mode)

    def _evict_oldest(self):
        """移除最早的窗口（容量管理）"""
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
        """创建旋律或打击乐窗口"""

        if mode == "melodic":
            x, y = self._get_melodic_position(instrument)
            vx, vy = 0, 0
        else:  # pinball
            x = self.screen_w - POPUP_WIDTH - 30 - random.randint(0, 30)
            y = self.screen_h - TASKBAR_HEIGHT - POPUP_HEIGHT - 10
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
                    "start_x": x,
                    "start_y": y,
                    "vx": vx,
                    "vy": vy,
                    "instrument": instrument,
                }
            )

            self._windows.append(state)

        except Exception as e:
            self.logger.error(f"创建窗口失败: {e}")

    def _create_toast_window(self, text, icon_type, instrument):
        """
        V7.4：创建自定义 Toast 堆叠窗口

        逻辑：
            1. 检查当前堆叠数量
            2. 如果堆到顶部 → 全部下落，清空堆叠
            3. 计算新 Toast 的 Y 位置（向上堆叠）
            4. 创建深色背景窗口
        """
        current_time = time.perf_counter()

        # 检查堆叠是否到顶
        if len(self._toast_stack) >= TOAST_MAX_STACK:
            # 全部下落
            for toast_state in self._toast_stack:
                toast_state.trigger_drop(current_time)
            self._toast_stack.clear()
            # 新 Toast 重新从底部开始
            toast_y = self.screen_h - TASKBAR_HEIGHT - TOAST_HEIGHT - 10
        else:
            # 计算堆叠位置（向上堆叠）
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
                self.screen_w,  # 从屏幕右侧外开始
                int(toast_y),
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
                }
            )
            state.toast_target_y = toast_y

            self._windows.append(state)
            self._toast_stack.append(state)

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
    logger = logging.getLogger("player_v7_4")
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
# 第十五部分：播放器（V7.4）
# ============================================================

class Player:
    """
    播放器类（V7.4）

    V7.4 改动：
        1. 用 Win32MultiWindowManager 替代 Win32ReuseManager
        2. 每次事件创建新窗口（不复用）
        3. 预扫描保留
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

        self.popup_manager = Win32MultiWindowManager(logger)

        self.root = tk.Tk()
        self.root.title("人是猫 - 弹窗音乐演奏器 v7.4")
        self.root.geometry("560x650+450+500")
        self.root.minsize(500, 520)

        tk.Label(self.root, text="弹窗音乐演奏器 v7.4（多窗口堆叠 + 物理反弹）",
                font=("Microsoft YaHei", 13, "bold")).pack(pady=(10, 2))

        self.vocals_label = tk.Label(self.root, text="人声: 待加载",
                                     font=("Microsoft YaHei", 9), fg="gray")
        self.vocals_label.pack(pady=2)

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

        lines = []
        lines.append("=" * 52)
        lines.append(f"  时间: {current_time:.1f}s / {self.total_time:.1f}s")
        lines.append(f"  同时活跃乐器: {len(active_instruments)} 种")
        lines.append(f"  最近 {STATUS_WINDOW_SECONDS}s 内事件: {len(self.recent_events)} 个")
        lines.append(f"  主音量: {int(self.sound_engine.master_volume * 100)}%")
        lines.append(f"  活跃窗口: {len(self.popup_manager._windows)} 个")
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
    logger.info("  《人是猫》弹窗音乐演奏器 v7.4")
    logger.info("  多窗口堆叠 + 物理反弹 + 自定义 Toast + 系统声音 + 人声")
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
