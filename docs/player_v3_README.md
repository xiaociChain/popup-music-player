# 弹窗音乐演奏器 v3 使用说明

## 1. 程序概述

本程序用 Windows 系统声音"弹奏"《人是猫》（洛天依）的 MIDI 伴奏，同时播放人声。

**v3 核心改进**：人声文件改用 WAV 格式，并用 pydub 库自动检测并裁剪前导静音（1.8 秒）和尾部静音（2.4 秒），使人声与伴奏精确同步。

---

## 2. 运行方法

```
python F:\tranffg\player_v3.py
```

运行流程：
1. 分析 WAV 基频（约 2 秒）
2. 预加载 107 个变调声音组合（约 30-60 秒）
3. 加载人声 WAV 并自动裁剪静音（约 5 秒）
4. 开始播放（伴奏 + 人声 + 弹窗）

---

## 3. 依赖文件

| 文件 | 路径 | 说明 |
|------|------|------|
| MIDI 分析 JSON | `F:\tranffg\midi_analysis.json` | 每个音符的时间、音高、乐器 |
| 人声 WAV | `D:\FFOutput\人是猫_人声.wav` | 原曲人声（含前导静音） |
| 裁剪后人声 | `F:\tranffg\vocals_trimmed.wav` | 自动生成的裁剪后人声 |
| Windows 声音目录 | `C:\Windows\Media` | 系统声音 WAV 文件 |
| 日志输出 | `F:\tranffg\player_v3.log` | 运行日志 |

---

## 4. 人声静音裁剪原理

### 问题

原 WAV 文件结构：
```
[前导静音 1.8s] [有效人声 129.6s] [尾部静音 2.4s]
```
总时长 133.8 秒。前导静音导致人声比伴奏慢了 1.8 秒。

### 解决方案

用 `pydub.silence.detect_leading_silence()` 自动检测并裁剪：

```python
from pydub import AudioSegment
from pydub.silence import detect_leading_silence

# 加载 WAV
audio = AudioSegment.from_wav("人是猫_人声.wav")

# 检测前导静音（-40dB 阈值，10ms 步长）
leading_silence = detect_leading_silence(
    audio,
    silence_threshold=-40.0,  # dBFS，-40dB 约等于很安静
    chunk_size=10              # 毫秒，越小越精确
)

# 检测尾部静音（反转后检测）
trailing_silence = detect_leading_silence(
    audio.reverse(),
    silence_threshold=-40.0,
    chunk_size=10
)

# 裁剪
trimmed = audio[leading_silence : len(audio) - trailing_silence]
```

### 裁剪结果

| 项目 | 裁剪前 | 裁剪后 |
|------|--------|--------|
| 前导静音 | 1800 ms | 0 ms |
| 尾部静音 | 2430 ms | 0 ms |
| 有效时长 | 129.6 s | 129.6 s |
| 总时长 | 133.8 s | 129.6 s |

### 静音检测参数

| 参数 | 值 | 说明 |
|------|-----|------|
| `SILENCE_THRESHOLD_DB` | -40.0 | 静音判定阈值（dBFS），越小越严格 |
| `SILENCE_CHUNK_MS` | 10 | 检测步长（毫秒），越小越精确 |

如需调整灵敏度，修改 `player_v3.py` 顶部的常量：
- 更严格（裁更多）：改为 -30.0
- 更宽松（裁更少）：改为 -50.0

---

## 5. pydub 兼容性说明

### Python 3.13 兼容性问题

Python 3.13 移除了标准库 `audioop` 模块，而 pydub 依赖它。需要安装 `audioop-lts` 包：

```
pip install pydub audioop-lts
```

### ffmpeg 依赖

pydub 提示找不到 ffmpeg，但因为我们只处理 WAV 文件（pydub 原生支持），所以不需要 ffmpeg。如果需要处理 MP3/FLAC 等格式，才需要安装 ffmpeg。

---

## 6. 乐器 → 声音映射表

### 旋律乐器（4 个，进行升降调）

| 乐器 | WAV 文件 | 基频 | 变调范围 |
|------|---------|------|---------|
| 大提琴 | Windows Balloon.wav | 109.9 Hz | +25 ~ +42 半音 |
| 陶笛 | Windows Notify.wav | 1249.3 Hz | -53 ~ -32 半音 |
| 音乐盒 | chimes.wav | 884.0 Hz | -25 半音 |
| 音栓风琴 | chord.wav | 989.5 Hz | -6 ~ +24 半音 |

### 打击乐器（8 组，不变调）

| 组 | 乐器 | WAV 文件 | MIDI 编号 | 出现次数 |
|----|------|---------|-----------|---------|
| 1 | 低音鼓 | Windows Default.wav | 35, 36 | 152 |
| 2 | 军鼓 | Windows Critical Stop.wav | 38, 40 | 135 |
| 3 | 边击/拍手/踩镲 | Windows Exclamation.wav | 37, 39, 42 | 28 |
| 4 | 高音地嗵 | Windows Battery Low.wav | 43 | 12 |
| 5 | 牛铃 | Windows Ding.wav | 56 | 34 |
| 6 | 镲片组 | Windows Error.wav | 51, 53, 54, 55, 57 | 14 |
| 7 | 击木 | Windows Hardware Fail.wav | 75 | 9 |
| 8 | 三角铁/沙锤 | Windows Pop-up Blocked.wav | 27, 80, 81, 82 | 4 |

---

## 7. 弹窗系统

### 弹窗位置

| 乐器 | 屏幕位置 |
|------|---------|
| 大提琴 | 左上 (50, 50) |
| 陶笛 | 左下 (50, 450) |
| 音乐盒 | 右上 (800, 50) |
| 音栓风琴 | 右下 (800, 450) |

### 弹窗内容

```
乐器：大提琴
音符：C5
频率：523.3 Hz
变调：+27.0 半音
```

- 标题统一为"人是猫"
- 音符持续时间后自动消失
- 同时最多 8 个弹窗
- 打击乐不显示弹窗

---

## 8. 日志系统

日志路径：`F:\tranffg\player_v3.log`

| 级别 | 说明 | 输出到 |
|------|------|--------|
| DEBUG | 每个事件详情、极端变调 | 仅日志文件 |
| INFO | 关键节点、人声裁剪信息 | 日志 + 控制台 |
| WARNING | 警告 | 日志 + 控制台 |
| ERROR | 错误 | 日志 + 控制台 |

---

## 9. 状态窗口

每 200ms 刷新，显示：
- 当前时间 / 总时长
- 同时活跃乐器种类数
- 每种乐器的最新音符（音名、频率、变调值）
- 最近 5 个事件详细列表

---

## 10. 可调整参数

在 `player_v3.py` 文件顶部：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `VOCALS_VOLUME` | 0.7 | 人声音量 (0.0~1.0) |
| `SILENCE_THRESHOLD_DB` | -40.0 | 静音检测阈值 (dBFS) |
| `SILENCE_CHUNK_MS` | 10 | 静音检测步长 (ms) |
| `STATUS_WINDOW_SECONDS` | 1.5 | 状态窗口回溯秒数 |
| `STATUS_REFRESH_MS` | 200 | 状态刷新间隔 (ms) |
| `MAX_POPUPS` | 8 | 最大同时弹窗数 |

---

## 11. v1 → v2 → v3 改进历史

| 版本 | 主要改进 |
|------|---------|
| v1 | 基础版：MIDI 播放 + 弹窗 + 单行状态显示 |
| v2 | 多乐器状态显示 + 日志系统 + 人声 FLAC 播放 |
| v3 | 人声改用 WAV + pydub 自动裁剪静音 + 精确同步 |

---

## 12. 故障排除

### 人声仍然不同步

1. 检查日志文件中的裁剪信息：
   ```
   前导静音: 1800 ms
   尾部静音: 2430 ms
   裁剪后时长: 129587 ms
   ```
2. 如果前导静音为 0，可能是阈值太宽松，改为 -30.0
3. 如果前导静音太大，可能是阈值太严格，改为 -50.0

### pydub 导入失败

```
pip install pydub audioop-lts
```

### pygame 声音播放异常

确保 pygame 已正确初始化，检查日志中的初始化信息。
