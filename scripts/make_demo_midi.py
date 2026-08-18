# -*- coding: utf-8 -*-
"""
生成内置演示曲（原创、无版权）
================================
- 旋律：C 大调五声音阶（C D E G A）固定种子随机游走 → 算法原创，无任何版权归属
- 3 个旋律声部（Music Box / Cello / Ocarina）+ 通道9 轻打击乐
- 时长约 12 秒，输出 data/demo/demo.mid

用法:
    python scripts\\make_demo_midi.py
生成后运行:
    python tools\\midi_analyzer.py data\\demo\\demo.mid data\\demo\\demo_analysis.json
（开源仓库中 demo.mid 与 demo_analysis.json 均随代码一起提交，无版权问题）
"""

import random
from pathlib import Path

import mido

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "demo"
OUT_MID = OUT_DIR / "demo.mid"
TICKS = 96                      # 每拍 96 tick
BPM = 120                       # 每拍 0.5 秒
BEAT_TICKS = TICKS

random.seed(20260816)           # 固定种子：每次生成结果一致（可复现）

# 五声音阶（C4 起两个八度）——C D E G A
PENTA = [60, 62, 64, 67, 69, 72, 74, 76, 79, 81]


def build_melodic_events(start_sec, bars, octave_shift, note_prob=0.85):
    """生成一条旋律声部的事件列表 [(起始秒, 时长秒, 音高, 力度)]"""
    events = []
    t = start_sec
    cur = 4                       # 五声音阶游走索引（中间起步）
    step_sec = 0.25               # 八分音符 0.25 秒
    total = int(bars * 4 / 0.5 * 2)   # 每小节 4 拍 × 2 个八分 = 8 步/小节
    for _ in range(int(bars * 8)):
        if random.random() < note_prob:
            step = random.choice([-2, -1, -1, 1, 1, 2])
            cur = max(0, min(len(PENTA) - 1, cur + step))
            dur = random.choice([0.25, 0.25, 0.5])     # 八分或四分
            events.append((t, dur, PENTA[cur] + octave_shift,
                           random.randint(80, 110)))
        t += step_sec
    return events


def build_percussion_events(start_sec, bars):
    """通道 9 轻打击乐：每拍一下，低音鼓/军鼓交替 + 偶尔牛铃"""
    events = []
    t = start_sec
    n = int(bars * 4)
    for i in range(n):
        if i % 4 in (0, 2):
            note = 35            # 低音鼓
        elif i % 4 == 1:
            note = 38            # 军鼓
        else:
            note = 56 if random.random() < 0.3 else 42   # 牛铃或踩镲
        events.append((t, 0.12, note, random.randint(70, 95)))
        t += 0.5
    return events


def add_track(mid, events, program, channel, name, is_drum=False):
    """把事件列表写入一条音轨（绝对时间 → delta tick）"""
    track = mido.MidiTrack()
    track.append(mido.MetaMessage("track_name", name=name, time=0))
    if not is_drum:
        track.append(mido.Message("program_change", program=program,
                                  channel=channel, time=0))
    sorted_events = sorted(events, key=lambda e: e[0])
    last_tick = 0
    for start_sec, dur_sec, note, vel in sorted_events:
        start_tick = int(round(start_sec * 2 * BEAT_TICKS))   # 120BPM：每秒 2 拍
        delta = max(0, start_tick - last_tick)
        track.append(mido.Message("note_on", note=note, velocity=vel,
                                  channel=channel, time=delta))
        dur_tick = max(int(round(dur_sec * 2 * BEAT_TICKS)), 1)
        track.append(mido.Message("note_off", note=note, velocity=0,
                                  channel=channel, time=dur_tick))
        last_tick = start_tick + dur_tick
    mid.tracks.append(track)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mid = mido.MidiFile(type=1, ticks_per_beat=TICKS)

    # 第 0 轨：速度
    tempo = mido.MidiTrack()
    tempo.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
    mid.tracks.append(tempo)

    bars = 6                       # 6 小节 = 12 秒
    # 三个旋律声部（GM 乐器编号与 MELODIC_MAP 完全一致，播放器可直用）
    add_track(mid, build_melodic_events(0.0, bars, 0, 0.85), 10, 0, "Music Box")   # 音乐盒
    add_track(mid, build_melodic_events(0.5, bars, -12, 0.35), 42, 1, "Cello")    # 大提琴(低八度)
    add_track(mid, build_melodic_events(1.0, bars, 12, 0.30), 79, 2, "Ocarina")   # 陶笛(高八度)
    add_track(mid, build_percussion_events(0.0, bars), 0, 9, "Demo Drums",
              is_drum=True)

    mid.save(str(OUT_MID))
    print(f"演示曲已生成: {OUT_MID}")
    print("下一步: python tools\\midi_analyzer.py "
          "data\\demo\\demo.mid data\\demo\\demo_analysis.json")


if __name__ == "__main__":
    main()
