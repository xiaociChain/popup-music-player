# -*- coding: utf-8 -*-
"""
弹窗音乐演奏模板 -《人是猫》
================================================
功能：使用 Windows 系统弹窗和声音来"弹奏"音乐，录屏即可作为 MV。

使用方法：
    1. 在下方 EVENTS 列表中填写弹窗事件
    2. 运行：python popup_template.py

作者：自动生成
"""

# ================================================================
# 第一部分：导入所需库
# ================================================================
import tkinter as tk          # 创建 GUI 弹窗窗口
import threading               # 多线程（用于 MessageBox 弹窗）
import time                    # 时间控制
import json                    # JSON 文件读写
import os                      # 文件路径操作
import ctypes                  # 调用 Windows API（MessageBoxW 等）
import numpy as np             # 数组处理（音频数据转换）
import librosa                 # 音频变调处理
import pygame                  # 声音播放（支持多音同时播放）
import winsound                # Windows 系统声音播放

# ================================================================
# 第二部分：常量定义
# ================================================================

# ---- Windows API 常量 ----
WM_CLOSE = 0x0010                          # 关闭窗口的消息代码

# ---- MessageBox 图标常量 ----
MB_OK = 0x00000000                         # 仅"确定" button，无图标
MB_ICONERROR = 0x00000010                  # 错误图标（红色 X）
MB_ICONQUESTION = 0x00000020               # 问号图标
MB_ICONWARNING = 0x00000030                # 警告图标（黄色 !）
MB_ICONINFORMATION = 0x00000040             # 信息图标（蓝色 i）

# ---- Windows 系统声音目录 ----
MEDIA_DIR = r"C:\Windows\Media"            # Windows 系统声音文件所在目录

# ---- tkinter 位图图标名称映射 ----
# tkinter 内置了系统图标，可直接使用
TK_BITMAPS = {
    "error": "error",                      # 红色 X 图标
    "warning": "warning",                  # 黄色 ! 图标
    "info": "info",                        # 蓝色 i 图标
    "question": "question",                # 问号图标
    "none": None,                          # 无图标
}

# ---- MessageBox 图标常量映射 ----
MB_ICONS = {
    "error": MB_ICONERROR,
    "warning": MB_ICONWARNING,
    "info": MB_ICONINFORMATION,
    "question": MB_ICONQUESTION,
    "none": MB_OK,
}


# ================================================================
# 第三部分：声音引擎类
# ================================================================
# 功能：加载 Windows 声音 WAV 文件 -> 变调 -> 播放
# 使用 librosa 进行变调，使用 pygame.mixer 进行播放
# pygame.mixer 支持多音同时播放（复音），适合音乐演奏
# ================================================================

class SoundEngine:
    """声音引擎：加载、变调、播放 Windows 声音文件"""

    def __init__(self):
        """初始化声音引擎"""
        # 初始化 pygame 混音器
        # frequency=44100: 采样率 44100Hz（CD 音质）
        # size=-16: 16 位有符号整数（负号表示有符号）
        # channels=64: 64 个声道（支持同时播放 64 个声音）
        # buffer=512: 缓冲区大小（越小延迟越低）
        pygame.mixer.init(frequency=44100, size=-16, channels=64, buffer=512)

        # 声音缓存：避免对相同的（文件，变调值）组合重复处理
        # 键：(wav_path, pitch_shift)，值：pygame.Sound 对象
        self._sound_cache = {}

        # 音频原始数据缓存：避免重复加载同一个文件
        # 键：wav_path，值：(numpy 数组, 采样率)
        self._audio_cache = {}

    def _load_audio(self, wav_path):
        """
        加载 WAV 文件为 numpy 数组（带缓存）
        参数：
            wav_path: WAV 文件的完整路径
        返回：
            (音频数据 float32 数组, 采样率 int)
        """
        if wav_path not in self._audio_cache:
            # 使用 librosa 加载，统一采样率为 44100Hz，转为单声道
            y, sr = librosa.load(wav_path, sr=44100, mono=True)
            self._audio_cache[wav_path] = (y, sr)
        return self._audio_cache[wav_path]

    def get_sound(self, wav_path, pitch_shift=0.0):
        """
        获取变调后的声音对象（带缓存）
        参数：
            wav_path: WAV 文件路径
            pitch_shift: 变调值（单位：半音）
                        正数 = 升高音高（如 +2 升高两个半音）
                        负数 = 降低音高（如 -3 降低三个半音）
                        支持小数（如 +1.5 升高一个半半音）
                        0 = 原始音高不变
        返回：
            pygame.Sound 对象
        """
        # 缓存键：文件路径 + 变调值（保留两位小数）
        cache_key = (wav_path, round(pitch_shift, 2))

        if cache_key not in self._sound_cache:
            # ---- 1. 加载原始音频 ----
            y, sr = self._load_audio(wav_path)

            # ---- 2. 变调处理 ----
            if pitch_shift != 0:
                # 使用 librosa 的 pitch_shift 函数进行变调
                # n_steps: 半音数，正数升调，负数降调
                y = librosa.effects.pitch_shift(y, sr=sr, n_steps=pitch_shift)

            # ---- 3. 将 float32 转换为 int16 ----
            # librosa 输出的是 float32（范围 -1.0 ~ 1.0）
            # pygame 需要 int16（范围 -32768 ~ 32767）
            y_int16 = (y * 32767).astype(np.int16)

            # ---- 4. 转为立体声（双声道）----
            # pygame.mixer 初始化为双声道模式
            # 单声道数组需要复制一份变为双声道
            if len(y_int16.shape) == 1:
                y_int16 = np.column_stack([y_int16, y_int16])

            # ---- 5. 确保数组内存连续 ----
            # pygame.sndarray.make_sound 要求输入数组内存连续
            y_int16 = np.ascontiguousarray(y_int16)

            # ---- 6. 创建 pygame Sound 对象并缓存 ----
            sound = pygame.sndarray.make_sound(y_int16)
            self._sound_cache[cache_key] = sound

        return self._sound_cache[cache_key]

    def play(self, wav_path, pitch_shift=0.0, duration=None, volume=1.0):
        """
        播放变调后的声音
        参数：
            wav_path: WAV 文件路径
            pitch_shift: 变调值（半音，支持小数）
            duration: 声音持续时间（秒）
                      None = 播放完整声音
                      正数 = 播放指定秒数后停止
                      如果指定时长比原始长，会循环播放
            volume: 音量（0.0 = 静音，1.0 = 最大音量）
        """
        # 获取变调后的声音对象
        sound = self.get_sound(wav_path, pitch_shift)

        # 设置音量
        sound.set_volume(max(0.0, min(1.0, volume)))

        if duration is not None:
            # 计算原始声音时长（秒）
            y, sr = self._load_audio(wav_path)
            original_duration = len(y) / sr

            if duration > original_duration and original_duration > 0:
                # 要求时长 > 原始时长：循环播放
                # pygame 的 loops 参数表示循环次数（0=播放一次，1=循环一次=播放两次）
                loops = int(duration / original_duration)
                channel = sound.play(loops=loops)

                # 计算需要停止的精确时间
                stop_after = duration - (loops * original_duration)
                if stop_after > 0 and channel:
                    self._schedule_stop(channel, stop_after)
            else:
                # 要求时长 <= 原始时长：正常播放，到时间后停止
                channel = sound.play()
                if channel and duration > 0:
                    self._schedule_stop(channel, duration)
        else:
            # 不指定时长，播放完整声音
            sound.play()

    def _schedule_stop(self, channel, delay):
        """
        在指定延迟后停止某个声道的声音播放
        参数：
            channel: pygame.mixer.Channel 对象
            delay: 延迟时间（秒）
        """
        def stop_task():
            time.sleep(delay)
            if channel.get_busy():
                channel.stop()

        thread = threading.Thread(target=stop_task, daemon=True)
        thread.start()

    def stop_all(self):
        """停止所有正在播放的声音"""
        pygame.mixer.stop()

    def preload(self, events):
        """
        预加载所有事件中用到的声音（提前变调处理，避免播放时卡顿）
        参数：
            events: 事件列表
        """
        print("正在预加载声音文件...")

        # 收集所有不重复的（文件，变调）组合
        unique_sounds = set()
        for event in events:
            wav_path = event.get("sound_file")
            pitch = event.get("pitch_shift", 0)
            if wav_path and os.path.exists(wav_path):
                unique_sounds.add((wav_path, round(pitch, 2)))

        # 逐个处理
        for i, (wav_path, pitch) in enumerate(unique_sounds):
            file_name = os.path.basename(wav_path)
            print(f"  [{i+1}/{len(unique_sounds)}] {file_name} (变调: {pitch:+.1f} 半音)")
            try:
                self.get_sound(wav_path, pitch)
            except Exception as e:
                print(f"    警告: 加载失败 - {e}")

        print(f"预加载完成，共 {len(unique_sounds)} 个声音\n")


# ================================================================
# 第四部分：弹窗管理器类
# ================================================================
# 功能：创建、定位、自动关闭弹窗
# 支持两种弹窗模式：
#   1. "dialog"    -> tkinter 自定义弹窗（完全可控：位置、大小、内容、图标）
#   2. "messagebox" -> 真实 Windows MessageBoxW 弹窗（外观最真实）
# ================================================================

class PopupManager:
    """弹窗管理器：创建和管理所有弹窗窗口"""

    def __init__(self, root, sound_engine):
        """
        初始化弹窗管理器
        参数：
            root: tkinter 根窗口（已隐藏）
            sound_engine: 声音引擎实例
        """
        self.root = root
        self.sound_engine = sound_engine
        self.active_popups = []     # 当前活跃的弹窗列表

    def show_popup(self, event):
        """
        根据事件配置显示一个弹窗，并播放对应声音
        参数：
            event: 事件字典，包含所有弹窗参数
        """
        popup_type = event.get("popup_type", "dialog")

        # ---- 创建弹窗 ----
        if popup_type == "messagebox":
            self._show_messagebox(event)
        else:
            self._show_tkinter_dialog(event)

        # ---- 播放声音（带变调）----
        sound_file = event.get("sound_file")
        if sound_file and os.path.exists(sound_file):
            self.sound_engine.play(
                wav_path=sound_file,
                pitch_shift=event.get("pitch_shift", 0),
                duration=event.get("sound_duration"),
                volume=event.get("volume", 1.0),
            )

    # ============================================================
    # 方式一：tkinter 自定义弹窗（推荐，完全可控）
    # ============================================================
    def _show_tkinter_dialog(self, event):
        """
        使用 tkinter.Toplevel 创建自定义弹窗
        优点：位置、大小、内容、图标全部可控
        参数：
            event: 事件字典
        """
        # ---- 创建弹窗窗口 ----
        popup = tk.Toplevel(self.root)
        popup.title(event.get("title", "人是猫"))

        # ---- 设置窗口位置和大小 ----
        x = event.get("x", 100)
        y = event.get("y", 100)
        width = event.get("width", 350)
        height = event.get("height", 120)
        # 格式："宽x高+X坐标+Y坐标"
        popup.geometry(f"{width}x{height}+{x}+{y}")

        # ---- 置顶窗口（始终在最前面）----
        popup.attributes("-topmost", True)

        # ---- 设置背景色（Windows 系统对话框的灰色背景）----
        bg_color = "#f0f0f0"
        popup.configure(bg=bg_color)

        # ---- 添加图标 ----
        icon_type = event.get("icon_type", "info")
        bitmap_name = TK_BITMAPS.get(icon_type)

        if bitmap_name:
            # tkinter 内置的系统图标
            icon_label = tk.Label(popup, bitmap=bitmap_name, bg=bg_color)
            icon_label.pack(side="left", padx=(15, 10), pady=15)

        # ---- 添加内容文字 ----
        content = event.get("content", "")
        content_label = tk.Label(
            popup,
            text=content,
            bg=bg_color,
            font=("Microsoft YaHei", 10),       # 微软雅黑字体
            wraplength=width - 80,                # 文字自动换行宽度
            justify="left",                        # 左对齐
        )
        content_label.pack(side="left", expand=True, fill="both",
                           padx=(0, 10), pady=15)

        # ---- 添加"确定"按钮 ----
        ok_button = tk.Button(
            popup,
            text="确定",
            command=popup.destroy,
            font=("Microsoft YaHei", 9),
        )
        ok_button.pack(side="right", padx=(0, 15), pady=(0, 15), anchor="se")

        # ---- 记录弹窗 ----
        self.active_popups.append(popup)

        # ---- 设置自动关闭 ----
        duration = event.get("duration", 2.0)
        popup.after(int(duration * 1000), lambda: self._close_popup(popup))

        # ---- 处理手动关闭 ----
        popup.protocol("WM_DELETE_WINDOW", lambda: self._close_popup(popup))

    def _close_popup(self, popup):
        """关闭弹窗并从活跃列表中移除"""
        if popup in self.active_popups:
            self.active_popups.remove(popup)
        try:
            popup.destroy()
        except Exception:
            pass

    # ============================================================
    # 方式二：真实 Windows MessageBoxW 弹窗
    # ============================================================
    def _show_messagebox(self, event):
        """
        使用 Windows API MessageBoxW 创建真实系统弹窗
        在独立线程中运行，避免阻塞主线程
        通过 FindWindow + MoveWindow 控制位置
        通过 PostMessage(WM_CLOSE) 实现自动关闭
        参数：
            event: 事件字典
        """
        title = event.get("title", "人是猫")
        content = event.get("content", "")
        icon_type = event.get("icon_type", "info")
        icon_flag = MB_ICONS.get(icon_type, MB_ICONINFORMATION)
        x = event.get("x", 100)
        y = event.get("y", 100)
        duration = event.get("duration", 2.0)

        # ---- 在独立线程中创建 MessageBox ----
        # MessageBoxW 会阻塞当前线程直到用户点击按钮
        # 所以必须放在独立线程中
        def messagebox_thread():
            ctypes.windll.user32.MessageBoxW(0, content, title, icon_flag)

        thread = threading.Thread(target=messagebox_thread, daemon=True)
        thread.start()

        # ---- 等待窗口出现 ----
        time.sleep(0.15)

        # ---- 查找窗口并移动到指定位置 ----
        hwnd = ctypes.windll.user32.FindWindowW(None, title)
        if hwnd:
            # MoveWindow(窗口句柄, X, Y, 宽度, 高度, 是否重绘)
            ctypes.windll.user32.MoveWindow(hwnd, x, y, 400, 150, True)

            # ---- 设置定时器在指定时间后关闭窗口 ----
            def close_after():
                time.sleep(duration)
                # 发送 WM_CLOSE 消息关闭窗口（等同于点击右上角 X）
                ctypes.windll.user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)

            close_thread = threading.Thread(target=close_after, daemon=True)
            close_thread.start()


# ================================================================
# 第五部分：音乐演奏器类
# ================================================================
# 功能：按时间线调度所有弹窗事件，实现"弹窗音乐"
# ================================================================

class MusicPlayer:
    """音乐演奏器：按时间线播放弹窗事件"""

    def __init__(self, events):
        """
        初始化
        参数：
            events: 事件列表
        """
        # 按出现时间排序
        self.events = sorted(events, key=lambda e: e.get("appear_time", 0))
        self.sound_engine = SoundEngine()
        self.root = None
        self.popup_manager = None

    def run(self):
        """运行演奏"""
        # ---- 预加载所有声音 ----
        self.sound_engine.preload(self.events)

        # ---- 创建 tkinter 根窗口（隐藏）----
        self.root = tk.Tk()
        self.root.withdraw()  # 隐藏根窗口，只显示弹窗

        # ---- 创建弹窗管理器 ----
        self.popup_manager = PopupManager(self.root, self.sound_engine)

        # ---- 为每个事件安排调度 ----
        # 使用 tkinter 的 after() 方法在指定时间触发弹窗
        for event in self.events:
            appear_ms = int(event.get("appear_time", 0) * 1000)
            self.root.after(appear_ms, self.popup_manager.show_popup, event)

        # ---- 计算总时长，设置自动退出 ----
        if self.events:
            max_end = max(
                e.get("appear_time", 0) + e.get("duration", 0)
                for e in self.events
            )
            # 总时长 + 2 秒缓冲后自动退出
            self.root.after(int(max_end * 1000) + 2000, self._finish)

            print(f"开始演奏！共 {len(self.events)} 个事件")
            print(f"总时长约 {max_end:.1f} 秒")
            print("按 Ctrl+C 可提前终止\n")
        else:
            print("没有事件！")
            return

        # ---- 进入主循环 ----
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            print("\n演奏已终止")
            self._finish()

    def _finish(self):
        """结束演奏"""
        if self.sound_engine:
            self.sound_engine.stop_all()
        if self.root:
            self.root.quit()


# ================================================================
# 第六部分：用户配置区（在这里填写你的事件）
# ================================================================
#
# 【每个事件支持的字段说明】
#
#   字段名            | 类型   | 说明
#   -----------------|--------|------------------------------------------
#   title             | 字符串 | 窗口标题（默认"人是猫"）
#   content           | 字符串 | 窗口内容（填歌词或任意文字）
#   x                 | 整数   | 窗口左上角 X 坐标（屏幕像素，左上角为 0,0）
#   y                 | 整数   | 窗口左上角 Y 坐标
#   width             | 整数   | 窗口宽度（像素，默认 350）
#   height            | 整数   | 窗口高度（像素，默认 120）
#   appear_time       | 浮点数 | 出现时间（秒，从程序启动开始计算）
#   duration          | 浮点数 | 窗口持续时间（秒，到时间自动关闭）
#   icon_type         | 字符串 | 图标类型：
#                               "error"    -> 红色 X 错误图标
#                               "warning"  -> 黄色 ! 警告图标
#                               "info"     -> 蓝色 i 信息图标
#                               "question" -> 问号图标
#                               "none"     -> 无图标
#   popup_type        | 字符串 | 弹窗类型：
#                               "dialog"     -> tkinter 自定义弹窗（推荐，完全可控）
#                               "messagebox" -> 真实 Windows 系统弹窗
#   sound_file        | 字符串 | Windows 声音文件路径
#                               （如 r"C:\Windows\Media\Windows Error.wav"）
#   pitch_shift       | 浮点数 | 音高调整（半音数）：
#                               正数 = 升高（如 +2 = 升高一个全音）
#                               负数 = 降低（如 -3 = 降低一个半三度）
#                               0 = 原始音高
#                               支持小数（如 +1.5）
#   sound_duration    | 浮点数 | 声音持续时间（秒）
#                               None = 播放完整声音
#   volume            | 浮点数 | 音量（0.0 = 静音，1.0 = 最大，默认 1.0）

EVENTS = [
    # ---- 示例事件 1：错误弹窗 ----
    {
        "title": "人是猫",
        "content": "这里填第一句歌词",
        "x": 200,
        "y": 200,
        "width": 350,
        "height": 120,
        "appear_time": 0.0,
        "duration": 2.0,
        "icon_type": "error",
        "popup_type": "dialog",
        "sound_file": r"C:\Windows\Media\Windows Critical Stop.wav",
        "pitch_shift": 0,
        "sound_duration": 1.0,
        "volume": 1.0,
    },
    # ---- 示例事件 2：警告弹窗（变调 +2 半音）----
    {
        "title": "人是猫",
        "content": "这里填第二句歌词",
        "x": 600,
        "y": 300,
        "width": 350,
        "height": 120,
        "appear_time": 2.0,
        "duration": 2.0,
        "icon_type": "warning",
        "popup_type": "dialog",
        "sound_file": r"C:\Windows\Media\Windows Exclamation.wav",
        "pitch_shift": 2.0,
        "sound_duration": 1.0,
        "volume": 0.8,
    },
    # ---- 示例事件 3：信息弹窗（变调 -3 半音）----
    {
        "title": "人是猫",
        "content": "这里填第三句歌词",
        "x": 100,
        "y": 500,
        "width": 350,
        "height": 120,
        "appear_time": 4.0,
        "duration": 2.0,
        "icon_type": "info",
        "popup_type": "dialog",
        "sound_file": r"C:\Windows\Media\Windows Background.wav",
        "pitch_shift": -3.0,
        "sound_duration": 1.5,
        "volume": 1.0,
    },
    # ---- 示例事件 4：真实 Windows 弹窗 ----
    {
        "title": "人是猫",
        "content": "这是真实 Windows 系统弹窗",
        "x": 400,
        "y": 100,
        "appear_time": 6.0,
        "duration": 2.0,
        "icon_type": "question",
        "popup_type": "messagebox",
        "sound_file": r"C:\Windows\Media\Windows Notify.wav",
        "pitch_shift": 5.0,
        "sound_duration": 1.0,
        "volume": 1.0,
    },
    # ---- 在这里继续添加你的事件 ----
    # 可以复制上面的模板，修改各字段值即可
]


# ================================================================
# 第七部分：辅助函数
# ================================================================

def save_events_to_json(events, json_path):
    """
    将事件列表保存到 JSON 文件（方便编辑和复用）
    参数：
        events: 事件列表
        json_path: JSON 文件保存路径
    """
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False, indent=2)
    print(f"事件已保存到: {json_path}")


def load_events_from_json(json_path):
    """
    从 JSON 文件加载事件列表
    参数：
        json_path: JSON 文件路径
    返回：
        事件列表
    """
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


def import_from_midi_analysis(midi_json_path, output_path=None):
    """
    从 MIDI 分析结果自动生成弹窗事件框架
    生成的框架包含每个音符的时间信息，用户只需填写：
      - content（歌词）
      - sound_file（声音映射）
      - x, y（位置）
      - pitch_shift（变调值）

    参数：
        midi_json_path: MIDI 分析 JSON 文件路径
        output_path: 输出 JSON 文件路径（可选，不填则只返回列表）
    返回：
        生成的事件列表
    """
    with open(midi_json_path, "r", encoding="utf-8") as f:
        midi_data = json.load(f)

    events = []
    event_id = 0

    for track in midi_data.get("tracks", []):
        instrument_name = track.get("instrument_name", "Unknown")
        is_percussion = track.get("is_percussion", False)

        for note in track.get("notes", []):
            event = {
                # ---- 用户需要填写的字段 ----
                "id": event_id,
                "title": "人是猫",
                "content": "",           # 【待填】歌词
                "x": 100,                # 【待填】窗口 X 坐标
                "y": 100,                # 【待填】窗口 Y 坐标
                "sound_file": "",        # 【待填】声音文件路径
                "pitch_shift": 0,        # 【待填】变调值

                # ---- 自动生成的字段 ----
                "width": 350,
                "height": 120,
                "appear_time": note["start_time_sec"],
                "duration": max(note["duration_sec"], 0.3),
                "icon_type": "info",
                "popup_type": "dialog",
                "sound_duration": note["duration_sec"],
                "volume": min(note["velocity"] / 127.0, 1.0),

                # ---- MIDI 原始信息（供参考，下划线开头表示不使用）----
                "_midi_note": note["midi_note"],
                "_note_name": note["note_name"],
                "_frequency_hz": note["frequency_hz"],
                "_instrument": instrument_name,
                "_is_percussion": is_percussion,
                "_percussion_name": note.get("percussion_name"),
            }
            events.append(event)
            event_id += 1

    # 按时间排序
    events.sort(key=lambda e: e["appear_time"])

    # 保存到文件
    if output_path:
        save_events_to_json(events, output_path)

    return events


# ================================================================
# 第八部分：主程序入口
# ================================================================

def main():
    """主程序入口"""
    print("=" * 60)
    print("  弹窗音乐演奏模板 -《人是猫》")
    print("=" * 60)
    print()

    # 使用上方定义的 EVENTS 列表
    events = EVENTS

    if len(events) == 0:
        print("错误：没有事件！请在 EVENTS 列表中填写弹窗事件。")
        print("提示：可以使用 import_from_midi_analysis() 从 MIDI 分析结果自动生成框架。")
        return

    # 创建并运行音乐演奏器
    player = MusicPlayer(events)
    player.run()

    print("\n演奏结束！")


# ================================================================
# 脚本直接运行时执行 main()
# ================================================================
if __name__ == "__main__":
    main()
