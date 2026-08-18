# 弹窗音乐演奏器 v5.0 使用说明

## 1. 程序概述

用 Windows 系统声音"弹奏"《人是猫》（洛天依）的 MIDI 伴奏，同时播放人声。

**v5.0 改动**：音栓风琴的声音从 `chord.wav` 改为 `Windows Battery Critical.wav`。

---

## 2. 运行方法

```
python F:\tranffg\player_v5_0.py
```

---

## 3. 代码层修改指南（重要）

有些修改无法在程序运行时的界面中完成，需要直接编辑代码。以下是所有可修改项的详细说明。

### 3.1 修改旋律乐器声音

**位置**：文件第 79~85 行，`MELODIC_MAP` 字典

```python
MELODIC_MAP = {
    "Cello":           ("Windows Balloon.wav",            "大提琴"),
    "Ocarina":         ("Windows Notify.wav",             "陶笛"),
    "Music Box":       ("chimes.wav",                     "音乐盒"),
    "Drawbar Organ":   ("Windows Battery Critical.wav",   "音栓风琴"),
}
```

**格式**：`"MIDI乐器英文名": ("WAV文件名", "中文显示名")`

**修改方法**：将括号内的 WAV 文件名替换为 `C:\Windows\Media` 目录中的其他 WAV 文件。

**示例**：把大提琴的声音改成 `Windows Error.wav`
```python
"Cello": ("Windows Error.wav", "大提琴"),
```

**注意**：
- WAV 文件名必须与 `C:\Windows\Media` 目录中的文件名完全一致（包括大小写和空格）
- 修改后程序会自动重新分析新 WAV 的基频并重算所有音符的升降调
- 左边的 key（如 `"Cello"`）是 MIDI 乐器英文名的关键词匹配字符串，不要改

### 3.2 修改打击乐器声音

**位置**：文件第 87~106 行，`PERCUSSION_MAP` 字典

```python
PERCUSSION_MAP = {
    35: ("Windows Default.wav",       "低音鼓"),
    36: ("Windows Default.wav",       "低音鼓"),
    38: ("Windows Critical Stop.wav", "军鼓"),
    40: ("Windows Critical Stop.wav", "电子军鼓"),
    37: ("Windows Exclamation.wav",   "边击"),
    39: ("Windows Exclamation.wav",   "拍手"),
    42: ("Windows Exclamation.wav",   "踩镲"),
    43: ("Windows Battery Low.wav",   "高音地嗵"),
    56: ("Windows Ding.wav",          "牛铃"),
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
```

**格式**：`MIDI音符编号: ("WAV文件名", "中文显示名")`

**修改方法**：将某个 MIDI 编号对应的 WAV 文件名替换。

**示例**：把低音鼓（MIDI 35）的声音改成 `Windows Shutdown.wav`
```python
35: ("Windows Shutdown.wav", "低音鼓"),
```

**合并打击乐组**：如果想让多种打击乐共用同一个声音，把多个 MIDI 编号指向同一个 WAV 即可：
```python
# 把军鼓和低音鼓合并为同一个声音
35: ("Windows Default.wav", "低音鼓"),
36: ("Windows Default.wav", "低音鼓"),
38: ("Windows Default.wav", "军鼓"),   # 原来是 Critical Stop，改成 Default
40: ("Windows Default.wav", "电子军鼓"),
```

**MIDI 打击乐编号参考**：

| MIDI | 乐器名 | MIDI | 乐器名 |
|------|--------|------|--------|
| 35 | Acoustic Bass Drum | 56 | Cowbell |
| 36 | Bass Drum 1 | 51 | Ride Cymbal 1 |
| 37 | Side Stick | 53 | Ride Bell |
| 38 | Acoustic Snare | 54 | Tambourine |
| 39 | Hand Clap | 55 | Splash Cymbal |
| 40 | Electric Snare | 57 | Crash Cymbal 2 |
| 42 | Closed Hi-Hat | 75 | Click |
| 43 | High Floor Tom | 27 | Unknown |
| 80 | Mute Triangle | 81 | Open Triangle | 82 | Maracas |

### 3.3 修改人声文件路径

**位置**：文件第 56 行

```python
VOCALS_PATH = r"D:\FFOutput\人是猫_人声.wav"
```

**修改方法**：替换为你的人声文件路径。支持 WAV 格式。如果要用 FLAC，需要确认 `pydub` 能加载（可能需要安装 ffmpeg）。

**示例**：
```python
VOCALS_PATH = r"F:\临时2\fuak\new\人是猫 - 张卡斯、洛天依_vocals.flac"
```

**注意**：人声文件会自动裁剪前导和尾部静音。

### 3.4 修改弹窗位置

**位置**：文件第 109~115 行，`POPUP_POSITIONS` 字典

```python
POPUP_POSITIONS = {
    "大提琴":     (50,   50),     # 左上
    "陶笛":       (50,   450),     # 左下
    "音乐盒":     (800,  50),      # 右上
    "音栓风琴":   (800,  450),     # 右下
    "打击乐":     (400,  250),     # 中心（打击乐不显示弹窗）
}
```

**格式**：`"乐器中文名": (x坐标, y坐标)`

**修改方法**：修改坐标值即可。坐标是屏幕左上角为 (0,0) 的像素位置。

**注意**：key 必须与 `MELODIC_MAP` 或 `PERCUSSION_MAP` 中的中文显示名一致。

### 3.5 修改默认音量

**位置**：文件第 61~62 行

```python
VOCALS_VOLUME = 0.7    # 人声音量 (0.0~1.0)
MASTER_VOLUME = 0.8    # 乐器总音量倍率 (0.0~1.0)
```

**修改方法**：直接修改数值。1.0 = 100%，0.5 = 50%，0.0 = 静音。

**注意**：运行时也可以通过「音量调节」按钮实时修改，但代码中的值是启动时的默认值。

### 3.6 修改静音裁剪参数

**位置**：文件第 65~66 行

```python
SILENCE_THRESHOLD_DB = -40.0    # 静音判定阈值 (dBFS)
SILENCE_CHUNK_MS = 10           # 检测步长 (毫秒)
```

**修改方法**：
- `-40.0` → 更严格（裁更多）：改为 `-30.0`
- `-40.0` → 更宽松（裁更少）：改为 `-50.0`
- `10` → 检测步长，越小越精确但越慢

### 3.7 修改 MIDI 分析文件路径

**位置**：文件第 55 行

```python
MIDI_JSON_PATH = r"F:\tranffg\midi_analysis.json"
```

如果你重新分析了 MIDI 并生成了新的 JSON，修改此路径指向新文件。

### 3.8 修改弹窗窗口数量

**位置**：文件第 72 行

```python
MAX_POPUPS = 8
```

如果屏幕上弹窗不够用（旋律乐器同时发声超过 8 个），增大此值。注意每个弹窗窗口都会占用系统资源。

---

## 4. 界面操作指南（运行时修改）

以下修改可以在程序运行时通过界面完成，不需要编辑代码。

### 4.1 运行时更换乐器声音

1. 点击「更换声音」按钮
2. 在弹出的对话框中，每个乐器有一个 Listbox 列表
3. 点击列表中的文件名选择新的 WAV
4. 点击「应用更换」

**与代码修改的区别**：界面修改是临时的，程序重启后恢复为代码中的默认值。代码修改是永久的。

### 4.2 运行时调节音量

1. 点击「音量调节」按钮
2. 拖动「乐器总音量」或「人声音量」滑块
3. 即时生效

---

## 5. v5.0 乐器映射表

### 旋律乐器（4 个，进行升降调）

| 乐器 | WAV 文件 | 备注 |
|------|---------|------|
| 大提琴 | Windows Balloon.wav | |
| 陶笛 | Windows Notify.wav | |
| 音乐盒 | chimes.wav | |
| 音栓风琴 | **Windows Battery Critical.wav** | v5.0 改动 |

### 打击乐器（8 组，不变调）

| 组 | 乐器 | WAV 文件 | MIDI 编号 |
|----|------|---------|-----------|
| 1 | 低音鼓 | Windows Default.wav | 35, 36 |
| 2 | 军鼓 | Windows Critical Stop.wav | 38, 40 |
| 3 | 边击/拍手/踩镲 | Windows Exclamation.wav | 37, 39, 42 |
| 4 | 高音地嗵 | Windows Battery Low.wav | 43 |
| 5 | 牛铃 | Windows Ding.wav | 56 |
| 6 | 镲片组 | Windows Error.wav | 51, 53, 54, 55, 57 |
| 7 | 击木 | Windows Hardware Fail.wav | 75 |
| 8 | 三角铁/沙锤 | Windows Pop-up Blocked.wav | 27, 80, 81, 82 |

---

## 6. 版本历史

| 版本 | 主要改动 |
|------|---------|
| v1 | 基础版：MIDI 播放 + 弹窗 + 单行状态 |
| v2 | 多乐器状态显示 + 日志系统 + 人声播放 |
| v3 | 人声 pydub 自动裁剪静音 + 精确同步 |
| v4 | 运行时更换声音 + 音量调节面板 |
| v4.1 | 修复 Combobox 下拉列表消失 BUG |
| **v5.0** | **音栓风琴改为 Windows Battery Critical.wav** |

---

## 7. 常见修改场景

### 场景 A：某个打击乐器声音不好听

1. 用试听程序 `python F:\tranffg\sound_tester.py` 试听所有声音
2. 找到喜欢的声音文件名（如 `Windows Logon Sound.wav`）
3. 编辑 `player_v5_0.py`，在 `PERCUSSION_MAP` 中找到对应的 MIDI 编号
4. 修改 WAV 文件名
5. 保存运行

### 场景 B：某个旋律乐器声音不好听

1. 方法一（临时）：运行时点击「更换声音」按钮在界面修改
2. 方法二（永久）：编辑 `player_v5_0.py` 的 `MELODIC_MAP`

### 场景 C：换一首歌的人声

1. 准备好新的 WAV 人声文件
2. 编辑 `player_v5_0.py` 的 `VOCALS_PATH`
3. 如果换了 MIDI，同时修改 `MIDI_JSON_PATH`
4. 保存运行

### 场景 D：减少打击乐器数量（简化）

编辑 `PERCUSSION_MAP`，把多个 MIDI 编号指向同一个 WAV 文件即可：
```python
# 把所有打击乐简化为 3 种声音
35: ("Windows Default.wav", "鼓"),
36: ("Windows Default.wav", "鼓"),
38: ("Windows Critical Stop.wav", "军鼓"),
40: ("Windows Critical Stop.wav", "军鼓"),
# ... 其余全部指向第三个 WAV
37: ("Windows Exclamation.wav", "其他"),
39: ("Windows Exclamation.wav", "其他"),
42: ("Windows Exclamation.wav", "其他"),
43: ("Windows Exclamation.wav", "其他"),
56: ("Windows Exclamation.wav", "其他"),
51: ("Windows Exclamation.wav", "其他"),
53: ("Windows Exclamation.wav", "其他"),
54: ("Windows Exclamation.wav", "其他"),
55: ("Windows Exclamation.wav", "其他"),
57: ("Windows Exclamation.wav", "其他"),
75: ("Windows Exclamation.wav", "其他"),
27: ("Windows Exclamation.wav", "其他"),
80: ("Windows Exclamation.wav", "其他"),
81: ("Windows Exclamation.wav", "其他"),
82: ("Windows Exclamation.wav", "其他"),
```
