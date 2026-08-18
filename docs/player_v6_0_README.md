# 弹窗音乐演奏器 v6.0 使用说明

## 1. 程序概述

用 Windows 系统声音"弹奏"《人是猫》（洛天依）的 MIDI 伴奏，同时播放人声。

**v6.0 改动**：
1. **合并打击乐 8 组 → 4 组**：减少 70~80 秒密集段的杂音
2. **更换人声文件**：使用时间拉伸后的人声 `F:\tranffg\vocals_final.wav`
3. **人声同步修复**：原始人声 129.58 秒比 MIDI 131.36 秒短 1.78 秒，已用 librosa 时间拉伸到 131.32 秒（差值仅 0.04 秒）

## 人声同步修复详情

### 问题

原始人声 WAV（`C:\Users\liuenci\Downloads\tmp89108xpn.wav`）时长 129.58 秒，MIDI 总时长 131.36 秒，差 1.78 秒。

### 排查过程

| 方案 | 验证结果 | 结论 |
|------|---------|------|
| 方案 B：采样率修正 | 原曲 FLAC 48000Hz 和 44100Hz 版本时长完全相同（都是 129.58s），改采样率不改变时长 | 排除 |
| 方案 A：时间拉伸 | 用 `librosa.effects.time_stretch` 拉伸 1.0137 倍，129.58s → 131.36s | 采纳 |

### 修复结果

| 指标 | 数值 |
|------|------|
| 原始人声时长 | 129.580 秒 |
| MIDI 时长 | 131.360 秒 |
| 拉伸后人声时长 | 131.320 秒（裁剪静音后） |
| 最终差值 | -0.040 秒（40 毫秒，可忽略） |
| 拉伸比例 | 0.986449（减速 1.37%） |
| 音高变化 | 无（librosa phase vocoder 保持音高） |

### 拉伸脚本

`F:\tranffg\stretch_vocals.py` — 如果换了新人声需要重新拉伸，运行：
```
python F:\tranffg\stretch_vocals.py
```
会读取 `C:\Users\liuenci\Downloads\tmp89108xpn.wav`，拉伸后输出到 `F:\tranffg\vocals_final.wav`。

---

## 2. 运行方法

```
python F:\tranffg\player_v6_0.py
```

---

## 3. v6.0 打击乐合并详情

### 为什么要合并

分析 MIDI 数据发现 70~80 秒区间存在严重问题：

| 指标 | 数值 |
|------|------|
| 10 秒内打击乐音符数 | 61 个 |
| 出现的打击乐种类 | 14 种 |
| 峰值密度（78~79 秒） | 每秒 14 个 |
| Side Stick + Hi-Hat 完全同步 | 9 次（11 次中） |
| 全场只出现 1 次的乐器 | 6 种 |

### 合并方案

| 组 | 合并后名称 | MIDI 编号 | WAV 文件 | 原来的声音 |
|----|----------|-----------|---------|-----------|
| 1 | 低音鼓 | 35, 36 | Windows Default.wav | 不变 |
| 2 | 军鼓+边击+拍手+踩镲 | 38, 40, 37, 39, 42 | Windows Critical Stop.wav | 边击/拍手/踩镲原为 Exclamation |
| 3 | 牛铃 | 56 | Windows Ding.wav | 不变 |
| 4 | 其余全部 | 51,53,54,55,57,43,75,27,80,81,82 | Windows Error.wav | 地嗵原为 Battery Low，击木原为 Hardware Fail，三角铁/沙锤原为 Pop-up Blocked |

### 合并前后对比

| 指标 | 合并前（v5.0，8 组） | 合并后（v6.0，4 组） |
|------|---------------------|---------------------|
| 78~79 秒同时发声种类 | 最多 5 种 | 最多 3 种 |
| 70~80 秒使用的声音数 | 8 种 | 4 种 |
| 全场只有 1 次的乐器单独发声 | 6 种 | 0（全部合并） |

---

## 4. v6.0 乐器映射表

### 旋律乐器（4 个，进行升降调）

| 乐器 | WAV 文件 |
|------|---------|
| 大提琴 | Windows Balloon.wav |
| 陶笛 | Windows Notify.wav |
| 音乐盒 | chimes.wav |
| 音栓风琴 | Windows Battery Critical.wav |

### 打击乐器（4 组，不变调）

| 组 | MIDI 编号 | WAV 文件 | 乐器名 |
|----|-----------|---------|--------|
| 1 | 35, 36 | Windows Default.wav | 低音鼓 |
| 2 | 38, 40, 37, 39, 42 | Windows Critical Stop.wav | 军鼓/电子军鼓/边击/拍手/踩镲 |
| 3 | 56 | Windows Ding.wav | 牛铃 |
| 4 | 51,53,54,55,57,43,75,27,80,81,82 | Windows Error.wav | 镲片/地嗵/击木/三角铁/沙锤等 |

### 人声文件

```
C:\Users\liuenci\Downloads\tmp89108xpn.wav
```

---

## 5. 代码层修改指南

### 5.1 修改旋律乐器声音

**位置**：`MELODIC_MAP` 字典（约第 88~93 行）

```python
MELODIC_MAP = {
    "Cello":           ("Windows Balloon.wav",            "大提琴"),
    "Ocarina":         ("Windows Notify.wav",             "陶笛"),
    "Music Box":       ("chimes.wav",                     "音乐盒"),
    "Drawbar Organ":   ("Windows Battery Critical.wav",   "音栓风琴"),
}
```

格式：`"MIDI乐器英文名": ("WAV文件名", "中文显示名")`

### 5.2 修改打击乐器声音

**位置**：`PERCUSSION_MAP` 字典（约第 102~129 行）

格式：`MIDI编号: ("WAV文件名", "中文显示名")`

**进一步合并示例**（4 组 → 3 组，把牛铃也合并到组 4）：
```python
56: ("Windows Error.wav", "牛铃"),  # 原为 Ding，改为 Error
```

**拆分示例**（4 组 → 5 组，把踩镲从组 2 分出来）：
```python
42: ("Windows Exclamation.wav", "踩镲"),  # 从 Critical Stop 改回 Exclamation
```

### 5.3 修改人声文件路径

**位置**：约第 64 行

```python
VOCALS_PATH = r"C:\Users\liuenci\Downloads\tmp89108xpn.wav"
```

### 5.4 修改弹窗位置

**位置**：`POPUP_POSITIONS` 字典（约第 131~137 行）

```python
POPUP_POSITIONS = {
    "大提琴":     (50,   50),     # 左上
    "陶笛":       (50,   450),    # 左下
    "音乐盒":     (800,  50),     # 右上
    "音栓风琴":   (800,  450),    # 右下
    "打击乐":     (400,  250),    # 中心（打击乐不显示弹窗）
}
```

### 5.5 修改默认音量

**位置**：约第 69~70 行

```python
VOCALS_VOLUME = 0.7    # 人声音量 (0.0~1.0)
MASTER_VOLUME = 0.8    # 乐器总音量倍率 (0.0~1.0)
```

### 5.6 修改静音裁剪参数

**位置**：约第 73~74 行

```python
SILENCE_THRESHOLD_DB = -40.0    # 静音判定阈值 (dBFS)
SILENCE_CHUNK_MS = 10           # 检测步长 (毫秒)
```

### 5.7 修改 MIDI 分析文件路径

**位置**：约第 63 行

```python
MIDI_JSON_PATH = r"F:\tranffg\midi_analysis.json"
```

### 5.8 修改弹窗窗口数量

**位置**：约第 80 行

```python
MAX_POPUPS = 8
```

---

## 6. 界面操作指南

### 6.1 运行时更换乐器声音

1. 点击「更换声音」按钮
2. 在对话框中，每个乐器有一个 Listbox 列表
3. 点击文件名选择新的 WAV
4. 点击「应用更换」

### 6.2 运行时调节音量

1. 点击「音量调节」按钮
2. 拖动滑块调节乐器/人声音量
3. 即时生效

---

## 7. 版本历史

| 版本 | 主要改动 |
|------|---------|
| v1 | 基础版：MIDI 播放 + 弹窗 + 单行状态 |
| v2 | 多乐器状态显示 + 日志系统 + 人声播放 |
| v3 | 人声 pydub 自动裁剪静音 + 精确同步 |
| v4 | 运行时更换声音 + 音量调节面板 |
| v4.1 | 修复 Combobox 下拉列表消失 BUG |
| v5.0 | 音栓风琴改为 Windows Battery Critical.wav |
| **v6.0** | **打击乐 8 组合并为 4 组 + 更换人声文件** |

---

## 8. 常见修改场景

### 场景 A：减少打击乐器数量

编辑 `PERCUSSION_MAP`，把多个 MIDI 编号指向同一个 WAV：
```python
# 极简方案：所有打击乐用同一个声音
35: ("Windows Default.wav", "鼓"),
36: ("Windows Default.wav", "鼓"),
38: ("Windows Default.wav", "鼓"),
# ... 其余全部指向 Default
```

### 场景 B：增加打击乐器细分

把某个 MIDI 编号从合并组中拆出来，分配独立的声音：
```python
# 把踩镲从组2拆出来
42: ("Windows Exclamation.wav", "踩镲"),  # 不再和军鼓共用
```

### 场景 C：换人声文件

编辑 `VOCALS_PATH`，指向新的 WAV 文件路径。

### 场景 D：调打击乐音量

运行时点击「音量调节」拖动「乐器总音量」滑块，或修改代码中的 `MASTER_VOLUME`。
