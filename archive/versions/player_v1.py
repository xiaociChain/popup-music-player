# -*- coding: utf-8 -*-
"""
弹窗音乐演奏器 v1
==================
功能：用 Windows 系统声音"弹奏"《人是猫》的伴奏
作者：Python 工程师 + 音乐分析师
日期：2026-08-15

整体思路：
    1. 读取 MIDI 分析 JSON，提取每个音符的时间、音高、力度
    2. 根据乐器映射表，将每个音符分配到对应的 Windows 声音文件
    3. 分析每个 WAV 文件的主要频率成分（基频），用于计算升降调半音数
    4. 用 librosa 对每个 WAV 进行升降调处理，生成变调后的音频数据
    5. 用 pygame.mixer 播放声音（支持多音同时播放）
    6. 用 tkinter 创建简易弹窗窗口，显示当前演奏的音符信息
    7. 按时间线依次触发声音播放和弹窗显示
"""

# ============================================================
# 第一部分：导入所需的库
# ============================================================

import tkinter as tk        # GUI 界面和弹窗窗口
import pygame               # 声音播放引擎（支持多声道同时播放）
import numpy as np          # 数组运算（用于音频数据处理）
import librosa              # 音频分析库（用于 WAV 频率分析和升降调）
import json                 # 读写 JSON 文件（读取 MIDI 分析结果）
import os                   # 文件路径操作
import math                 # 数学运算（对数计算，用于频率转 MIDI 音高）
import time                # 时间计算（用于播放进度追踪）
import random               # 随机数（用于弹窗位置的微小偏移）

# ============================================================
# 第二部分：配置常量
# ============================================================

# Windows 系统声音文件所在目录
MEDIA_DIR = r"C:\Windows\Media"

# MIDI 分析结果 JSON 文件路径
MIDI_JSON_PATH = r"F:\tranffg\midi_analysis.json"

# ============================================================
# 第三部分：乐器 → Windows 声音映射表
# ============================================================

# --- 旋律乐器映射 ---
# 格式：MIDI 乐器英文名 → (WAV 文件名, 中文显示名)
# 匹配方式：在 MIDI JSON 的 instrument_name 字段中搜索关键词
MELODIC_MAP = {
    "Cello":           ("Windows Balloon.wav",  "大提琴"),     # 深沉、持续的气球提示音
    "Ocarina":         ("Windows Notify.wav",   "陶笛"),       # 清脆的通知音
    "Music Box":       ("chimes.wav",           "音乐盒"),     # 短促、清亮的风铃声
    "Drawbar Organ":   ("chord.wav",            "音栓风琴"),   # 和弦感的音效
}

# --- 打击乐映射 ---
# 格式：MIDI 音符编号 → (WAV 文件名, 中文显示名)
# 打击乐的每个 MIDI 音符编号对应一种不同的打击乐器
PERCUSSION_MAP = {
    # 第 1 组：低音鼓（2 种合并为 1 个声音）
    35: ("Windows Default.wav",       "低音鼓"),       # Acoustic Bass Drum（139 次）
    36: ("Windows Default.wav",       "低音鼓"),       # Bass Drum 1（13 次）
    # 第 2 组：军鼓（2 种合并为 1 个声音）
    38: ("Windows Critical Stop.wav", "军鼓"),         # Acoustic Snare（131 次）
    40: ("Windows Critical Stop.wav", "电子军鼓"),     # Electric Snare（4 次）
    # 第 3 组：边击 + 拍手 + 踩镲（3 种合并为 1 个声音）
    37: ("Windows Exclamation.wav",   "边击"),         # Side Stick（11 次）
    39: ("Windows Exclamation.wav",   "拍手"),         # Hand Clap（6 次）
    42: ("Windows Exclamation.wav",   "踩镲"),         # Closed Hi-Hat（11 次）
    # 第 4 组：高音地嗵（单独 1 个声音）
    43: ("Windows Battery Low.wav",   "高音地嗵"),     # High Floor Tom（12 次）
    # 第 5 组：牛铃（单独 1 个声音）
    56: ("Windows Ding.wav",           "牛铃"),         # Cowbell（34 次）
    # 第 6 组：镲片组（5 种合并为 1 个声音）
    51: ("Windows Error.wav",          "打点镲1"),      # Ride Cymbal 1（1 次）
    53: ("Windows Error.wav",          "铃铛"),         # Ride Bell（1 次）
    54: ("Windows Error.wav",          "铃鼓"),         # Tambourine（7 次）
    55: ("Windows Error.wav",          "飞溅镲"),       # Splash Cymbal（1 次）
    57: ("Windows Error.wav",          "击碎镲2"),      # Crash Cymbal 2（4 次）
    # 第 7 组：击木（单独 1 个声音）
    75: ("Windows Hardware Fail.wav",  "击木"),         # Claves（9 次）
    # 第 8 组：三角铁 + 沙锤 + 未知（4 种合并为 1 个声音）
    27: ("Windows Pop-up Blocked.wav", "未知打击乐"),   # Unknown Percussion（1 次）
    80: ("Windows Pop-up Blocked.wav", "闷音三角铁"),   # Mute Triangle（1 次）
    81: ("Windows Pop-up Blocked.wav", "开音三角铁"),   # Open Triangle（1 次）
    82: ("Windows Pop-up Blocked.wav", "沙锤"),         # Shaker（1 次）
}

# --- 弹窗在屏幕上的基准位置 ---
# 每个旋律乐器分配不同的屏幕区域，避免弹窗重叠
# 格式：乐器中文名 → (x 坐标, y 坐标)
POPUP_POSITIONS = {
    "大提琴":     (50,   50),    # 左上区域
    "陶笛":       (50,   450),   # 左下区域
    "音乐盒":     (800,  50),    # 右上区域
    "音栓风琴":   (800,  450),   # 右下区域
    "打击乐":     (400,  250),   # 中心区域
}

# --- 弹窗窗口池大小 ---
# 同时显示的最大弹窗数量（超过此数量的新弹窗会复用最旧的窗口）
MAX_POPUPS = 8

# ============================================================
# 第四部分：WAV 文件频率分析
# ============================================================

# 模块级缓存字典，避免重复分析同一个 WAV 文件
_wav_freq_cache = {}


def analyze_wav_frequency(wav_path):
    """
    分析 WAV 文件的主要频率成分，返回基频（Hz）

    思路：
        1. 用 librosa 加载 WAV 文件（单声道，采样率 44100Hz）
        2. 对音频数据做快速傅里叶变换（FFT），得到频谱
        3. 找到频谱中能量最大的频率成分（即基频）
        4. 忽略 50Hz 以下的直流分量和超低频噪声

    参数：
        wav_path: WAV 文件的完整路径
    返回：
        基频频率（Hz），如果分析失败则返回 440.0（标准音 A4）
    """
    # 如果已经分析过这个文件，直接返回缓存结果
    if wav_path in _wav_freq_cache:
        return _wav_freq_cache[wav_path]

    try:
        # 加载 WAV 文件，y 是音频时间序列数组，sr 是采样率
        y, sr = librosa.load(wav_path, sr=44100, mono=True)

        # 获取音频数据长度
        N = len(y)

        # 如果音频为空，返回默认频率
        if N == 0:
            result = 440.0
            _wav_freq_cache[wav_path] = result
            return result

        # 对音频数据做实数 FFT（只取正频率部分，效率更高）
        fft_result = np.fft.rfft(y)

        # 计算每个频率 bin 对应的实际频率值
        freqs = np.fft.rfftfreq(N, d=1.0 / sr)

        # 取 FFT 结果的绝对值，得到各频率成分的能量大小
        magnitude = np.abs(fft_result)

        # 忽略 50Hz 以下的频率（直流分量和超低频噪声）
        # np.searchsorted 找到 50Hz 在频率数组中的位置索引
        min_freq_idx = np.searchsorted(freqs, 50)

        # 如果所有频率都在 50Hz 以下，返回默认值
        if min_freq_idx >= len(magnitude):
            result = 440.0
            _wav_freq_cache[wav_path] = result
            return result

        # 在 50Hz 以上的频率范围中，找到能量最大的频率
        # np.argmax 返回最大值的索引，加上偏移量得到全局索引
        peak_idx = np.argmax(magnitude[min_freq_idx:]) + min_freq_idx

        # 取出该频率的实际值
        dominant_freq = freqs[peak_idx]

        # 确保频率为正数
        if dominant_freq <= 0:
            dominant_freq = 440.0

        # 存入缓存
        _wav_freq_cache[wav_path] = dominant_freq

        return dominant_freq

    except Exception as e:
        # 分析失败时打印错误信息并返回默认频率
        print(f"[频率分析失败] {wav_path}: {e}")
        return 440.0


def freq_to_midi(freq):
    """
    将频率（Hz）转换为 MIDI 音符编号

    公式：MIDI = 69 + 12 * log2(freq / 440)
    其中 440Hz = A4（标准音）= MIDI 69

    参数：
        freq: 频率值（Hz）
    返回：
        MIDI 音符编号（浮点数，因为频率可能不精确对应某个整数音高）
    """
    if freq <= 0:
        return 69.0  # 返回 A4 作为默认值
    return 69.0 + 12.0 * math.log2(freq / 440.0)


# ============================================================
# 第五部分：从 MIDI 分析 JSON 构建事件列表
# ============================================================

def build_events(midi_json_path):
    """
    读取 MIDI 分析 JSON 文件，构建演奏事件列表

    思路：
        1. 读取 JSON 文件
        2. 遍历每个音轨：
           - 打击乐音轨：按 MIDI 音符编号查 PERCUSSION_MAP
           - 旋律乐器音轨：按乐器名查 MELODIC_MAP，并计算升降调半音数
        3. 对每个音符创建一个事件字典，包含：
           - start_time: 开始时间（秒）
           - duration: 持续时间（秒）
           - sound_file: 对应的 WAV 文件完整路径
           - pitch_shift: 升降调半音数（打击乐为 0）
           - instrument: 乐器中文名
           - note_name: 音名（如 C4, A#5）
           - frequency: 频率（Hz）
           - volume: 音量（0.0 ~ 1.0）
           - is_percussion: 是否为打击乐
        4. 按时间排序后返回

    参数：
        midi_json_path: MIDI 分析 JSON 文件路径
    返回：
        事件列表（已按时间排序）
    """
    # 读取 JSON 文件
    with open(midi_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    events = []  # 事件列表

    print("=" * 60)
    print("  正在分析 WAV 文件基频...")
    print("=" * 60)

    # 遍历每个音轨
    for track in data.get("tracks", []):

        # --- 处理打击乐音轨 ---
        if track["is_percussion"]:
            # 遍历打击乐的每个音符
            for note in track["notes"]:
                midi_note = note["midi_note"]  # MIDI 音符编号

                # 在 PERCUSSION_MAP 中查找对应的映射
                if midi_note in PERCUSSION_MAP:
                    sound_file, display_name = PERCUSSION_MAP[midi_note]

                    # 创建事件
                    events.append({
                        "start_time": note["start_time_sec"],           # 开始时间
                        "duration": max(note["duration_sec"], 0.1),      # 持续时间（最少 0.1 秒）
                        "sound_file": os.path.join(MEDIA_DIR, sound_file),  # WAV 文件完整路径
                        "pitch_shift": 0,                                # 打击乐不变调
                        "instrument": display_name,                     # 乐器中文名
                        "note_name": note.get("percussion_name", ""),    # 打击乐名称
                        "frequency": note["frequency_hz"],              # 频率
                        "volume": min(note["velocity"] / 127.0, 1.0),    # 音量（力度/127）
                        "is_percussion": True,                          # 标记为打击乐
                    })

        # --- 处理旋律乐器音轨 ---
        else:
            inst_name = track["instrument_name"]  # MIDI 乐器英文名

            # 在 MELODIC_MAP 中查找匹配的乐器（部分匹配）
            matched_key = None
            for key in MELODIC_MAP:
                if key.lower() in inst_name.lower():
                    matched_key = key
                    break

            # 如果找不到匹配的乐器，跳过该音轨
            if matched_key is None:
                print(f"  [跳过] 未匹配的乐器: {inst_name}")
                continue

            # 获取映射信息
            sound_file, display_name = MELODIC_MAP[matched_key]
            wav_path = os.path.join(MEDIA_DIR, sound_file)

            # 分析该 WAV 文件的基频
            wav_base_freq = analyze_wav_frequency(wav_path)
            # 将基频转换为 MIDI 音符编号（浮点数）
            wav_base_midi = freq_to_midi(wav_base_freq)

            # 打印分析结果
            print(f"  {display_name} ({sound_file}):")
            print(f"    基频 = {wav_base_freq:.1f} Hz → MIDI {wav_base_midi:.1f}")

            # 遍历该乐器的每个音符
            for note in track["notes"]:
                note_midi = note["midi_note"]  # 音符的 MIDI 编号

                # 计算升降调半音数 = 目标音高 - WAV 基频对应的音高
                pitch_shift = note_midi - wav_base_midi

                # 如果升降调超过 ±24 半音（2 个八度），打印警告
                if abs(pitch_shift) > 24:
                    print(f"    [警告] 极端变调: {note.get('note_name', '?')} "
                          f"pitch_shift={pitch_shift:.1f}")

                # 创建事件
                events.append({
                    "start_time": note["start_time_sec"],           # 开始时间
                    "duration": max(note["duration_sec"], 0.1),     # 持续时间
                    "sound_file": wav_path,                        # WAV 文件路径
                    "pitch_shift": pitch_shift,                     # 升降调半音数
                    "instrument": display_name,                    # 乐器中文名
                    "note_name": note["note_name"],                # 音名（如 C4, A#5）
                    "frequency": note["frequency_hz"],              # 频率
                    "volume": min(note["velocity"] / 127.0, 1.0),   # 音量
                    "is_percussion": False,                         # 标记为旋律乐器
                })

    # 按开始时间排序
    events.sort(key=lambda e: e["start_time"])

    # 打印统计信息
    print()
    print("=" * 60)
    print(f"  事件总数: {len(events)}")
    print(f"  总时长: {events[-1]['start_time']:.1f} 秒" if events else "  无事件")

    # 按乐器统计
    inst_stats = {}
    for e in events:
        inst = e["instrument"]
        if inst not in inst_stats:
            inst_stats[inst] = 0
        inst_stats[inst] += 1

    for inst, count in inst_stats.items():
        print(f"    {inst}: {count} 个音符")
    print("=" * 60)

    return events


# ============================================================
# 第六部分：声音引擎（加载、升降调、播放）
# ============================================================

class SoundEngine:
    """
    声音引擎类

    职责：
        1. 加载 WAV 文件并用 librosa 进行升降调处理
        2. 将处理后的音频数据转换为 pygame 可播放的 Sound 对象
        3. 预加载所有唯一 (WAV文件, 升降调半音数) 组合
        4. 播放声音（支持多音同时播放）

    升降调原理：
        librosa.effects.pitch_shift(y, sr, n_steps=半音数)
        - n_steps > 0：升调（频率升高）
        - n_steps < 0：降调（频率降低）
        - n_steps = 0：不变调
    """

    def __init__(self):
        """初始化声音引擎"""

        # 初始化 pygame 混音器
        # frequency=44100: 采样率 44.1kHz（与 librosa 一致）
        # size=-16: 16 位有符号整数
        # channels=2: 立体声
        # buffer=512: 缓冲区大小（越小延迟越低）
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

        # 设置混音器通道数为 64（支持同时播放 64 个声音）
        pygame.mixer.set_num_channels(64)

        # 预加载缓存字典
        # 格式：(wav_path, pitch_shift) → pygame.Sound 对象
        self._sound_cache = {}

        # 存储原始音频数据缓存
        # 格式：wav_path → (numpy数组, 采样率)
        self._audio_cache = {}

    def _load_audio(self, wav_path):
        """
        加载 WAV 文件的原始音频数据

        参数：
            wav_path: WAV 文件路径
        返回：
            (音频数组, 采样率)
        """
        # 如果已缓存，直接返回
        if wav_path in self._audio_cache:
            return self._audio_cache[wav_path]

        # 用 librosa 加载（单声道，44100Hz）
        y, sr = librosa.load(wav_path, sr=44100, mono=True)

        # 存入缓存
        self._audio_cache[wav_path] = (y, sr)

        return y, sr

    def _get_sound(self, wav_path, pitch_shift):
        """
        获取指定 WAV 文件在指定升降调后的 Sound 对象

        思路：
            1. 检查缓存中是否已有该 (文件, 变调) 组合
            2. 如果没有：
               a. 加载原始音频数据
               b. 用 librosa.effects.pitch_shift 进行升降调
               c. 将单声道转为立体声（复制到两个声道）
               d. 转换为 int16 格式
               e. 用 pygame.sndarray.make_sound 创建 Sound 对象
            3. 返回 Sound 对象

        参数：
            wav_path: WAV 文件路径
            pitch_shift: 升降调半音数（浮点数）
        返回：
            pygame.Sound 对象
        """
        # 将 pitch_shift 四舍五入到 1 位小数，作为缓存键的一部分
        pitch_key = round(pitch_shift, 1)

        # 缓存键：(文件路径, 变调半音数)
        cache_key = (wav_path, pitch_key)

        # 如果缓存中已有，直接返回
        if cache_key in self._sound_cache:
            return self._sound_cache[cache_key]

        # 加载原始音频
        y, sr = self._load_audio(wav_path)

        # 进行升降调处理
        # 如果变调为 0，直接使用原始数据
        if abs(pitch_shift) < 0.05:
            y_shifted = y
        else:
            # 用 librosa 进行升降调
            # n_steps: 正数升调，负数降调
            y_shifted = librosa.effects.pitch_shift(y, sr=sr, n_steps=pitch_shift)

        # 将单声道转为立体声（pygame 需要立体声）
        # np.column_stack 将两个相同的单声道数组合并为 (N, 2) 的立体声数组
        y_stereo = np.column_stack((y_shifted, y_shifted))

        # 将浮点数（-1.0 ~ 1.0）转换为 int16（-32768 ~ 32767）
        y_int16 = (y_stereo * 32767).astype(np.int16)

        # 确保数组是 C 连续的（pygame 要求）
        y_int16 = np.ascontiguousarray(y_int16)

        # 创建 pygame Sound 对象
        sound = pygame.sndarray.make_sound(y_int16)

        # 存入缓存
        self._sound_cache[cache_key] = sound

        return sound

    def preload(self, events):
        """
        预加载所有事件需要的 Sound 对象

        思路：
            1. 收集所有唯一的 (文件路径, 变调半音数) 组合
            2. 逐个处理，打印进度
            3. 处理完成后打印统计信息

        参数：
            events: 事件列表
        """
        # 收集所有唯一的 (文件路径, 变调半音数) 组合
        unique_combos = set()
        for e in events:
            pitch_key = round(e["pitch_shift"], 1)
            unique_combos.add((e["sound_file"], pitch_key))

        total = len(unique_combos)
        print(f"\n  预加载 {total} 个唯一声音组合...")

        # 逐个处理
        for i, (wav_path, pitch_shift) in enumerate(unique_combos):
            # 预加载（结果存入缓存）
            self._get_sound(wav_path, pitch_shift)

            # 每处理 10 个打印一次进度
            if (i + 1) % 10 == 0 or i + 1 == total:
                print(f"    进度: {i + 1}/{total} ({(i + 1) * 100 // total}%)")

        print(f"  预加载完成！\n")

    def play(self, event):
        """
        播放一个事件对应的声音

        思路：
            1. 获取对应的 Sound 对象（从缓存或新创建）
            2. 设置音量
            3. 在空闲通道上播放

        参数：
            event: 事件字典
        """
        # 获取 Sound 对象
        sound = self._get_sound(event["sound_file"], event["pitch_shift"])

        # 设置音量（0.0 ~ 1.0）
        volume = max(0.0, min(event["volume"], 1.0))
        sound.set_volume(volume)

        # 播放声音（pygame 会自动选择空闲通道）
        sound.play()

    def stop_all(self):
        """停止所有正在播放的声音"""
        pygame.mixer.stop()


# ============================================================
# 第七部分：弹窗管理器
# ============================================================

class PopupManager:
    """
    弹窗管理器类

    职责：
        1. 预创建一组 Toplevel 弹窗窗口（窗口池）
        2. 当有音符需要显示时，从池中取一个窗口
        3. 更新窗口内容和位置，然后显示
        4. 音符结束后，隐藏窗口并归还到池中

    设计原因：
        tkinter 的 Toplevel 窗口创建和销毁有较大开销，
        频繁创建/销毁会导致界面卡顿。
        预创建窗口池 + 显示/隐藏切换 = 高效。
    """

    def __init__(self, root, max_popups=8):
        """
        初始化弹窗管理器

        参数：
            root: tkinter 主窗口（弹窗的父窗口）
            max_popups: 最大同时显示的弹窗数量
        """
        self.root = root            # 主窗口引用
        self.max_popups = max_popups  # 最大弹窗数量

        # 窗口池：存储所有可用的弹窗数据
        # 每个弹窗数据：{"window": Toplevel, "label": Label, "active": bool, "end_time": float}
        self.pool = []

        # 活动弹窗列表：当前正在显示的弹窗
        self.active = []

        # 创建弹窗窗口池
        self._create_pool()

    def _create_pool(self):
        """创建弹窗窗口池"""
        for i in range(self.max_popups):
            # 创建 Toplevel 窗口
            popup = tk.Toplevel(self.root)
            popup.title("人是猫")                       # 标题统一为"人是猫"
            popup.geometry("280x90+100+100")            # 初始位置（后续会更改）
            popup.attributes("-topmost", True)          # 置顶显示
            popup.configure(bg="#f0f0f0")               # Windows 系统灰色背景
            popup.overrideredirect(False)               # 保留标题栏（显示"人是猫"）

            # 内容标签（显示乐器名、音名、频率等信息）
            label = tk.Label(
                popup,
                text="",
                bg="#f0f0f0",
                font=("Microsoft YaHei", 10),
                justify="left",
                anchor="w",
            )
            label.pack(fill="both", expand=True, padx=15, pady=10)

            # 初始隐藏窗口
            popup.withdraw()

            # 存入窗口池
            self.pool.append({
                "window": popup,
                "label": label,
                "end_time": 0.0,
            })

    def show(self, instrument, text, x, y, duration):
        """
        显示一个弹窗

        思路：
            1. 如果窗口池中有空闲窗口，取一个
            2. 如果没有空闲窗口，复用最早结束的活动窗口
            3. 更新窗口内容、位置
            4. 显示窗口
            5. 设置自动隐藏定时器

        参数：
            instrument: 乐器名（用于确定弹窗位置）
            text: 弹窗显示的文字
            x: 弹窗 x 坐标
            y: 弹窗 y 坐标
            duration: 弹窗显示持续时间（秒）
        """
        # 获取一个可用的弹窗
        popup_data = None

        # 优先从空闲池中取
        if self.pool:
            popup_data = self.pool.pop(0)
        else:
            # 池空了，复用最早结束的活动窗口
            if self.active:
                # 按 end_time 排序，取最早结束的
                self.active.sort(key=lambda d: d["end_time"])
                popup_data = self.active.pop(0)

        if popup_data is None:
            return  # 没有可用窗口，跳过

        # 更新内容
        popup_data["label"].config(text=text)

        # 更新位置（加上微小随机偏移，避免完全重叠）
        offset_x = random.randint(-20, 20)
        offset_y = random.randint(-10, 10)
        popup_data["window"].geometry(f"280x90+{x + offset_x}+{y + offset_y}")

        # 显示窗口
        popup_data["window"].deiconify()

        # 设置结束时间
        popup_data["end_time"] = time.time() + duration

        # 加入活动列表
        self.active.append(popup_data)

        # 设置自动隐藏定时器（duration 秒后隐藏）
        self.root.after(int(duration * 1000), lambda pd=popup_data: self._hide(pd))

    def _hide(self, popup_data):
        """
        隐藏一个弹窗并归还到窗口池

        参数：
            popup_data: 弹窗数据字典
        """
        # 如果该弹窗仍在活动列表中，移除它
        if popup_data in self.active:
            self.active.remove(popup_data)

        # 隐藏窗口
        popup_data["window"].withdraw()

        # 归还到窗口池
        self.pool.append(popup_data)

    def close_all(self):
        """关闭所有弹窗"""
        for popup_data in self.active:
            popup_data["window"].withdraw()
        for popup_data in self.pool:
            popup_data["window"].withdraw()
        self.active.clear()


# ============================================================
# 第八部分：播放器（时间线调度）
# ============================================================

class Player:
    """
    播放器类

    职责：
        1. 管理事件列表
        2. 按时间线依次触发声音播放和弹窗显示
        3. 更新进度条和状态信息
        4. 播放结束后清理资源

    调度方式：
        使用 tkinter 的 after() 方法，每 10ms 检查一次
        是否有事件到期，到期则触发。
        这比为每个事件单独调用 after() 更高效。
    """

    def __init__(self, events):
        """
        初始化播放器

        参数：
            events: 事件列表（已按时间排序）
        """
        self.events = events          # 事件列表
        self.event_index = 0          # 当前事件索引
        self.start_time = 0.0         # 播放开始时间戳

        # 计算总时长（最后一个事件的开始时间 + 估计的结束时间）
        if events:
            self.total_time = events[-1]["start_time"] + 2.0  # 多加 2 秒让尾音播完
        else:
            self.total_time = 0.0

        # 创建声音引擎
        self.sound_engine = SoundEngine()

        # 创建主窗口
        self.root = tk.Tk()
        self.root.title("人是猫 - 弹窗音乐演奏器 v1")
        self.root.geometry("500x220+500+600")  # 底部状态窗口
        self.root.minsize(400, 200)

        # 标题标签
        title_label = tk.Label(
            self.root,
            text="弹窗音乐演奏器 v1",
            font=("Microsoft YaHei", 14, "bold"),
        )
        title_label.pack(pady=10)

        # 状态标签（显示当前正在播放的音符信息）
        self.status_label = tk.Label(
            self.root,
            text="正在预加载声音...",
            font=("Microsoft YaHei", 10),
            fg="#333333",
        )
        self.status_label.pack(pady=5)

        # 进度条外框
        progress_outer = tk.Frame(self.root, bg="#e0e0e0", height=20)
        progress_outer.pack(fill="x", padx=30, pady=5)
        # 进度条内框（紫色，宽度随进度变化）
        self.progress_bar = tk.Frame(progress_outer, bg="#4B3FE3", width=0, height=20)
        self.progress_bar.pack(side="left", fill="y")

        # 时间标签
        self.time_label = tk.Label(
            self.root,
            text="0.0 / 0.0 秒",
            font=("Microsoft YaHei", 9),
            fg="gray",
        )
        self.time_label.pack(pady=5)

        # 停止按钮
        stop_btn = tk.Button(
            self.root,
            text="停止",
            command=self._stop,
            font=("Microsoft YaHei", 10),
            bg="#ffcccc",
            width=10,
        )
        stop_btn.pack(pady=5)

        # 创建弹窗管理器
        self.popup_manager = PopupManager(self.root, max_popups=MAX_POPUPS)

        # 播放状态标志
        self.is_playing = False

    def run(self):
        """启动播放器"""
        # 预加载所有声音
        self.status_label.config(text="正在预加载声音，请稍候...")
        self.root.update()  # 强制刷新界面

        # 预加载（可能需要 30-60 秒）
        self.sound_engine.preload(self.events)

        # 开始播放
        self.status_label.config(text="准备播放...")
        self.root.update()

        # 记录开始时间
        self.start_time = time.time()
        self.event_index = 0
        self.is_playing = True

        # 启动定时检查（每 10ms 检查一次）
        self.root.after(10, self._tick)

        # 进入主循环
        self.root.mainloop()

    def _tick(self):
        """
        定时检查并触发到期的事件

        思路：
            1. 计算当前播放时间 = 当前时间 - 开始时间
            2. 遍历所有到期的事件（start_time <= 当前时间）
            3. 对每个到期事件：
               a. 播放声音
               b. 显示弹窗（仅旋律乐器，打击乐只在状态栏显示）
            4. 更新进度条和时间标签
            5. 如果还有未播放的事件，继续定时检查
            6. 如果所有事件已播放完，等待 2 秒后结束
        """
        if not self.is_playing:
            return

        # 计算当前播放时间
        current_time = time.time() - self.start_time

        # 触发所有到期的事件
        while (self.event_index < len(self.events) and
               self.events[self.event_index]["start_time"] <= current_time):

            event = self.events[self.event_index]

            # 播放声音
            self.sound_engine.play(event)

            # 更新状态标签
            self.status_label.config(
                text=f"{event['instrument']} | {event['note_name']} | {event['frequency']:.1f}Hz"
            )

            # 显示弹窗（旋律乐器才显示弹窗，打击乐跳过以避免画面太乱）
            if not event["is_percussion"]:
                # 获取该乐器在屏幕上的基准位置
                base_x, base_y = POPUP_POSITIONS.get(event["instrument"], (400, 250))

                # 弹窗内容
                popup_text = (
                    f"乐器：{event['instrument']}\n"
                    f"音符：{event['note_name']}\n"
                    f"频率：{event['frequency']:.1f} Hz\n"
                    f"变调：{event['pitch_shift']:+.1f} 半音"
                )

                # 弹窗持续时间 = 音符持续时间（最少 0.5 秒）
                popup_duration = max(event["duration"], 0.5)

                # 显示弹窗
                self.popup_manager.show(
                    instrument=event["instrument"],
                    text=popup_text,
                    x=base_x,
                    y=base_y,
                    duration=popup_duration,
                )

            # 移动到下一个事件
            self.event_index += 1

        # 更新进度条
        if self.total_time > 0:
            progress = min(current_time / self.total_time, 1.0)
            self.progress_bar.config(width=int(progress * 440))

        # 更新时间标签
        self.time_label.config(
            text=f"{current_time:.1f} / {self.total_time:.1f} 秒"
        )

        # 判断是否结束
        if (self.event_index >= len(self.events) and
            current_time > self.total_time):
            # 所有事件播放完毕，等待 2 秒后结束
            self._finish()
            return

        # 继续定时检查（10ms 后）
        self.root.after(10, self._tick)

    def _stop(self):
        """手动停止播放"""
        self.is_playing = False
        self.sound_engine.stop_all()
        self.popup_manager.close_all()
        self.status_label.config(text="已停止")
        self.root.after(1000, self.root.quit)

    def _finish(self):
        """播放结束"""
        self.is_playing = False
        self.sound_engine.stop_all()
        self.popup_manager.close_all()
        self.status_label.config(text="播放完毕！")
        self.progress_bar.config(width=440)
        # 3 秒后关闭程序
        self.root.after(3000, self.root.quit)


# ============================================================
# 第九部分：主程序入口
# ============================================================

def main():
    """主程序入口函数"""
    print()
    print("=" * 60)
    print("  《人是猫》弹窗音乐演奏器 v1")
    print("  用 Windows 系统声音演奏 MIDI 伴奏")
    print("=" * 60)
    print()

    # 第一步：从 MIDI 分析 JSON 构建事件列表
    events = build_events(MIDI_JSON_PATH)

    if not events:
        print("错误：没有找到任何事件！")
        return

    # 第二步：创建播放器并运行
    player = Player(events)
    player.run()


# ============================================================
# 程序入口
# ============================================================

if __name__ == "__main__":
    main()
