# 弹窗音乐演奏器《人是猫》— 项目文档

> **项目名称**：弹窗音乐演奏器《人是猫》
> **当前版本**：V10.0 正式版（2026-08-16）
> **主程序**：`src\popup_player\player_v10_0.py`
> **运行环境**：Windows 10/11 + Python 3.13

---

## 一、项目简介

用 **Windows 系统声音 + 原生弹窗** "演奏"《人是猫》（洛天依）的 MIDI 伴奏：
每个音符触发一个 pywin32 原生 Windows 弹窗（350×190，可自行改尺寸），
同时用 pygame 播放经过变调的系统提示音（用 C:\Windows\Media 的 WAV 模拟乐器），
同步播放人声与 MV 视频，顶部有半透明歌词悬浮窗
MIDI 下载：https://www.midishow.com/midi/251840.html

## 二、版权与开源声明（重要）

- **本仓库只开源代码与工具，不携带任何版权素材。**
  原曲《人是猫》（洛天依原创）版权归原作者 **张卡斯** 所有；
  原曲的 MIDI、音符表、歌词、人声、MV 视频均不在仓库中。
- 本项目为**二次创作 / 技术教学**用途，请勿用于商业用途。
- **开箱即跑**：仓库内置一首**算法生成的原创演示曲**（无版权，见 `data\demo\`），
  克隆后无需任何素材即可运行；想演奏自己的歌，见下文「素材准备」。

## 三、功能介绍

| 功能 | 说明 |
|------|------|
| 弹窗可视化 | 每个音符一个原生 Windows 弹窗（CreateWindowEx + 系统图标 + 定时销毁），窗口上限 80 |
| 旋律窗口定位 | 锚点 + 时间桶确定性哈希随机游走 + 大步长蛇形错开（60/40px，撞边界/禁区反弹）+ 大提琴优美曲线（相位延续） |
| 打击乐动画 | 军鼓/电子军鼓：预定轨迹物理弹跳（反解抛物线，无瞬移）；其余打击乐：1 秒内触发 N 次 → 左右撞墙摆动 N 次 → 掉落销毁 |
| 打击乐分布 | 6 边位置池（上下左右边 + GUI 上方 + MV 右侧），轮转分配、沿边蛇形错开，避免密集段堆叠 |
| 禁区避让 | 所有窗口自动避开 GUI 控制面板、MV 视频区、歌词悬浮窗三个禁区 |
| 音乐播放 | Windows 系统 WAV 通过 librosa 变调（MIDI 公式）模拟 4 种旋律乐器 + 4 组打击乐，pygame 64 声道 |
| 人声同步 | pydub 自动裁剪前导/尾部静音，与第一个 MIDI 音符同步播放 |
| MV 播放 | mpv 外部进程：25% 缩放右上角、静音、循环、1.0 倍速（GUI 可调） |
| 歌词同步 | LRC 解析 + 无边框半透明置顶悬浮窗（WS_EX_LAYERED），时间轴基于人声起点自动对齐 |
| MVP 排名表 | 状态框实时显示最近 1.5 秒发声次数 Top5 + 条形图 + 统计信息 |
| 控制面板 | 停止 / 更换乐器声音（运行时热替换+重算变调） / 乐器与人声独立音量 / 视频倍速输入 / 进度条（perf_counter 单调时钟） |

## 四、目录结构

```
F:\tranffg\
├── src\popup_player\              # 主程序
│   ├── player_v10_0.py            # V10.0 正式版（当前版本）
│   ├── player.py                  # V9.0（上一正式版）
│   └── player_v9_1~v9_5.py        # V9.x 系列（各功能演进版）
├── tools\                         # 开发工具
│   ├── midi_analyzer.py           # MIDI → JSON 分析
│   ├── gen_sounds_map.py          # 生成系统声音映射表
│   ├── sound_tester.py            # 52 个系统声音试听器
│   ├── lyrics_timing_helper.py    # 歌词打点对齐工具
│   ├── stretch_vocals.py          # 人声时间拉伸
│   └── popup_template.py          # 最早的弹窗演奏原型
├── data\                          # 数据
│   ├── demo\demo.mid              # 内置演示曲（原创、无版权，随仓库发布）
│   ├── demo\demo_analysis.json    # 演示曲音符表（随仓库发布）
│   ├── midi_analysis.json         # 你自己的歌的音符表（本地，不提交）
│   └── lyrics\ / midi\            # 你自己的歌词/源MIDI（本地，不提交）
├── assets\                        # 资源（人声 WAV、MV 视频，本地不提交）
├── docs\                          # 各版本说明文档
├── logs\                          # 运行日志
├── archive\versions\              # 历史版本源码 v1~v8.0（冻结档案）
├── scripts\                       # 迁移/路径重构/演示曲生成脚本
├── requirements.txt               # 依赖清单
└── .gitignore                     # 已排除版权素材与大文件
```

## 五、依赖库

| 库 | 版本 | 用途 |
|----|------|------|
| pygame | 2.6.1 | 64 声道混音播放 |
| pydub | 0.25.1 | 人声静音裁剪 |
| audioop-lts | 0.2.2 | Python 3.13 下 pydub 的 audioop 补丁 |
| librosa | 1.0.0 | WAV 基频分析 + 变调 + 时间拉伸 |
| pywin32 | 312 | 原生 Windows 弹窗（win32gui/win32con/win32api） |
| numpy | 2.5.2 | 音频数组运算 |
| mido | 1.3.3 | MIDI 解析（仅工具 midi_analyzer.py 使用） |
| tkinter | 内置 | GUI 控制面板 |

**外部程序**：mpv（MV 播放，便携版路径见 `player_v10_0.py` 顶部 `MPV_PATH`，找不到时自动搜索 PATH）。
**注意**：当前 pywin32 312 未封装 `SetTimer/KillTimer/TextOut` 等函数，代码用 ctypes 兜底；升级 pywin32 后建议回归验证。

安装：`pip install -r requirements.txt`

## 六、运行方法

```bash
# 1. 安装依赖（首次）
pip install -r requirements.txt

# 2. 运行主程序（有原曲音符表就演奏原曲；没有则自动演奏内置演示曲）
python src\popup_player\player_v10_0.py

# 3.（可选）重新精确对齐歌词：听一句按一次空格
python tools\lyrics_timing_helper.py
```

运行流程：预加载 105 个变调声音组合（约 3 秒）→ 裁剪人声 → 第一个音符触发时
同步启动人声 + MV + 弹窗。播放中可用「停止 / 更换声音 / 音量调节」，
点 X 关闭窗口会走完整停止流程（终止 mpv、销毁所有弹窗）。

**缺素材也能跑**：MV 缺失 → 跳过视频；人声缺失 → 无伴奏人声照常弹窗演奏；
歌词缺失 → 不显示歌词；音符表缺失 → 自动切换内置演示曲（原创无版权）。
任何素材都准备好后，主程序自动恢复完整模式，无需改代码。

## 七、素材准备（演奏你自己的歌）

想演奏一首新歌（版权请自行确认），只需准备三样，全部放在本地、不会被提交：

1. **MIDI 文件（这是必要的）**：你自己的 MIDI，放到 `data\midi\你的歌.mid`，然后生成音符表：
   ```bash
   python tools\midi_analyzer.py "data\midi\你的歌.mid" "data\midi_analysis.json"
   ```
2. **人声（可选）**：WAV 格式放到 `assets\vocals\`，改 `player_v10_0.py` 顶部
   `VOCALS_PATH`（前导/尾部静音会自动裁剪）。
3. **MV 视频（可选）**：放到 `assets\video\`，改 `MV_VIDEO_PATH`；歌词用打点工具
   `tools\lyrics_timing_helper.py` 生成 LRC 后放到 `data\lyrics\`。

## 八、版本历史（简表）

| 版本 | 核心内容 |
|------|---------|
| v1~v6 | 基础演奏：MIDI 分析、系统声音映射变调、人声同步、运行时换声 |
| v7.x | pywin32 原生弹窗、数学错开/锚点/物理动画实验、mpv 视频同步 |
| v8.0/v9.0 | 正式化：视频+避让、项目结构迁移、相对路径 |
| v9.1~v9.5 | 物理弹跳预定轨迹、歌词悬浮窗、动态分区、MVP 排名、随机游走、撞墙摆动、进度条修复 |
| **V10.0** | **正式版收尾：丢弃标记、歌词禁区、大步长蛇形错开、六边位置池** |

## 九、已知问题

1. **极端变调音质**：大提琴用基频 109.9Hz 的 Balloon.wav 演奏高音需 +25~+42 半音变调，
   高音区音质劣化（自 v2 起已知）。缓解：更换基频更接近的 WAV，或启用八度等效（±12）。
2. **人声与 MIDI 尾部漂移约 1.77 秒**：当前使用原始人声（裁剪后 129.59s）而 MIDI 总长 131.36s。
   如需修复：把 `VOCALS_PATH` 指向 `assets\vocals\vocals_final.wav`（v6.0 已拉伸至 131.32s 的版本）。
3. **mpv 为外部依赖**：未随项目分发（122MB）；换机器需自行放置并改 `MPV_PATH` 或加入 PATH。
4. **歌词需打点**：`data\lyrics\人は猫.lrc` 为打点生成；换歌需重新解析 MIDI + 重新打点歌词。
5. **pywin32 版本耦合**：依赖 ctypes 兜底（见依赖说明），升级后需回归验证。
6. **单屏适配**：窗口坐标基于主屏分辨率计算，多显示器扩展布局下弹窗集中在主屏。
7. **单声道音频设备**：蓝牙耳机单声道模式/虚拟声卡下 mixer 为单声道，程序已自适应；
   如遇音频异常可检查 Windows 默认输出设备。

## 十、Git 提交建议

```bash
cd /d F:\tranffg
git add src/popup_player/player_v10_0.py scripts/make_demo_midi.py data/demo README.md .gitignore
git commit -m "修复：单声道设备兼容 + numba缓存目录 + 内置演示曲降级 + 版权素材移出Git"
```
