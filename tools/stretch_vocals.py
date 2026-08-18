# -*- coding: utf-8 -*-
"""
方案 A：时间拉伸
将人声从 129.580 秒拉伸到 131.360 秒（匹配 MIDI 时长）
不改变音高，只改变速度
"""
import numpy as np
import librosa
import soundfile as sf
import os
import json
from pathlib import Path

# 路径重构：项目根目录（tools/ 的上一级）
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
ASSETS_DIR = PROJECT_ROOT / "assets"

# ============================================================
# 1. 读取 MIDI 时长
# ============================================================
print("=" * 70)
print("1. 读取 MIDI 时长")
print("=" * 70)

with open(str(DATA_DIR / "midi_analysis.json"), "r", encoding="utf-8") as f:
    midi_data = json.load(f)

midi_duration = midi_data["file_info"]["total_time_seconds"]
print(f"MIDI 时长: {midi_duration:.3f} 秒")

# ============================================================
# 2. 加载人声
# ============================================================
print("\n" + "=" * 70)
print("2. 加载人声 WAV")
print("=" * 70)

vocals_path = r"C:\Users\liuenci\Downloads\tmp89108xpn.wav"
y, sr = librosa.load(vocals_path, sr=None)
original_duration = len(y) / sr
print(f"人声路径: {vocals_path}")
print(f"采样率: {sr} Hz")
print(f"样本数: {len(y)}")
print(f"原始时长: {original_duration:.3f} 秒")

# ============================================================
# 3. 计算拉伸参数
# ============================================================
print("\n" + "=" * 70)
print("3. 拉伸参数计算")
print("=" * 70)

# librosa.effects.time_stretch(y, rate)
# rate > 1: 加速（时长变短）
# rate < 1: 减速（时长变长）
# 目标: 时长从 original_duration → midi_duration
# rate = original_duration / midi_duration
rate = original_duration / midi_duration
target_duration = original_duration / rate

print(f"原始时长:   {original_duration:.6f} 秒")
print(f"目标时长:   {midi_duration:.6f} 秒")
print(f"拉伸 rate:  {rate:.6f}")
print(f"验证: {original_duration:.6f} / {rate:.6f} = {original_duration / rate:.6f} 秒")
print(f"差值: {target_duration - midi_duration:+.6f} 秒")

# ============================================================
# 4. 执行时间拉伸
# ============================================================
print("\n" + "=" * 70)
print("4. 执行时间拉伸")
print("=" * 70)

print("正在拉伸...（可能需要 10~30 秒）")
y_stretched = librosa.effects.time_stretch(y, rate=rate)
stretched_duration = len(y_stretched) / sr

print(f"拉伸后样本数: {len(y_stretched)}")
print(f"拉伸后时长:   {stretched_duration:.6f} 秒")
print(f"与 MIDI 差值: {stretched_duration - midi_duration:+.6f} 秒")

# ============================================================
# 5. 保存拉伸后的人声
# ============================================================
print("\n" + "=" * 70)
print("5. 保存拉伸后的人声")
print("=" * 70)

output_path = str(ASSETS_DIR / "vocals" / "vocals_stretched.wav")

# 保存为 WAV（16-bit PCM）
sf.write(output_path, y_stretched, sr, subtype="PCM_16")
print(f"已保存: {output_path}")
print(f"文件大小: {os.path.getsize(output_path) / 1024 / 1024:.1f} MB")

# ============================================================
# 6. 验证保存的文件
# ============================================================
print("\n" + "=" * 70)
print("6. 验证保存的文件")
print("=" * 70)

y_check, sr_check = librosa.load(output_path, sr=None)
print(f"采样率: {sr_check} Hz")
print(f"时长: {len(y_check) / sr_check:.6f} 秒")
print(f"与 MIDI 差值: {len(y_check) / sr_check - midi_duration:+.6f} 秒")

# ============================================================
# 7. 裁剪静音并保存最终版本
# ============================================================
print("\n" + "=" * 70)
print("7. 裁剪前导静音并保存最终版本")
print("=" * 70)

from pydub import AudioSegment
from pydub.silence import detect_leading_silence

audio = AudioSegment.from_wav(output_path)
leading = detect_leading_silence(audio, silence_threshold=-40.0, chunk_size=10)
trailing_audio = audio.reverse()
trailing = detect_leading_silence(trailing_audio, silence_threshold=-40.0, chunk_size=10)

print(f"前导静音: {leading} ms ({leading/1000:.3f} 秒)")
print(f"尾部静音: {trailing} ms ({trailing/1000:.3f} 秒)")

trimmed = audio[leading:len(audio) - trailing] if trailing > 0 else audio[leading:]
final_path = str(ASSETS_DIR / "vocals" / "vocals_final.wav")
trimmed.export(final_path, format="wav")
print(f"已保存最终版: {final_path}")
print(f"最终时长: {len(trimmed) / 1000:.3f} 秒")
print(f"与 MIDI 差值: {len(trimmed) / 1000 - midi_duration:+.3f} 秒")

print("\n" + "=" * 70)
print("完成！")
print("=" * 70)
print(f"原始人声:  {vocals_path}")
print(f"  时长: {original_duration:.3f} 秒")
print(f"最终人声:  {final_path}")
print(f"  时长: {len(trimmed) / 1000:.3f} 秒")
print(f"MIDI:      {midi_duration:.3f} 秒")
print(f"最终差值:  {len(trimmed) / 1000 - midi_duration:+.3f} 秒")
