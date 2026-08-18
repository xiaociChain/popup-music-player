# -*- coding: utf-8 -*-
"""
弹窗音乐演奏器 v2
==================
功能：用 Windows 系统声音"弹奏"《人是猫》的伴奏 + 同时播放人声
日期：2026-08-15

v2 相比 v1 的改进：
    1. 多乐器状态显示：状态窗口实时显示当前 1.5 秒内所有正在演奏的乐器
    2. 日志系统：所有运行信息写入日志文件，便于排查问题
    3. 人声播放：伴奏播放的同时播放人声 FLAC 文件
    4. 警告抑制：屏蔽 librosa/numba 的无害警告输出
"""

# ============================================================
# 第一部分：导入库 + 警告抑制
# ============================================================

# 导入标准库
import tkinter as tk        # GUI 界面和弹窗窗口
import pygame               # 声音播放引擎（支持多声道同时播放）
import numpy as np          # 数组运算（用于音频数据处理）
import json                 # 读写 JSON 文件（读取 MIDI 分析结果）
import os                   # 文件路径操作
import math                 # 数学运算（对数计算，用于频率转 MIDI 音高）
import time                 # 时间计算（用于播放进度追踪）
import random               # 随机数（用于弹窗位置的微小偏移）
import logging              # 日志系统
import warnings             # 警告控制
import sys                  # 系统操作（用于错误输出）

# 导入第三方库
import librosa              # 音频分析库（用于 WAV 频率分析和升降调）

# 抑制 librosa 和 numba 的无害警告
# FutureWarning: hop_length/n_fft 参数弃用警告
# RuntimeWarning: numba 内部类型转换警告
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

# ============================================================
# 第二部分：配置常量
# ============================================================

# Windows 系统声音文件所在目录
MEDIA_DIR = r"C:\Windows\Media"

# MIDI 分析结果 JSON 文件路径
MIDI_JSON_PATH = r"F:\tranffg\midi_analysis.json"

# 人声 FLAC 文件路径
VOCALS_PATH = r"F:\临时2\fuak\new\人是猫 - 张卡斯、洛天依_vocals.flac"

# 日志文件路径
LOG_PATH = r"F:\tranffg\player_v2.log"

# 人声音量（0.0 ~ 1.0）
VOCALS_VOLUME = 0.7

# 状态窗口显示最近多少秒内的事件
STATUS_WINDOW_SECONDS = 1.5

# 状态窗口刷新间隔（毫秒）
STATUS_REFRESH_MS = 200

# ============================================================
# 第三部分：乐器 → Windows 声音映射表
# ============================================================

# --- 旋律乐器映射 ---
# 格式：MIDI 乐器英文名关键词 → (WAV 文件名, 中文显示名)
MELODIC_MAP = {
    "Cello":           ("Windows Balloon.wav",  "大提琴"),
    "Ocarina":         ("Windows Notify.wav",   "陶笛"),
    "Music Box":       ("chimes.wav",           "音乐盒"),
    "Drawbar Organ":   ("chord.wav",            "音栓风琴"),
}

# --- 打击乐映射 ---
# 格式：MIDI 音符编号 → (WAV 文件名, 中文显示名)
PERCUSSION_MAP = {
    # 第 1 组：低音鼓
    35: ("Windows Default.wav",       "低音鼓"),
    36: ("Windows Default.wav",       "低音鼓"),
    # 第 2 组：军鼓
    38: ("Windows Critical Stop.wav", "军鼓"),
    40: ("Windows Critical Stop.wav", "电子军鼓"),
    # 第 3 组：边击 + 拍手 + 踩镲
    37: ("Windows Exclamation.wav",   "边击"),
    39: ("Windows Exclamation.wav",   "拍手"),
    42: ("Windows Exclamation.wav",   "踩镲"),
    # 第 4 组：高音地嗵
    43: ("Windows Battery Low.wav",   "高音地嗵"),
    # 第 5 组：牛铃
    56: ("Windows Ding.wav",          "牛铃"),
    # 第 6 组：镲片组
    51: ("Windows Error.wav",         "打点镲1"),
    53: ("Windows Error.wav",         "铃铛"),
    54: ("Windows Error.wav",         "铃鼓"),
    55: ("Windows Error.wav",         "飞溅镲"),
    57: ("Windows Error.wav",         "击碎镲2"),
    # 第 7 组：击木
    75: ("Windows Hardware Fail.wav", "击木"),
    # 第 8 组：三角铁 + 沙锤 + 未知
    27: ("Windows Pop-up Blocked.wav","未知打击乐"),
    80: ("Windows Pop-up Blocked.wav","闷音三角铁"),
    81: ("Windows Pop-up Blocked.wav","开音三角铁"),
    82: ("Windows Pop-up Blocked.wav","沙锤"),
}

# --- 弹窗在屏幕上的基准位置 ---
# 格式：乐器中文名 → (x 坐标, y 坐标)
POPUP_POSITIONS = {
    "大提琴":     (50,   50),
    "陶笛":       (50,   450),
    "音乐盒":     (800,  50),
    "音栓风琴":   (800,  450),
    "打击乐":     (400,  250),
}

# --- 弹窗窗口池大小 ---
MAX_POPUPS = 8


# ============================================================
# 第四部分：日志系统设置
# ============================================================

def setup_logger():
    """
    设置日志系统

    思路：
        1. 创建一个 logger 对象
        2. 同时输出到文件和控制台
        3. 文件记录所有级别（DEBUG 及以上）
        4. 控制台只显示 INFO 及以上
        5. 格式：时间 [级别] 消息

    返回：
        配置好的 logger 对象
    """
    # 创建 logger
    logger = logging.getLogger("player_v2")
    logger.setLevel(logging.DEBUG)

    # 清除已有的 handler（避免重复添加）
    logger.handlers.clear()

    # 文件 handler：记录所有级别
    file_handler = logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s",
                           datefmt="%H:%M:%S")
    )
    logger.addHandler(file_handler)

    # 控制台 handler：只显示 INFO 及以上
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s",
                           datefmt="%H:%M:%S")
    )
    logger.addHandler(console_handler)

    return logger


# ============================================================
# 第五部分：WAV 文件频率分析
# ============================================================

# 模块级缓存字典，避免重复分析同一个 WAV 文件
_wav_freq_cache = {}


def analyze_wav_frequency(wav_path, logger):
    """
    分析 WAV 文件的主要频率成分，返回基频（Hz）

    思路：
        1. 用 librosa 加载 WAV 文件（单声道，44100Hz）
        2. 对音频数据做 FFT，得到频谱
        3. 找到 50Hz 以上能量最大的频率（即基频）
        4. 缓存结果避免重复计算

    参数：
        wav_path: WAV 文件路径
        logger: 日志对象
    返回：
        基频频率（Hz）
    """
    # 检查缓存
    if wav_path in _wav_freq_cache:
        return _wav_freq_cache[wav_path]

    try:
        # 加载 WAV 文件
        y, sr = librosa.load(wav_path, sr=44100, mono=True)
        N = len(y)

        if N == 0:
            logger.warning(f"WAV 文件为空: {wav_path}")
            result = 440.0
            _wav_freq_cache[wav_path] = result
            return result

        # FFT 变换
        fft_result = np.fft.rfft(y)
        freqs = np.fft.rfftfreq(N, d=1.0 / sr)
        magnitude = np.abs(fft_result)

        # 忽略 50Hz 以下
        min_freq_idx = np.searchsorted(freqs, 50)
        if min_freq_idx >= len(magnitude):
            result = 440.0
            _wav_freq_cache[wav_path] = result
            return result

        # 找到能量最大的频率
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
    """
    将频率（Hz）转换为 MIDI 音符编号

    公式：MIDI = 69 + 12 * log2(freq / 440)
    """
    if freq <= 0:
        return 69.0
    return 69.0 + 12.0 * math.log2(freq / 440.0)


# ============================================================
# 第六部分：从 MIDI 分析 JSON 构建事件列表
# ============================================================

def build_events(midi_json_path, logger):
    """
    读取 MIDI 分析 JSON，构建演奏事件列表

    思路：
        1. 读取 JSON
        2. 打击乐：按 MIDI 编号查 PERCUSSION_MAP，pitch_shift=0
        3. 旋律乐：按乐器名查 MELODIC_MAP，计算 pitch_shift
        4. 记录极端变调到日志（不输出到控制台）
        5. 按时间排序

    参数：
        midi_json_path: MIDI JSON 路径
        logger: 日志对象
    返回：
        事件列表
    """
    with open(midi_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    events = []
    extreme_shift_count = 0  # 极端变调计数

    logger.info("开始分析 WAV 文件基频...")

    for track in data.get("tracks", []):

        # --- 打击乐 ---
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

        # --- 旋律乐器 ---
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

            # 分析 WAV 基频
            wav_base_freq = analyze_wav_frequency(wav_path, logger)
            wav_base_midi = freq_to_midi(wav_base_freq)

            logger.info(f"{display_name} ({sound_file}): 基频={wav_base_freq:.1f}Hz, MIDI={wav_base_midi:.1f}")

            for note in track["notes"]:
                note_midi = note["midi_note"]
                pitch_shift = note_midi - wav_base_midi

                # 记录极端变调到日志（不在控制台刷屏）
                if abs(pitch_shift) > 24:
                    extreme_shift_count += 1
                    logger.debug(f"极端变调: {display_name} {note.get('note_name', '?')} "
                                 f"pitch_shift={pitch_shift:.1f}")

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

    # 日志记录统计信息
    logger.info(f"事件总数: {len(events)}")
    logger.info(f"极端变调(>24半音)数量: {extreme_shift_count}")
    if events:
        logger.info(f"总时长: {events[-1]['start_time']:.1f} 秒")

    # 按乐器统计
    inst_stats = {}
    for e in events:
        inst = e["instrument"]
        inst_stats[inst] = inst_stats.get(inst, 0) + 1
    for inst, count in sorted(inst_stats.items(), key=lambda x: -x[1]):
        logger.info(f"  {inst}: {count} 个音符")

    return events


# ============================================================
# 第七部分：声音引擎
# ============================================================

class SoundEngine:
    """
    声音引擎类

    职责：
        1. 加载 WAV 文件并用 librosa 进行升降调
        2. 将处理后的音频转为 pygame Sound 对象
        3. 预加载所有唯一 (WAV文件, 升降调) 组合
        4. 播放声音（支持多音同时）
    """

    def __init__(self, logger):
        """
        初始化声音引擎

        参数：
            logger: 日志对象
        """
        self.logger = logger

        # 初始化 pygame 混音器
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(64)

        # 预加载缓存：{(wav_path, pitch_shift) → pygame.Sound}
        self._sound_cache = {}

        # 原始音频缓存：{wav_path → (numpy数组, 采样率)}
        self._audio_cache = {}

        self.logger.info("声音引擎初始化完成 (64 声道)")

    def _load_audio(self, wav_path):
        """加载 WAV 原始音频数据（带缓存）"""
        if wav_path in self._audio_cache:
            return self._audio_cache[wav_path]

        y, sr = librosa.load(wav_path, sr=44100, mono=True)
        self._audio_cache[wav_path] = (y, sr)
        return y, sr

    def _get_sound(self, wav_path, pitch_shift):
        """
        获取指定 WAV 文件在指定升降调后的 Sound 对象

        思路：
            1. 检查缓存
            2. 加载原始音频
            3. librosa.effects.pitch_shift 升降调
            4. 单声道转立体声
            5. 转 int16 格式
            6. 创建 pygame.Sound 对象
        """
        # 四舍五入到 1 位小数作为缓存键
        pitch_key = round(pitch_shift, 1)
        cache_key = (wav_path, pitch_key)

        if cache_key in self._sound_cache:
            return self._sound_cache[cache_key]

        # 加载原始音频
        y, sr = self._load_audio(wav_path)

        # 升降调处理
        if abs(pitch_shift) < 0.05:
            y_shifted = y
        else:
            y_shifted = librosa.effects.pitch_shift(y, sr=sr, n_steps=pitch_shift)

        # 单声道转立体声
        y_stereo = np.column_stack((y_shifted, y_shifted))

        # 转 int16
        y_int16 = (y_stereo * 32767).astype(np.int16)
        y_int16 = np.ascontiguousarray(y_int16)

        # 创建 Sound 对象
        sound = pygame.sndarray.make_sound(y_int16)

        # 存入缓存
        self._sound_cache[cache_key] = sound
        return sound

    def preload(self, events):
        """预加载所有事件需要的 Sound 对象"""
        # 收集所有唯一的 (文件路径, 变调) 组合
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
        """播放一个事件对应的声音"""
        sound = self._get_sound(event["sound_file"], event["pitch_shift"])
        volume = max(0.0, min(event["volume"], 1.0))
        sound.set_volume(volume)
        sound.play()

    def stop_all(self):
        """停止所有声音"""
        pygame.mixer.stop()


# ============================================================
# 第八部分：人声播放器
# ============================================================

class VocalsPlayer:
    """
    人声播放器类

    职责：
        1. 用 librosa 加载 FLAC 人声文件
        2. 转换为 pygame Sound 对象
        3. 播放人声（与伴奏同步）

    设计考虑：
        - FLAC 文件不能用 pygame 直接加载，需要 librosa
        - 加载后转为 int16 立体声数据给 pygame
        - 人声使用独立通道，不受乐器声音影响
    """

    def __init__(self, logger):
        """
        初始化人声播放器

        参数：
            logger: 日志对象
        """
        self.logger = logger
        self.sound = None        # pygame.Sound 对象
        self.is_loaded = False    # 是否已加载
        self.is_playing = False   # 是否正在播放

    def load(self, flac_path):
        """
        加载人声 FLAC 文件

        思路：
            1. 检查文件是否存在
            2. 用 librosa 加载（单声道，44100Hz）
            3. 转为立体声 int16 数据
            4. 创建 pygame.Sound 对象

        参数：
            flac_path: FLAC 文件路径
        """
        # 检查文件是否存在
        if not os.path.exists(flac_path):
            self.logger.error(f"人声文件不存在: {flac_path}")
            return False

        try:
            self.logger.info(f"正在加载人声文件: {flac_path}")

            # 获取文件大小（MB）
            file_size_mb = os.path.getsize(flac_path) / (1024 * 1024)
            self.logger.info(f"文件大小: {file_size_mb:.1f} MB")

            # 用 librosa 加载 FLAC 文件
            # mono=True: 单声道（之后会转为立体声）
            # sr=44100: 采样率与 pygame 一致
            y, sr = librosa.load(flac_path, sr=44100, mono=True)

            # 获取时长
            duration_sec = len(y) / sr
            self.logger.info(f"人声时长: {duration_sec:.1f} 秒")

            # 单声道转立体声
            y_stereo = np.column_stack((y, y))

            # 转 int16 格式
            y_int16 = (y_stereo * 32767).astype(np.int16)
            y_int16 = np.ascontiguousarray(y_int16)

            # 创建 pygame Sound 对象
            self.sound = pygame.sndarray.make_sound(y_int16)
            self.sound.set_volume(VOCALS_VOLUME)

            self.is_loaded = True
            self.logger.info("人声文件加载完成")

            return True

        except Exception as e:
            self.logger.error(f"人声文件加载失败: {e}")
            return False

    def play(self):
        """播放人声"""
        if not self.is_loaded or self.sound is None:
            self.logger.warning("人声未加载，无法播放")
            return

        self.sound.play()
        self.is_playing = True
        self.logger.info("人声开始播放")

    def stop(self):
        """停止人声"""
        if self.sound is not None:
            self.sound.stop()
        self.is_playing = False

    def set_volume(self, volume):
        """设置人声音量 (0.0 ~ 1.0)"""
        if self.sound is not None:
            self.sound.set_volume(max(0.0, min(volume, 1.0)))


# ============================================================
# 第九部分：弹窗管理器
# ============================================================

class PopupManager:
    """
    弹窗管理器类

    职责：
        1. 预创建一组 Toplevel 弹窗窗口（窗口池）
        2. 当有音符需要显示时，从池中取一个窗口
        3. 更新窗口内容和位置，然后显示
        4. 音符结束后，隐藏窗口并归还到池中
    """

    def __init__(self, root, max_popups=8, logger=None):
        """
        初始化弹窗管理器

        参数：
            root: tkinter 主窗口
            max_popups: 最大弹窗数量
            logger: 日志对象
        """
        self.root = root
        self.max_popups = max_popups
        self.logger = logger

        # 窗口池
        self.pool = []
        # 活动弹窗列表
        self.active = []

        self._create_pool()

    def _create_pool(self):
        """创建弹窗窗口池"""
        for i in range(self.max_popups):
            popup = tk.Toplevel(self.root)
            popup.title("人是猫")
            popup.geometry("280x90+100+100")
            popup.attributes("-topmost", True)
            popup.configure(bg="#f0f0f0")
            popup.overrideredirect(False)

            label = tk.Label(
                popup,
                text="",
                bg="#f0f0f0",
                font=("Microsoft YaHei", 10),
                justify="left",
                anchor="w",
            )
            label.pack(fill="both", expand=True, padx=15, pady=10)

            popup.withdraw()

            self.pool.append({
                "window": popup,
                "label": label,
                "end_time": 0.0,
            })

    def show(self, instrument, text, x, y, duration):
        """
        显示一个弹窗

        参数：
            instrument: 乐器名
            text: 弹窗内容
            x: x 坐标
            y: y 坐标
            duration: 显示时长（秒）
        """
        # 获取可用弹窗
        popup_data = None
        if self.pool:
            popup_data = self.pool.pop(0)
        elif self.active:
            self.active.sort(key=lambda d: d["end_time"])
            popup_data = self.active.pop(0)

        if popup_data is None:
            return

        # 更新内容
        popup_data["label"].config(text=text)

        # 更新位置（加随机偏移避免完全重叠）
        offset_x = random.randint(-20, 20)
        offset_y = random.randint(-10, 10)
        popup_data["window"].geometry(f"280x90+{x + offset_x}+{y + offset_y}")

        # 显示
        popup_data["window"].deiconify()
        popup_data["end_time"] = time.time() + duration

        self.active.append(popup_data)

        # 设置自动隐藏
        self.root.after(int(duration * 1000), lambda pd=popup_data: self._hide(pd))

    def _hide(self, popup_data):
        """隐藏弹窗并归还到池中"""
        if popup_data in self.active:
            self.active.remove(popup_data)
        popup_data["window"].withdraw()
        self.pool.append(popup_data)

    def close_all(self):
        """关闭所有弹窗"""
        for pd in self.active:
            pd["window"].withdraw()
        for pd in self.pool:
            pd["window"].withdraw()
        self.active.clear()


# ============================================================
# 第十部分：播放器（时间线调度 + 多乐器状态显示）
# ============================================================

class Player:
    """
    播放器类

    职责：
        1. 管理事件列表
        2. 按时间线触发声音播放和弹窗显示
        3. 维护"最近 1.5 秒内触发的事件列表"
        4. 每 200ms 刷新状态窗口，显示所有当前活跃的乐器
        5. 播放人声
        6. 记录日志

    v2 改进：
        - 状态窗口从 Label 改为 Text，显示多行
        - 新增人声播放
        - 新增日志记录
    """

    def __init__(self, events, logger, vocals_player=None):
        """
        初始化播放器

        参数：
            events: 事件列表
            logger: 日志对象
            vocals_player: 人声播放器（可选）
        """
        self.events = events
        self.event_index = 0
        self.start_time = 0.0
        self.logger = logger
        self.vocals_player = vocals_player

        # 计算总时长
        if events:
            self.total_time = events[-1]["start_time"] + 2.0
        else:
            self.total_time = 0.0

        # 最近触发的事件列表（用于状态显示）
        # 格式：[{"time": float, "instrument": str, "note": str, "freq": float, "shift": float}]
        self.recent_events = []

        # 创建声音引擎
        self.sound_engine = SoundEngine(logger)

        # 创建主窗口
        self.root = tk.Tk()
        self.root.title("人是猫 - 弹窗音乐演奏器 v2")
        self.root.geometry("560x520+450+550")
        self.root.minsize(500, 400)

        # --- 标题 ---
        title_label = tk.Label(
            self.root,
            text="弹窗音乐演奏器 v2",
            font=("Microsoft YaHei", 14, "bold"),
        )
        title_label.pack(pady=(10, 2))

        # --- 人声状态标签 ---
        self.vocals_label = tk.Label(
            self.root,
            text="人声: 待加载",
            font=("Microsoft YaHei", 9),
            fg="gray",
        )
        self.vocals_label.pack(pady=2)

        # --- 多乐器状态显示区域 ---
        # 使用 Text 控件显示多行信息
        status_frame = tk.Frame(self.root)
        status_frame.pack(fill="both", expand=True, padx=15, pady=5)

        # 状态标题
        status_title = tk.Label(
            status_frame,
            text="当前正在演奏的乐器（最近 1.5 秒）",
            font=("Microsoft YaHei", 10, "bold"),
        )
        status_title.pack(anchor="w")

        # Text 控件 + 滚动条
        text_frame = tk.Frame(status_frame)
        text_frame.pack(fill="both", expand=True)

        self.status_text = tk.Text(
            text_frame,
            height=14,
            width=60,
            font=("Consolas", 9),
            bg="#1e1e1e",           # 深色背景
            fg="#d4d4d4",            # 浅色文字
            insertontime=0,          # 不显示光标
            wrap="word",
        )
        status_scrollbar = tk.Scrollbar(text_frame, command=self.status_text.yview)
        self.status_text.configure(yscrollcommand=status_scrollbar.set)

        self.status_text.pack(side="left", fill="both", expand=True)
        status_scrollbar.pack(side="right", fill="y")

        # 设置只读
        self.status_text.configure(state="disabled")

        # --- 进度条 ---
        progress_outer = tk.Frame(self.root, bg="#e0e0e0", height=16)
        progress_outer.pack(fill="x", padx=30, pady=2)
        self.progress_bar = tk.Frame(progress_outer, bg="#4B3FE3", width=0, height=16)
        self.progress_bar.pack(side="left", fill="y")

        # --- 时间标签 ---
        self.time_label = tk.Label(
            self.root,
            text="0.0 / 0.0 秒",
            font=("Microsoft YaHei", 9),
            fg="gray",
        )
        self.time_label.pack(pady=2)

        # --- 按钮区 ---
        btn_frame = tk.Frame(self.root)
        btn_frame.pack(pady=5)

        self.stop_btn = tk.Button(
            btn_frame,
            text="停止",
            command=self._stop,
            font=("Microsoft YaHei", 10),
            bg="#ffcccc",
            width=10,
        )
        self.stop_btn.pack(side="left", padx=5)

        # --- 播放状态 ---
        self.is_playing = False
        self.vocals_started = False

        # --- 创建弹窗管理器 ---
        self.popup_manager = PopupManager(self.root, MAX_POPUPS, logger)

    def run(self):
        """启动播放器"""
        # 预加载声音
        self._set_status("正在预加载声音，请稍候...")
        self.root.update()

        self.sound_engine.preload(self.events)

        # 加载人声
        if self.vocals_player is not None:
            self.vocals_label.config(text="人声: 正在加载...")
            self.root.update()

            success = self.vocals_player.load(VOCALS_PATH)
            if success:
                self.vocals_label.config(text="人声: 已就绪", fg="green")
            else:
                self.vocals_label.config(text="人声: 加载失败", fg="red")
        else:
            self.vocals_label.config(text="人声: 未启用", fg="gray")

        # 开始播放
        self._set_status("准备播放...")
        self.root.update()

        self.start_time = time.time()
        self.event_index = 0
        self.is_playing = True
        self.vocals_started = False

        self.logger.info("========== 播放开始 ==========")

        # 启动定时检查
        self.root.after(10, self._tick)

        # 启动状态刷新（每 200ms）
        self.root.after(STATUS_REFRESH_MS, self._update_status_display)

        # 进入主循环
        self.root.mainloop()

    def _tick(self):
        """
        定时检查并触发到期的事件

        思路：
            1. 计算当前播放时间
            2. 触发所有到期事件
            3. 第一个事件触发时开始播放人声
            4. 每个事件触发后记录到 recent_events
            5. 更新进度条
        """
        if not self.is_playing:
            return

        current_time = time.time() - self.start_time

        # 触发所有到期的事件
        while (self.event_index < len(self.events) and
               self.events[self.event_index]["start_time"] <= current_time):

            event = self.events[self.event_index]

            # 播放声音
            self.sound_engine.play(event)

            # 记录到最近事件列表（用于状态显示）
            self.recent_events.append({
                "time": current_time,
                "instrument": event["instrument"],
                "note": event["note_name"],
                "freq": event["frequency"],
                "shift": event["pitch_shift"],
            })

            # 第一个事件触发时开始播放人声
            if not self.vocals_started:
                if self.vocals_player is not None and self.vocals_player.is_loaded:
                    self.vocals_player.play()
                self.vocals_started = True
                self.logger.info(f"第一个事件触发，人声已开始播放 (t={current_time:.2f}s)")

            # 记录到日志（仅前 5 个和每 100 个）
            if self.event_index < 5 or self.event_index % 100 == 0:
                self.logger.debug(
                    f"事件 #{self.event_index}: {event['instrument']} | "
                    f"{event['note_name']} | {event['frequency']:.1f}Hz | "
                    f"shift={event['pitch_shift']:+.1f} | t={current_time:.2f}s"
                )

            # 显示弹窗（仅旋律乐器）
            if not event["is_percussion"]:
                base_x, base_y = POPUP_POSITIONS.get(event["instrument"], (400, 250))

                popup_text = (
                    f"乐器：{event['instrument']}\n"
                    f"音符：{event['note_name']}\n"
                    f"频率：{event['frequency']:.1f} Hz\n"
                    f"变调：{event['pitch_shift']:+.1f} 半音"
                )

                popup_duration = max(event["duration"], 0.5)
                self.popup_manager.show(
                    instrument=event["instrument"],
                    text=popup_text,
                    x=base_x,
                    y=base_y,
                    duration=popup_duration,
                )

            self.event_index += 1

        # 更新进度条
        if self.total_time > 0:
            progress = min(current_time / self.total_time, 1.0)
            self.progress_bar.config(width=int(progress * 500))

        # 更新时间标签
        self.time_label.config(
            text=f"{current_time:.1f} / {self.total_time:.1f} 秒"
        )

        # 判断结束
        if self.event_index >= len(self.events) and current_time > self.total_time:
            self._finish()
            return

        # 继续定时检查
        self.root.after(10, self._tick)

    def _update_status_display(self):
        """
        刷新状态显示区域

        思路：
            1. 计算当前播放时间
            2. 清理超过 STATUS_WINDOW_SECONDS 的事件
            3. 统计当前有多少种不同的乐器在演奏
            4. 清空 Text 控件，重新写入
            5. 继续定时刷新
        """
        if not self.is_playing:
            return

        current_time = time.time() - self.start_time

        # 清理过期事件
        self.recent_events = [
            e for e in self.recent_events
            if current_time - e["time"] < STATUS_WINDOW_SECONDS
        ]

        # 统计当前活跃的乐器种类
        active_instruments = set(e["instrument"] for e in self.recent_events)

        # 构建显示文本
        lines = []
        lines.append("=" * 52)
        lines.append(f"  时间: {current_time:.1f}s / {self.total_time:.1f}s")
        lines.append(f"  同时活跃乐器: {len(active_instruments)} 种")
        lines.append(f"  最近 {STATUS_WINDOW_SECONDS}s 内事件: {len(self.recent_events)} 个")
        lines.append("=" * 52)

        # 列出每种乐器的最新音符
        # 按乐器分组，每种只显示最新的一条
        latest_by_instrument = {}
        for e in self.recent_events:
            inst = e["instrument"]
            if inst not in latest_by_instrument or e["time"] > latest_by_instrument[inst]["time"]:
                latest_by_instrument[inst] = e

        for inst in sorted(latest_by_instrument.keys()):
            e = latest_by_instrument[inst]
            lines.append(
                f"  {inst:8s} | {e['note']:8s} | "
                f"{e['freq']:7.1f}Hz | shift={e['shift']:+6.1f}"
            )

        # 如果没有任何事件，显示空闲
        if not self.recent_events:
            lines.append("  (当前无活跃乐器)")

        lines.append("-" * 52)
        # 显示最近 5 个事件的详细列表
        for e in self.recent_events[-5:]:
            lines.append(
                f"  [{e['time']:.2f}s] {e['instrument']:8s} | "
                f"{e['note']:8s} | {e['freq']:7.1f}Hz"
            )

        # 写入 Text 控件
        self.status_text.configure(state="normal")
        self.status_text.delete("1.0", "end")
        self.status_text.insert("1.0", "\n".join(lines))
        self.status_text.configure(state="disabled")

        # 继续定时刷新
        self.root.after(STATUS_REFRESH_MS, self._update_status_display)

    def _set_status(self, text):
        """在状态区域显示一条临时消息"""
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
        self.popup_manager.close_all()
        self._set_status("已停止")
        self.logger.info("用户手动停止播放")
        self.root.after(1000, self.root.quit)

    def _finish(self):
        """播放结束"""
        self.is_playing = False
        self.sound_engine.stop_all()
        if self.vocals_player is not None:
            self.vocals_player.stop()
        self.popup_manager.close_all()
        self._set_status("播放完毕！")
        self.progress_bar.config(width=500)
        self.logger.info("========== 播放结束 ==========")
        self.root.after(3000, self.root.quit)


# ============================================================
# 第十一部分：主程序入口
# ============================================================

def main():
    """主程序入口"""
    # 设置日志
    logger = setup_logger()

    logger.info("=" * 50)
    logger.info("  《人是猫》弹窗音乐演奏器 v2")
    logger.info("  Windows 系统声音 + 人声")
    logger.info("=" * 50)

    # 构建事件列表
    events = build_events(MIDI_JSON_PATH, logger)

    if not events:
        logger.error("没有找到任何事件！")
        return

    # 创建人声播放器
    vocals_player = VocalsPlayer(logger)

    # 创建播放器并运行
    player = Player(events, logger, vocals_player)
    player.run()

    # 关闭日志
    logger.info("程序退出")


if __name__ == "__main__":
    main()
