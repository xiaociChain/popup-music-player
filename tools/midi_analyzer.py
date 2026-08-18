# -*- coding: utf-8 -*-
"""
MIDI 分析脚本
====================
功能：解析 MIDI 文件，提取每个音轨的乐器、音符、时间、音高、持续时间等信息，
      输出为 JSON 文件，供用户查看后填写 Windows 声音映射表。

使用方法：
    python midi_analyzer.py "MIDI文件路径" "输出JSON路径"
    例如：
    python midi_analyzer.py MIDI文件.mid 输出.json
"""

import sys
import os
import json

# ============================================================
# 导入 MIDI 解析库
# ============================================================
import mido

# ============================================================
# GM（General MIDI）标准乐器名称表
# 0~127 号乐器，用于将 MIDI 中的 program_change 编号翻译为可读名称
# ============================================================
GM_INSTRUMENTS = [
    # 0-7: 钢琴类
    "Acoustic Grand Piano", "Bright Acoustic Piano", "Electric Grand Piano", "Honky-tonk Piano",
    "Electric Piano 1", "Electric Piano 2", "Harpsichord", "Clavinet",
    # 8-15: 色彩打击乐器类
    "Celesta", "Glockenspiel", "Music Box", "Vibraphone",
    "Marimba", "Xylophone", "Tubular Bells", "Dulcimer",
    # 16-23: 风琴类
    "Drawbar Organ", "Percussive Organ", "Rock Organ", "Church Organ",
    "Reed Organ", "Accordion", "Harmonica", "Tango Accordion",
    # 24-31: 吉他类
    "Acoustic Guitar (nylon)", "Acoustic Guitar (steel)", "Electric Guitar (jazz)", "Electric Guitar (clean)",
    "Electric Guitar (muted)", "Overdriven Guitar", "Distortion Guitar", "Guitar Harmonics",
    # 32-39: 贝斯类
    "Acoustic Bass", "Electric Bass (finger)", "Electric Bass (pick)", "Fretless Bass",
    "Slap Bass 1", "Slap Bass 2", "Synth Bass 1", "Synth Bass 2",
    # 40-47: 弦乐类
    "Violin", "Viola", "Cello", "Contrabass",
    "Tremolo Strings", "Pizzicato Strings", "Orch Harp", "Timpani",
    # 48-55: 合奏类
    "String Ensemble 1", "String Ensemble 2", "Synth Strings 1", "Synth Strings 2",
    "Choir Aahs", "Voice Oohs", "Synth Choir", "Orchestra Hit",
    # 56-63: 铜管类
    "Trumpet", "Trombone", "Tuba", "Muted Trumpet",
    "French Horn", "Brass Section", "Synth Brass 1", "Synth Brass 2",
    # 64-71: 簧片类
    "Soprano Sax", "Alto Sax", "Tenor Sax", "Baritone Sax",
    "Oboe", "English Horn", "Bassoon", "Clarinet",
    # 72-79: 管乐类
    "Piccolo", "Flute", "Recorder", "Pan Flute",
    "Blown Bottle", "Shakuhachi", "Whistle", "Ocarina",
    # 80-87: 合成器领奏类
    "Lead 1 (square)", "Lead 2 (sawtooth)", "Lead 3 (calliope)", "Lead 4 (chiff)",
    "Lead 5 (charang)", "Lead 6 (voice)", "Lead 7 (fifths)", "Lead 8 (bass + lead)",
    # 88-95: 合成器伴奏类
    "Pad 1 (new age)", "Pad 2 (warm)", "Pad 3 (polysynth)", "Pad 4 (choir)",
    "Pad 5 (bowed)", "Pad 6 (metallic)", "Pad 7 (halo)", "Pad 8 (sweep)",
    # 96-103: 合成器效果类
    "FX 1 (rain)", "FX 2 (soundtrack)", "FX 3 (crystal)", "FX 4 (atmosphere)",
    "FX 5 (brightness)", "FX 6 (goblins)", "FX 7 (echoes)", "FX 8 (sci-fi)",
    # 104-111: 民族乐器类
    "Sitar", "Banjo", "Shamisen", "Koto",
    "Kalimba", "Bag pipe", "Fiddle", "Shanai",
    # 112-119: 打击乐器类
    "Tinkle Bell", "Agogo", "Steel Drums", "Woodblock",
    "Taiko Drum", "Melodic Tom", "Synth Drum", "Reverse Cymbal",
    # 120-127: 声音效果类
    "Guitar Fret Noise", "Breath Noise", "Seashore", "Bird Tweet",
    "Telephone Ring", "Helicopter", "Applause", "Gunshot"
]

# ============================================================
# GM 打击乐器名称表（通道 10，即 MIDI 通道索引 9）
# 不同音符编号对应不同的打击乐器
# ============================================================
GM_PERCUSSION = {
    35: "Acoustic Bass Drum",    # 声学低音鼓
    36: "Bass Drum 1",           # 低音鼓 1
    37: "Side Stick",            # 边底鼓
    38: "Acoustic Snare",        # 声学军鼓
    39: "Hand Clap",             # 拍手声
    40: "Electric Snare",        # 电子军鼓
    41: "Low Floor Tom",         # 低音地嗵
    42: "Closed Hi-Hat",         # 闭合踩镲
    43: "High Floor Tom",        # 高音地嗵
    44: "Pedal Hi-Hat",          # 踏板踩镲
    45: "Low Tom",               # 低音嗵
    46: "Open Hi-Hat",           # 开放踩镲
    47: "Low-Mid Tom",           # 低中音嗵
    48: "Hi-Mid Tom",            # 高中音嗵
    49: "Crash Cymbal 1",        # 击碎镲 1
    50: "High Tom",              # 高音嗵
    51: "Ride Cymbal 1",         # 打点镲 1
    52: "Chinese Cymbal",        # 中国镲
    53: "Ride Bell",             # 铃铛
    54: "Tambourine",            # 铃鼓
    55: "Splash Cymbal",         # 飞溅镲
    56: "Cowbell",               # 牛铃
    57: "Crash Cymbal 2",        # 击碎镲 2
    58: "Vibraslap",             # 颤音 slap
    59: "Ride Cymbal 2",         # 打点镲 2
    60: "Hi Bongo",              # 高音邦戈鼓
    61: "Low Bongo",             # 低音邦戈鼓
    62: "Mute Hi Conga",         # 闷音高音康加鼓
    63: "Open Hi Conga",         # 开音高音康加鼓
    64: "Low Conga",             # 低音康加鼓
    65: "High Timbale",          # 高音天巴鼓
    66: "Low Timbale",           # 低音天巴鼓
    67: "High Agogo",            # 高音阿戈戈铃
    68: "Low Agogo",             # 低音阿戈戈铃
    69: "Cabasa",                # 卡巴萨沙锤
    70: "Maracas",               # 沙锤
    71: "Short Whistle",         # 短哨
    72: "Long Whistle",          # 长哨
    73: "Short Guiro",           # 短刮瓜
    74: "Long Guiro",            # 长刮瓜
    75: "Claves",                # 击木
    76: "Hi Wood Block",         # 高音木鱼
    77: "Low Wood Block",        # 低音木鱼
    78: "Mute Cuica",            # 闷音库伊卡鼓
    79: "Open Cuica",            # 开音库伊卡鼓
    80: "Mute Triangle",         # 闷音三角铁
    81: "Open Triangle",         # 开音三角铁
    82: "Shaker",                # 沙锤
    83: "Sleigh Bell",           # 雪橇铃
    84: "Tambourine (FX)",       # 铃鼓效果
    85: "Castanets",             # 响板
    86: "Mute Surdo",            # 闷音苏尔多鼓
    87: "Open Surdo",            # 开音苏尔多鼓
}


def midi_note_to_frequency(note):
    """
    将 MIDI 音符编号转换为频率（单位：Hz）
    基于十二平均律，A4 (MIDI 69) = 440 Hz
    公式：f = 440 x 2^((n - 69) / 12)
    """
    return round(440.0 * (2.0 ** ((note - 69) / 12.0)), 2)


def midi_note_to_name(note):
    """
    将 MIDI 音符编号转换为音名（如 C4, A#5 等）
    """
    note_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    octave = (note // 12) - 1
    name = note_names[note % 12]
    return f"{name}{octave}"


def analyze_midi(midi_file_path):
    """
    解析 MIDI 文件，提取所有音轨和音符信息

    返回结构：
    {
        "file_info": { 文件基本信息 },
        "tracks": [ 各音轨的详细信息，包含每个音符 ]
    }
    """

    # ---- 加载 MIDI 文件 ----
    mid = mido.MidiFile(midi_file_path)
    print(f"正在分析 MIDI 文件: {midi_file_path}")
    print(f"MIDI 类型: {mid.type}")
    print(f"每拍 tick 数: {mid.ticks_per_beat}")
    print(f"音轨数量: {len(mid.tracks)}")

    # ---- 解析全局 tempo（BPM）----
    # MIDI 中 tempo 以 meta 事件形式存储，可能随时间变化
    # 这里取第一个 tempo 事件作为全局 BPM
    tempo = 500000  # 默认 tempo（500000 微秒/拍 = 120 BPM）
    for msg in mid:
        if msg.type == 'set_tempo':
            tempo = msg.tempo
            break
    bpm = round(60000000 / tempo, 2)
    print(f"全局 BPM: {bpm}")

    # ---- 逐音轨解析 ----
    tracks_data = []

    for track_idx, track in enumerate(mid.tracks):
        print(f"\n--- 解析音轨 {track_idx}: {track.name} ---")

        # 跟踪当前时间（tick）和当前乐器
        current_tick = 0
        # 每个通道的乐器编号
        channel_instruments = {}
        # 每个通道的待关闭音符（note_on 等待对应的 note_off）
        # 格式: {(channel, note): {"start_tick": 开始时间, "velocity": 力度}}
        active_notes = {}
        # 已完成的音符列表
        completed_notes = []

        for msg in track:
            # 累加时间（delta time）
            current_tick += msg.time

            # ---- 处理 program_change（乐器变更）----
            if msg.type == 'program_change':
                channel_instruments[msg.channel] = msg.program

            # ---- 处理 note_on（音符开始）----
            # 注意：velocity=0 的 note_on 等同于 note_off（MIDI 标准）
            elif msg.type == 'note_on':
                if msg.velocity > 0:
                    # 音符开始
                    key = (msg.channel, msg.note)
                    active_notes[key] = {
                        "start_tick": current_tick,
                        "velocity": msg.velocity,
                        "channel": msg.channel
                    }
                else:
                    # velocity=0，等同于 note_off
                    key = (msg.channel, msg.note)
                    if key in active_notes:
                        note_data = active_notes.pop(key)
                        duration_tick = current_tick - note_data["start_tick"]
                        completed_notes.append({
                            "start_tick": note_data["start_tick"],
                            "duration_tick": duration_tick,
                            "midi_note": msg.note,
                            "velocity": note_data["velocity"],
                            "channel": msg.channel
                        })

            # ---- 处理 note_off（音符结束）----
            elif msg.type == 'note_off':
                key = (msg.channel, msg.note)
                if key in active_notes:
                    note_data = active_notes.pop(key)
                    duration_tick = current_tick - note_data["start_tick"]
                    completed_notes.append({
                        "start_tick": note_data["start_tick"],
                        "duration_tick": duration_tick,
                        "midi_note": msg.note,
                        "velocity": note_data["velocity"],
                        "channel": note_data["channel"]
                    })

        # ---- 处理未关闭的音符（持续到音轨结束）----
        for key, note_data in active_notes.items():
            duration_tick = current_tick - note_data["start_tick"]
            completed_notes.append({
                "start_tick": note_data["start_tick"],
                "duration_tick": duration_tick,
                "midi_note": key[1],
                "velocity": note_data["velocity"],
                "channel": key[0]
            })

        # ---- 跳过没有音符的空音轨 ----
        if len(completed_notes) == 0:
            print(f"  音轨 {track_idx} 无音符，跳过")
            continue

        # ---- 确定该音轨的主要通道和乐器 ----
        # 统计每个通道的音符数量，取最多的通道作为该音轨的主通道
        channel_note_counts = {}
        for note in completed_notes:
            ch = note["channel"]
            channel_note_counts[ch] = channel_note_counts.get(ch, 0) + 1

        main_channel = max(channel_note_counts, key=channel_note_counts.get)
        is_percussion = (main_channel == 9)  # MIDI 通道 10（索引 9）是打击乐器

        # 获取乐器名称
        if is_percussion:
            instrument_name = "Percussion Kit (打击乐套件)"
            instrument_id = -1  # 打击乐没有固定 program
        else:
            instrument_id = channel_instruments.get(main_channel, 0)
            instrument_name = GM_INSTRUMENTS[instrument_id] if instrument_id < 128 else f"Unknown ({instrument_id})"

        print(f"  乐器: {instrument_name} (ID: {instrument_id})")
        print(f"  通道: {main_channel} (打击乐: {is_percussion})")
        print(f"  音符数: {len(completed_notes)}")

        # ---- 将 tick 转换为秒 ----
        # 使用 mido 内置的 tick2second 函数
        notes_with_time = []
        for note in completed_notes:
            start_sec = round(mido.tick2second(note["start_tick"], mid.ticks_per_beat, tempo), 4)
            duration_sec = round(mido.tick2second(note["duration_tick"], mid.ticks_per_beat, tempo), 4)

            # 音高信息
            midi_note = note["midi_note"]
            note_name = midi_note_to_name(midi_note)
            frequency_hz = midi_note_to_frequency(midi_note)

            # 打击乐名称
            if is_percussion:
                percussion_name = GM_PERCUSSION.get(midi_note, f"Unknown Percussion ({midi_note})")
            else:
                percussion_name = None

            notes_with_time.append({
                "start_time_sec": start_sec,         # 开始时间（秒）
                "duration_sec": duration_sec,         # 持续时间（秒）
                "midi_note": midi_note,              # MIDI 音符编号（0-127）
                "note_name": note_name,              # 音名（如 C4, A#5）
                "frequency_hz": frequency_hz,        # 频率（Hz）
                "velocity": note["velocity"],        # 力度（0-127）
                "channel": note["channel"],          # MIDI 通道
                "percussion_name": percussion_name   # 打击乐名称（非打击乐为 null）
            })

        # ---- 按开始时间排序 ----
        notes_with_time.sort(key=lambda x: x["start_time_sec"])

        # ---- 计算音域范围 ----
        if notes_with_time:
            min_note = min(n["midi_note"] for n in notes_with_time)
            max_note = max(n["midi_note"] for n in notes_with_time)
            min_freq = midi_note_to_frequency(min_note)
            max_freq = midi_note_to_frequency(max_note)
            print(f"  音域: {midi_note_to_name(min_note)} ({min_freq} Hz) ~ "
                  f"{midi_note_to_name(max_note)} ({max_freq} Hz)")

        # ---- 组装音轨数据 ----
        track_data = {
            "track_index": track_idx,
            "track_name": track.name if track.name else f"Track {track_idx}",
            "instrument_id": instrument_id,
            "instrument_name": instrument_name,
            "is_percussion": is_percussion,
            "channel": main_channel,
            "note_count": len(notes_with_time),
            "note_range": {
                "min_note": midi_note_to_name(min_note) if notes_with_time else None,
                "max_note": midi_note_to_name(max_note) if notes_with_time else None,
                "min_frequency_hz": min_freq if notes_with_time else None,
                "max_frequency_hz": max_freq if notes_with_time else None
            },
            "notes": notes_with_time
        }

        tracks_data.append(track_data)

    # ---- 计算总时长 ----
    # 遍历所有音符取最大结束时间
    max_end_time = 0
    for track_data in tracks_data:
        for note in track_data["notes"]:
            end_time = note["start_time_sec"] + note["duration_sec"]
            if end_time > max_end_time:
                max_end_time = end_time

    # ---- 组装最终结果 ----
    result = {
        "file_info": {
            "file_name": os.path.basename(midi_file_path),
            "file_path": midi_file_path,
            "midi_type": mid.type,
            "ticks_per_beat": mid.ticks_per_beat,
            "tempo_bpm": bpm,
            "total_time_seconds": round(max_end_time, 2)
        },
        "tracks": tracks_data
    }

    return result


def print_summary(result):
    """打印分析结果的摘要"""
    print("\n" + "=" * 60)
    print("MIDI 分析结果摘要")
    print("=" * 60)
    print(f"文件: {result['file_info']['file_name']}")
    print(f"BPM: {result['file_info']['tempo_bpm']}")
    print(f"总时长: {result['file_info']['total_time_seconds']} 秒 "
          f"({result['file_info']['total_time_seconds'] / 60:.1f} 分钟)")
    print(f"音轨数: {len(result['tracks'])}")
    print()

    for track in result['tracks']:
        print(f"  音轨 {track['track_index']}: {track['track_name']}")
        print(f"    乐器: {track['instrument_name']} (ID: {track['instrument_id']})")
        print(f"    打击乐: {'是' if track['is_percussion'] else '否'}")
        print(f"    音符数: {track['note_count']}")
        if track['note_range']['min_note']:
            print(f"    音域: {track['note_range']['min_note']} "
                  f"({track['note_range']['min_frequency_hz']} Hz) ~ "
                  f"{track['note_range']['max_note']} "
                  f"({track['note_range']['max_frequency_hz']} Hz)")
        print()

    print("=" * 60)
    print("提示: JSON 文件已生成，请查看详细音符信息。")
    print("请在 JSON 文件中为每个乐器填写 'windows_sound' 映射。")
    print("=" * 60)


# ============================================================
# 主程序入口
# ============================================================
if __name__ == "__main__":
    # ---- 参数解析 ----
    if len(sys.argv) < 3:
        print("用法: python midi_analyzer.py <MIDI文件路径> <输出JSON路径>")
        print('示例: python midi_analyzer.py input.mid output.json')
        sys.exit(1)

    midi_path = sys.argv[1]
    output_path = sys.argv[2]

    # ---- 检查文件是否存在 ----
    if not os.path.exists(midi_path):
        print(f"错误: MIDI 文件不存在: {midi_path}")
        sys.exit(1)

    # ---- 分析 MIDI ----
    result = analyze_midi(midi_path)

    # ---- 输出 JSON ----
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"\nJSON 文件已保存到: {output_path}")

    # ---- 打印摘要 ----
    print_summary(result)
