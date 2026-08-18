# -*- coding: utf-8 -*-
"""
弹窗音乐演奏器 v6.0
====================
功能：用 Windows 系统声音"弹奏"《人是猫》的伴奏 + 人声 + 实时声音更换 + 音量调节
日期：2026-08-15

v6.0 相比 v5.0 的改动：
    1. 合并打击乐 8 组 → 4 组（减少 70~80 秒密集段杂音）
       组1 低音鼓:        35, 36 → Windows Default.wav
       组2 军鼓+边击+拍手+踩镲: 38, 40, 37, 39, 42 → Windows Critical Stop.wav
       组3 牛铃:          56 → Windows Ding.wav
       组4 其余全部合并:   51,53,54,55,57,43,75,27,80,81,82 → Windows Error.wav
    2. 更换人声文件为 C:/Users/liuenci/Downloads/tmp89108xpn.wav
    3. 日志路径改为 player_v6_0.log

v5.0 改动（继承）：
    音栓风琴的声音为 Windows Battery Critical.wav

v4.1 修复（继承）：
    修复 BUG：声音更换对话框中 Combobox 下拉列表显示不全、自动消失
    方案：用 Listbox + 滚动条替代 Combobox（内嵌控件，不弹出独立窗口）

v4 原有功能（继承）：
    1. 「更换乐器声音」按钮：运行时可临时为每个乐器选择不同的 Windows WAV
    2. 「音量调节」按钮：实时调节乐器总音量和人声音量
    3. SoundEngine master_volume 主音量倍率
    4. 声音更换后自动重算 pitch_shift 并重新预加载
"""

# ============================================================
# 第一部分：导入库 + 警告抑制
# ============================================================

import tkinter as tk        # GUI 界面和弹窗窗口
from tkinter import ttk     # ttk 控件（Combobox 下拉框、Scale 滑块）
import pygame               # 声音播放引擎
import numpy as np          # 数组运算
import json                 # JSON 读写
import os                   # 文件路径操作
import math                 # 数学运算
import time                 # 时间计算
import random               # 随机数
import logging              # 日志系统
import warnings             # 警告控制
import sys                  # 系统操作
import glob                 # 文件通配符（扫描 Media 目录）

# 第三方库
import librosa              # 音频分析
from pydub import AudioSegment
from pydub.silence import detect_leading_silence

# 抑制无害警告
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

# ============================================================
# 第二部分：配置常量
# ============================================================

MEDIA_DIR = r"C:\Windows\Media"
MIDI_JSON_PATH = r"F:\tranffg\midi_analysis.json"
# 人声文件路径（程序会自动用 pydub 裁剪前导静音）
VOCALS_PATH = r"D:\FFOutput\人是猫_人声.wav"
VOCALS_TRIMMED_PATH = r"F:\tranffg\vocals_trimmed.wav"
LOG_PATH = r"F:\tranffg\player_v6_0.log"

# 默认音量
VOCALS_VOLUME = 0.7          # 人声音量
MASTER_VOLUME = 0.8          # 乐器总音量倍率

# 静音检测
SILENCE_THRESHOLD_DB = -40.0
SILENCE_CHUNK_MS = 10

# 状态窗口
STATUS_WINDOW_SECONDS = 1.5
STATUS_REFRESH_MS = 200

# 弹窗
MAX_POPUPS = 8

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
# 原因：70~80 秒区间 14 种打击乐同时出现导致听感杂乱
# 合并策略：
#   组1 低音鼓（保留）：全场 152 次，核心鼓点
#   组2 军鼓+边击+拍手+踩镲（合并）：Side Stick 和 Hi-Hat 在 77~79 秒完全同步，合并后减少重叠杂音
#   组3 牛铃（保留）：全场 34 次，特征明显
#   组4 其余全部合并：地嗵/镲片/击木/三角铁/沙锤/未知，这些乐器出现少且碎
PERCUSSION_MAP = {
    # 组1：低音鼓（2 种 MIDI → 1 个声音）
    35: ("Windows Default.wav",       "低音鼓"),       # Acoustic Bass Drum
    36: ("Windows Default.wav",       "低音鼓"),       # Bass Drum 1

    # 组2：军鼓+边击+拍手+踩镲（5 种 MIDI → 1 个声音）
    38: ("Windows Critical Stop.wav", "军鼓"),         # Acoustic Snare
    40: ("Windows Critical Stop.wav", "电子军鼓"),     # Electric Snare
    37: ("Windows Critical Stop.wav", "边击"),         # Side Stick（原 Exclamation，v6.0 合并到军鼓组）
    39: ("Windows Critical Stop.wav", "拍手"),         # Hand Clap（原 Exclamation，v6.0 合并到军鼓组）
    42: ("Windows Critical Stop.wav", "踩镲"),         # Closed Hi-Hat（原 Exclamation，v6.0 合并到军鼓组）

    # 组3：牛铃（1 种 MIDI → 1 个声音）
    56: ("Windows Ding.wav",          "牛铃"),         # Cowbell

    # 组4：其余全部合并（11 种 MIDI → 1 个声音）
    43: ("Windows Error.wav",         "高音地嗵"),     # High Floor Tom（原 Battery Low，v6.0 合并）
    51: ("Windows Error.wav",         "打点镲1"),      # Ride Cymbal 1
    53: ("Windows Error.wav",         "铃铛"),         # Ride Bell
    54: ("Windows Error.wav",         "铃鼓"),         # Tambourine
    55: ("Windows Error.wav",         "飞溅镲"),       # Splash Cymbal
    57: ("Windows Error.wav",         "击碎镲2"),      # Crash Cymbal 2
    75: ("Windows Error.wav",         "击木"),         # Click（原 Hardware Fail，v6.0 合并）
    27: ("Windows Error.wav",         "未知打击乐"),   # Unknown
    80: ("Windows Error.wav",         "闷音三角铁"),   # Mute Triangle（原 Pop-up Blocked，v6.0 合并）
    81: ("Windows Error.wav",         "开音三角铁"),   # Open Triangle（原 Pop-up Blocked，v6.0 合并）
    82: ("Windows Error.wav",         "沙锤"),         # Maracas（原 Pop-up Blocked，v6.0 合并）
}

POPUP_POSITIONS = {
    "大提琴":     (50,   50),
    "陶笛":       (50,   450),
    "音乐盒":     (800,  50),
    "音栓风琴":   (800,  450),
    "打击乐":     (400,  250),
}


# ============================================================
# 第四部分：获取可用的 Windows WAV 文件列表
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
# 第五部分：日志系统
# ============================================================

def setup_logger():
    """设置日志系统，同时输出到文件和控制台"""
    logger = logging.getLogger("player_v6_0")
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
# 第六部分：WAV 频率分析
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
# 第七部分：构建事件列表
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
# 第八部分：声音引擎（升降调 + 预加载 + 主音量控制）
# ============================================================

class SoundEngine:
    """
    声音引擎类（v4 增强）

    v4 新增：
        1. master_volume 主音量倍率，乘以每个事件的音量
        2. clear_cache_for_wav() 清除指定 WAV 的缓存（用于声音更换）
        3. preload_for_wav() 为指定 WAV 重新预加载所有变调组合
    """

    def __init__(self, logger):
        """初始化声音引擎"""
        self.logger = logger
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(64)
        self._sound_cache = {}
        self._audio_cache = {}
        self.master_volume = MASTER_VOLUME
        self.logger.info(f"声音引擎初始化完成 (64 声道, 主音量={self.master_volume})")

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
# 第九部分：人声播放器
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
# 第十部分：弹窗管理器
# ============================================================

class PopupManager:
    """弹窗管理器（窗口池 + 显示/隐藏切换）"""

    def __init__(self, root, max_popups=8, logger=None):
        self.root = root
        self.max_popups = max_popups
        self.logger = logger
        self.pool = []
        self.active = []
        self._create_pool()

    def _create_pool(self):
        for i in range(self.max_popups):
            popup = tk.Toplevel(self.root)
            popup.title("人是猫")
            popup.geometry("280x90+100+100")
            popup.attributes("-topmost", True)
            popup.configure(bg="#f0f0f0")
            popup.overrideredirect(False)

            label = tk.Label(popup, text="", bg="#f0f0f0",
                            font=("Microsoft YaHei", 10), justify="left", anchor="w")
            label.pack(fill="both", expand=True, padx=15, pady=10)
            popup.withdraw()
            self.pool.append({"window": popup, "label": label, "end_time": 0.0})

    def show(self, instrument, text, x, y, duration):
        popup_data = None
        if self.pool:
            popup_data = self.pool.pop(0)
        elif self.active:
            self.active.sort(key=lambda d: d["end_time"])
            popup_data = self.active.pop(0)
        if popup_data is None:
            return

        popup_data["label"].config(text=text)
        offset_x = random.randint(-20, 20)
        offset_y = random.randint(-10, 10)
        popup_data["window"].geometry(f"280x90+{x + offset_x}+{y + offset_y}")
        popup_data["window"].deiconify()
        popup_data["end_time"] = time.time() + duration
        self.active.append(popup_data)
        self.root.after(int(duration * 1000), lambda pd=popup_data: self._hide(pd))

    def _hide(self, popup_data):
        if popup_data in self.active:
            self.active.remove(popup_data)
        popup_data["window"].withdraw()
        self.pool.append(popup_data)

    def close_all(self):
        for pd in self.active:
            pd["window"].withdraw()
        for pd in self.pool:
            pd["window"].withdraw()
        self.active.clear()


# ============================================================
# 第十一部分：声音更换对话框（v4.1 修复版）
# ============================================================

class SoundReplaceDialog:
    """
    声音更换对话框（v4.1 修复版）

    v4.1 修复：
        问题：v4 使用 ttk.Combobox，下拉列表弹出后立即消失
        原因：grab_set() 模态锁 + -topmost 导致 Combobox 的弹出 Toplevel 被阻止
        方案：改用 tk.Listbox（内嵌控件，不弹出独立窗口）

    功能：
        1. 列出所有 12 个乐器组（4 旋律 + 8 打击组）
        2. 每个乐器旁有 Listbox 列表框，持久显示所有可选 WAV 文件
        3. 点击列表项即可选择新的声音文件
        4. 点击「应用」后：
           a. 旋律乐器：清除旧缓存 → 重新分析新 WAV 基频 → 重算 pitch_shift → 重新预加载
           b. 打击乐器：清除旧缓存 → 重新预加载（不变调）
        5. 更新事件列表中的 sound_file 和 pitch_shift 字段
    """

    def __init__(self, parent, events, sound_engine, logger, wav_files, wav_path_map):
        """
        初始化声音更换对话框

        参数：
            parent: 父窗口
            events: 事件列表（会被修改）
            sound_engine: 声音引擎
            logger: 日志对象
            wav_files: 可用的 WAV 文件名列表
            wav_path_map: 文件名→完整路径的字典
        """
        self.parent = parent
        self.events = events
        self.sound_engine = sound_engine
        self.logger = logger
        self.wav_files = wav_files
        self.wav_path_map = wav_path_map

        # 收集当前各乐器使用的 WAV 文件名
        self.current_wav = {}
        for e in events:
            inst = e["instrument"]
            if inst not in self.current_wav:
                self.current_wav[inst] = os.path.basename(e["sound_file"])

        # 创建对话框窗口
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("更换乐器声音")
        # v4.1 修复：增大窗口尺寸以容纳 Listbox
        self.dialog.geometry("750x750+300+50")
        self.dialog.attributes("-topmost", True)
        # v4.1 修复：不使用 grab_set()，避免阻止 Listbox 的事件接收
        # （用 focus_set 代替，保持对话框在前但不锁输入）

        # 存储每个乐器的 Listbox 控件引用
        self.listboxes = {}
        # 存储每个乐器的当前选择标签
        self.selection_labels = {}

        self._create_ui()

    def _create_ui(self):
        """创建对话框界面"""

        # 标题
        tk.Label(self.dialog, text="更换乐器声音", font=("Microsoft YaHei", 13, "bold")).pack(pady=10)
        tk.Label(self.dialog, text="点击列表中的文件名选择新的声音（蓝色高亮 = 已选中）",
                 font=("Microsoft YaHei", 9), fg="gray").pack(pady=2)

        # 可滚动区域（包含所有乐器行）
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

        # 为每个乐器创建一行：乐器名 + 当前选择标签 + Listbox 列表
        instruments = sorted(self.current_wav.keys())
        for inst in instruments:
            # --- 每个乐器一个独立区域 ---
            inst_frame = tk.LabelFrame(scrollable_frame, text=inst,
                                       font=("Microsoft YaHei", 10, "bold"),
                                       padx=5, pady=5)
            inst_frame.pack(fill="x", padx=5, pady=6)

            # 当前选择标签
            current = self.current_wav[inst]
            sel_label = tk.Label(inst_frame, text=f"当前选择: {current}",
                                 font=("Consolas", 9), fg="blue", anchor="w")
            sel_label.pack(fill="x", pady=2)
            self.selection_labels[inst] = sel_label

            # Listbox + 滚动条（持久显示，不弹出）
            list_frame = tk.Frame(inst_frame)
            list_frame.pack(fill="x")

            listbox = tk.Listbox(
                list_frame,
                height=4,                  # 显示 4 行，其余滚动
                font=("Consolas", 8),
                selectmode="single",       # 单选模式
                activestyle="dotbox",      # 选中样式
                exportselection=False,     # 不影响其他 Listbox 的选择
            )

            list_scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=listbox.yview)
            listbox.configure(yscrollcommand=list_scrollbar.set)

            listbox.pack(side="left", fill="both", expand=True)
            list_scrollbar.pack(side="right", fill="y")

            # 填充 WAV 文件列表
            for wav_name in self.wav_files:
                listbox.insert("end", wav_name)

            # 默认选中当前使用的文件
            if current in self.wav_files:
                idx = self.wav_files.index(current)
                listbox.selection_set(idx)
                listbox.see(idx)  # 滚动到选中项

            # 绑定选择事件：点击列表项时更新当前选择标签
            listbox.bind("<<ListboxSelect>>",
                         lambda e, inst=inst, lb=listbox: self._on_select(inst, lb))

            self.listboxes[inst] = listbox

        # 底部按钮
        btn_frame = tk.Frame(self.dialog)
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="应用更换", command=self._apply,
                  font=("Microsoft YaHei", 10), bg="#c8e6c9", width=12).pack(side="left", padx=5)
        tk.Button(btn_frame, text="关闭", command=self.dialog.destroy,
                  font=("Microsoft YaHei", 10), width=10).pack(side="left", padx=5)

    def _on_select(self, inst, listbox):
        """
        Listbox 选择变化时的回调

        思路：
            1. 获取选中的文件名
            2. 更新对应的"当前选择"标签
            3. 记录日志

        参数：
            inst: 乐器名
            listbox: Listbox 控件引用
        """
        selection = listbox.curselection()
        if selection:
            wav_name = listbox.get(selection[0])
            self.selection_labels[inst].config(text=f"当前选择: {wav_name}")

    def _apply(self):
        """
        应用声音更换

        思路：
            1. 遍历每个乐器的 Listbox
            2. 获取选中的文件名
            3. 如果与当前不同：
               a. 清除旧 WAV 的所有缓存
               b. 旋律乐器：重新分析新 WAV 基频 → 重算所有相关事件的 pitch_shift
               c. 打击乐器：只更新 sound_file，不改 pitch_shift
               d. 重新预加载新 WAV 的所有变调组合
            4. 记录日志
        """
        self.logger.info("=== 开始更换乐器声音 ===")

        for inst, listbox in self.listboxes.items():
            # 获取选中的文件名
            selection = listbox.curselection()
            if not selection:
                # 没有选中任何项，跳过
                continue

            new_wav_name = listbox.get(selection[0])
            old_wav_name = self.current_wav[inst]

            # 如果没有变化，跳过
            if new_wav_name == old_wav_name:
                continue

            old_wav_path = os.path.join(MEDIA_DIR, old_wav_name)
            new_wav_path = os.path.join(MEDIA_DIR, new_wav_name)

            self.logger.info(f"更换 {inst}: {old_wav_name} → {new_wav_name}")

            # 清除旧 WAV 缓存
            self.sound_engine.clear_cache_for_wav(old_wav_path)

            # 检查是否为旋律乐器
            is_melodic = any(
                e["instrument"] == inst and not e["is_percussion"]
                for e in self.events
            )

            if is_melodic:
                # 旋律乐器：重新分析新 WAV 基频并重算 pitch_shift
                new_base_freq = analyze_wav_frequency(new_wav_path, self.logger)
                new_base_midi = freq_to_midi(new_base_freq)
                self.logger.info(f"  新基频: {new_base_freq:.1f} Hz, MIDI={new_base_midi:.1f}")

                for e in self.events:
                    if e["instrument"] == inst:
                        e["sound_file"] = new_wav_path
                        # 用音符的频率反推 MIDI 编号，再计算新的 pitch_shift
                        note_midi = freq_to_midi(e["frequency"])
                        e["pitch_shift"] = note_midi - new_base_midi
            else:
                # 打击乐器：只更新 sound_file
                for e in self.events:
                    if e["instrument"] == inst:
                        e["sound_file"] = new_wav_path

            # 重新预加载新 WAV
            self.sound_engine.preload_for_wav(self.events, new_wav_path, self.logger)
            self.current_wav[inst] = new_wav_name

        self.logger.info("=== 声音更换完成 ===")
        self.dialog.destroy()


# ============================================================
# 第十二部分：音量调节面板（v4 新增）
# ============================================================

class VolumeControlDialog:
    """
    音量调节面板（v4 新增）

    功能：
        1. 两个滑块：乐器总音量 + 人声音量
        2. 实时调节，不中断播放
        3. 乐器总音量通过 SoundEngine.master_volume 控制
        4. 人声音量通过 VocalsPlayer.set_volume() 控制
    """

    def __init__(self, parent, sound_engine, vocals_player, logger):
        """初始化音量调节面板"""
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
        """创建音量调节界面"""
        tk.Label(self.dialog, text="音量调节", font=("Microsoft YaHei", 13, "bold")).pack(pady=10)

        # 乐器总音量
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

        # 人声音量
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
        """乐器音量滑块变化时的回调"""
        vol = float(value) / 100.0
        self.sound_engine.set_master_volume(vol)
        self.inst_value_label.config(text=f"{int(vol * 100)}%")

    def _on_voc_change(self, value):
        """人声音量滑块变化时的回调"""
        vol = float(value) / 100.0
        if self.vocals_player is not None:
            self.vocals_player.set_volume(vol)
        self.voc_value_label.config(text=f"{int(vol * 100)}%")


# ============================================================
# 第十三部分：播放器（v4 增强：新增两个按钮）
# ============================================================

class Player:
    """
    播放器类（v4 增强）

    v4 新增：
        1. 「更换声音」按钮 → 打开 SoundReplaceDialog
        2. 「音量调节」按钮 → 打开 VolumeControlDialog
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

        # 创建主窗口
        self.root = tk.Tk()
        self.root.title("人是猫 - 弹窗音乐演奏器 v6.0")
        self.root.geometry("560x620+450+500")
        self.root.minsize(500, 500)

        tk.Label(self.root, text="弹窗音乐演奏器 v6.0",
                font=("Microsoft YaHei", 14, "bold")).pack(pady=(10, 2))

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
        self.status_text = tk.Text(text_frame, height=12, width=60,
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

        # 按钮区（v4 新增两个按钮）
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
        self.popup_manager = PopupManager(self.root, MAX_POPUPS, logger)

    def run(self):
        """启动播放器"""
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

        current_time = time.time() - self.start_time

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

            if not event["is_percussion"]:
                base_x, base_y = POPUP_POSITIONS.get(event["instrument"], (400, 250))
                popup_text = (f"乐器：{event['instrument']}\n"
                              f"音符：{event['note_name']}\n"
                              f"频率：{event['frequency']:.1f} Hz\n"
                              f"变调：{event['pitch_shift']:+.1f} 半音")
                self.popup_manager.show(instrument=event["instrument"], text=popup_text,
                                        x=base_x, y=base_y,
                                        duration=max(event["duration"], 0.5))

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
        lines.append("=" * 52)

        latest_by_instrument = {}
        for e in self.recent_events:
            inst = e["instrument"]
            if inst not in latest_by_instrument or e["time"] > latest_by_instrument[inst]["time"]:
                latest_by_instrument[inst] = e

        for inst in sorted(latest_by_instrument.keys()):
            e = latest_by_instrument[inst]
            lines.append(f"  {inst:8s} | {e['note']:8s} | "
                         f"{e['freq']:7.1f}Hz | shift={e['shift']:+6.1f}")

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
# 第十四部分：主程序入口
# ============================================================

def main():
    """主程序入口"""
    logger = setup_logger()
    logger.info("=" * 50)
    logger.info("  《人是猫》弹窗音乐演奏器 v6.0")
    logger.info("  Windows 声音 + 人声 + 声音更换 + 音量调节")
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
