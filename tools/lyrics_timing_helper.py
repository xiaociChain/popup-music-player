# -*- coding: utf-8 -*-
"""
歌词打点助手 — 边听边按空格，生成精确时间戳的 LRC 文件
========================================================
用途：为《人是猫》的歌词生成与演唱同步的 [mm:ss.xx] 时间戳。

用法（在项目根目录 F:\\tranffg 下运行）:
    python tools\\lyrics_timing_helper.py

【正确打点姿势】
    屏幕上的 "->" 箭头指向"当前待打点的那一行"。
    当这一行的第一个字刚唱出来的瞬间，按 空格 —— 工具自动记录时间并
    跳到下一行。不是"听到哪个词就去找哪一行"，而是"箭头指哪行，就在
    哪行开口时按空格"。跟不上节奏时按 P 暂停、B 回退。

操作说明:
    空格 = 当前 -> 行开口瞬间打点（自动跳下一行）
    Backspace = 撤销上一行重新打点
    S = 跳过当前行（该行不写入 LRC）
    P = 暂停 / 继续
    Q = 提前结束并保存

输出:
    data/lyrics/人は猫.lrc（覆盖）

同步原理（与播放器一致）:
    - 本工具播放的是"裁剪后人声"（assets/vocals/vocals_trimmed.wav，
      即去掉开头 1.8 秒静音后的版本，与播放器实际播放的音频完全一致；
      若文件不存在会自动按播放器相同的 pydub 参数裁剪生成）。
    - 打点记录的时间 = 相对"人声第一个音"的秒数。
    - 播放器会用"第一个 MIDI 事件时间(约0.99s)"自动换算到音乐时间轴，
      因此这里打出的时间戳可以直接用，无需手动加偏移。
    - 人的反应一般慢 0.2~0.4 秒：如果播放时整体略晚于演唱，
      把播放器里的 LYRICS_OFFSET 设为 0.2~0.4（正值=提前显示）。
"""

import os
import sys
import time
from pathlib import Path

import msvcrt   # Windows 单键输入（不等待回车）

import pygame

ROOT = Path(__file__).resolve().parents[1]
TXT_PATH = ROOT / "data" / "lyrics" / "人は猫.txt"
LRC_PATH = ROOT / "data" / "lyrics" / "人は猫.lrc"
VOCALS_RAW_PATH = ROOT / "assets" / "vocals" / "人是猫_人声.wav"
VOCALS_TRIMMED_PATH = ROOT / "assets" / "vocals" / "vocals_trimmed.wav"


def ensure_trimmed_vocals():
    """
    V9.3：确保存在"裁剪后人声"。
    播放器播的是去掉前导静音（约 1.8 秒）的版本；如果工具播原始人声，
    打出的时间戳会整体晚 1.8 秒（此前 4 遍打点对不上的根本原因）。
    这里复用与播放器完全相同的 pydub 裁剪参数（-40dB / 10ms）。
    """
    if VOCALS_TRIMMED_PATH.exists():
        return True
    if not VOCALS_RAW_PATH.exists():
        return False
    print("裁剪后人声不存在，正在按播放器相同参数自动裁剪（约几秒）...")
    try:
        from pydub import AudioSegment
        from pydub.silence import detect_leading_silence
        audio = AudioSegment.from_wav(str(VOCALS_RAW_PATH))
        lead = detect_leading_silence(audio, silence_threshold=-40.0, chunk_size=10)
        trail = detect_leading_silence(audio.reverse(), silence_threshold=-40.0, chunk_size=10)
        trimmed = audio[lead:len(audio) - trail]
        trimmed.export(str(VOCALS_TRIMMED_PATH), format="wav")
        print(f"  已裁剪: 前导 {lead}ms / 尾部 {trail}ms → {VOCALS_TRIMMED_PATH.name}")
        return True
    except Exception as e:
        print(f"  自动裁剪失败: {e}")
        return False


def fmt(t):
    mm = int(t // 60)
    ss = t - mm * 60
    return f"[{mm:02d}:{ss:05.2f}]"


def read_key():
    """读取一个按键（不等待回车），没有按键时返回 ''"""
    if msvcrt.kbhit():
        ch = msvcrt.getwch()
        return ch
    return ""


def draw(lines, stamps, idx, now):
    os.system("cls")
    print("=" * 62)
    print(f" 歌词打点助手   已播放 {now:6.1f}s / 总行数 {len(lines)}")
    print("-" * 62)
    start = max(0, idx - 3)
    for i in range(start, min(idx + 4, len(lines))):
        mark = "->" if i == idx else "  "
        done = "✓" if stamps[i] is not None else " "
        print(f" {done} {mark} {i + 1:02d}. {lines[i]}")
    print("-" * 62)
    print(" 空格 = 当前'->'行第一个字开口的瞬间打点（自动跳下一行）")
    print(" Backspace=撤销 | S=跳过 | P=暂停 | Q=保存退出")


def main():
    if not TXT_PATH.exists():
        print(f"找不到歌词文件: {TXT_PATH}")
        return
    lines = [l.strip() for l in TXT_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not ensure_trimmed_vocals():
        print(f"找不到人声文件: {VOCALS_TRIMMED_PATH}（原始文件: {VOCALS_RAW_PATH}）")
        return

    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
    sound = pygame.mixer.Sound(str(VOCALS_TRIMMED_PATH))
    sound.set_volume(0.8)

    stamps = [None] * len(lines)
    idx = 0
    paused = False
    pause_at = 0.0

    print("=" * 62)
    print(f" 歌词打点助手（{len(lines)} 行）— 播放的是裁剪后人声，与播放器时间轴一致")
    print(" 按回车开始播放并计时")
    print("=" * 62)
    input()

    sound.play()
    t0 = time.perf_counter()
    try:
        while idx < len(lines):
            now = time.perf_counter() - t0
            draw(lines, stamps, idx, now)

            ch = read_key()
            if ch == " ":
                stamps[idx] = now
                idx += 1
            elif ch in ("\b", "\x08"):
                if idx > 0:
                    idx -= 1
                    stamps[idx] = None
            elif ch.lower() == "s":
                stamps[idx] = "SKIP"
                idx += 1
            elif ch.lower() == "p":
                if paused:
                    sound.unpause()
                    t0 = time.perf_counter() - pause_at   # 时间轴保持连续
                    paused = False
                else:
                    pause_at = time.perf_counter() - t0
                    sound.pause()
                    paused = True
            elif ch.lower() == "q":
                break
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    finally:
        sound.stop()

    # 保存
    out = []
    for i, s in enumerate(stamps):
        if s is None or s == "SKIP":
            continue
        out.append(f"{fmt(s)}{lines[i]}")
    LRC_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"\n已保存 {len(out)}/{len(lines)} 行 → {LRC_PATH}")
    print("运行: python src\\popup_player\\player_v9_3.py 查看同步效果")
    print("若整体略晚于演唱（人手反应延迟），把 player_v9_3.py 里的 LYRICS_OFFSET 设为 0.2~0.4")


if __name__ == "__main__":
    main()
