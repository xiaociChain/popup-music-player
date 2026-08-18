# 弹窗音乐演奏器 V9.1 技术文档

> 歌曲：《人是猫》（洛天依）｜ 日期：2026-08-16 ｜ 主程序：`src\popup_player\player_v9_1.py`
> 运行：`python src\popup_player\player_v9_1.py` ｜ 日志：`logs\player_v9_1.log`

V9.1 在 V9.0 基础上新增三大功能，**所有新功能都有独立开关，全部关闭后行为与 V9.0 完全一致**；声音引擎、人声、视频、避让、GUI 等原有逻辑未做任何改动。

---

## 一、功能 1：打击乐器边缘物理弹跳

### 1.1 行为设计

| 项目 | 说明 |
|------|------|
| 参与乐器 | `军鼓 / 电子军鼓 / 边击`（可配置，默认 3 个；其他打击乐保持 V9.0 格子阵原样） |
| 出生位置 | 左/右两侧边缘底部（`PHYSICS_EDGE_MARGIN=320px` 内），避开中央旋律区 |
| 物理规则 | 每帧 `vy += 0.3` 重力；初始 `vx = ±(2~5) px/帧`；触底 `vy = -vy × 0.7` 且随机改变 vx 方向；左右撞边反弹（保留 80% 水平能量） |
| 窗口复用 | 每乐器最多 1 个活跃窗口；新音符触发时**复用该窗口**（更新文字 + 重置到底部 + 赋予 14~20 px/帧向上初速度模拟"弹起"），不新建 |
| 停止发声 | 未来 1 秒内无该乐器音符（will_play_soon=False）→ 触底后不再反弹，穿透地面坠出屏幕销毁 |
| 生命周期 | 物理窗口**不设 SetTimer**，完全由物理引擎管理（与静态窗口的 0.8 秒自动销毁并存） |

### 1.2 配置（`player_v9_1.py` 顶部「V9.1 新增配置区」）

```python
PHYSICS_PERCUSSION_INSTRUMENTS = {"军鼓", "电子军鼓", "边击"}  # 参与物理弹跳的乐器
PHYSICS_GRAVITY = 0.3               # 每帧重力
PHYSICS_BOUNCE_DAMPING = 0.7        # 触底反弹保留能量
PHYSICS_VX_RANGE = (2, 5)           # 初始水平速度范围
PHYSICS_INITIAL_VY_RANGE = (14, 20) # 弹起初始垂直速度
PHYSICS_MIN_BOUNCE_VY = 6           # 反弹衰减下限（低于则重新弹起）
PHYSICS_TASKBAR_HEIGHT = 48         # 反弹地面（任务栏顶部；GUI面板避让区存在时取其顶部）
PHYSICS_EDGE_MARGIN = 320           # 出生点侧边宽度
WILL_PLAY_SOON_LOOKAHEAD = 1.0      # "即将发声"预扫描窗口（秒）
```

### 1.3 代码插入位置（相对 V9.0 的改动点）

| 位置 | 改动 |
|------|------|
| 常量区 | 新增上述配置块（第三部分标题之前） |
| `Win32PopupManager.__init__` | 新增 `_physics_windows`、`_will_play_soon` 状态 |
| `Win32PopupManager` 新方法 | `update_will_play_soon()`、`_physics_ground()`、`_spawn_physics_window()`、`_destroy_physics_window()`、`_update_physics()`（插在 `_load_icons()` 之前） |
| `create_popup()` | **修改**：物理乐器请求改走 `("physics", ...)` 通道，队列格式升级为带类型标签 `("static"/"physics", ...)` |
| `_worker_loop()` | **修改**：解析两种队列格式；每帧调用 `_update_physics()`；退出时销毁物理窗口 |
| `Player._tick()` | **修改**：新增"即将发声"预扫描（每次 tick 扫描未来 1 秒事件并传给管理器） |
| `maybe_create_random_window()` | **修改**：队列元组加 `"static"` 前缀（仅格式适配） |

---

## 二、功能 2：旋律乐器动态分区切换

### 2.1 行为设计

- 每个旋律乐器定义 **3~4 个预设锚点**（全屏分散，不再长期呆在同一侧）；
- 每 **8~16 秒**（随机间隔）随机切换到另一个锚点（不会原地不动）；
- 新窗口位置 = **当前锚点 + 音高垂直偏移（高音在上/低音在下）+ 水平步进回绕**；
- **切换只影响之后新生成的窗口**；已有窗口继续由 SetTimer 管理，按原位置自然销毁；
- 锚点模式下 5 种数学模式/区域交换暂时让位（它们仍在代码中，关闭锚点即恢复）。

### 2.2 配置

```python
ANCHOR_SWITCH_ENABLED = True            # 总开关（False = 完全回到 V9.0 位置逻辑）
ANCHOR_SWITCH_MIN_INTERVAL = 8.0        # 最短切换间隔（秒）
ANCHOR_SWITCH_MAX_INTERVAL = 16.0       # 最长切换间隔（秒）
MELODIC_ANCHORS = {                     # 锚点列表 + 区域参数
    "大提琴":   {"anchors": [(100, 100), (520, 150), (920, 100), (1400, 160)], "zone_width": 380, "height": 320, "offset_x": 15},
    ...
}
```

### 2.3 代码插入位置

| 位置 | 改动 |
|------|------|
| `Win32PopupManager.__init__` | 新增 `_melodic_anchor`、`_anchor_next_switch` 状态 |
| `Win32PopupManager.maybe_switch_anchors()` | **新增**：8~16 秒随机切换逻辑（由主线程 `_tick` 调用） |
| `_calculate_melodic_position()` | **修改**：在函数开头（未知乐器兜底之后）插入锚点分支；开关关闭时整段跳过，函数其余部分**一字未动** |
| `Player._tick()` | 新增一行调用 `maybe_switch_anchors(current_time)` |

---

## 三、功能 3：歌词悬浮窗（无系统通知）

### 3.1 行为设计

- 解析 **LRC 格式**歌词（`data\lyrics\人は猫.lrc`）；
- 无边框 `WS_POPUP` + `WS_EX_LAYERED`（`SetLayeredWindowAttributes(LWA_ALPHA)` 整窗半透明）+ `WS_EX_TOPMOST` + `WS_EX_NOACTIVATE`（不抢焦点）；
- 默认 800×60、屏幕顶部居中、半透明白底（alpha=200）、黑色微软雅黑 26px 居中文字；
- 在**弹窗工作线程**中创建和刷新（复用现有消息泵，**不新增线程**）；
- 每帧检查当前时间，**仅当歌词行变化时才重绘**（实际重绘频率≈几秒一次），与弹窗系统完全独立、不影响弹窗性能；
- 同步公式：`歌词时间 = 音乐时间 − 人声起点 + LYRICS_OFFSET`，人声起点自动取**第一个 MIDI 事件时间（0.988s）**，无需手动换算。

### 3.2 配置

```python
LYRICS_ENABLED = True                          # 总开关
LYRICS_PATH = str(DATA_DIR / "lyrics" / "人は猫.lrc")
LYRICS_OFFSET = 0.0        # 整体微调（秒）：显示偏晚→改正值提前
LYRICS_WIDTH = 800
LYRICS_HEIGHT = 60
LYRICS_ALPHA = 200         # 0 全透明 ~ 255 不透明
LYRICS_AT_TOP = True       # True=顶部；False=底部（任务栏上方）
LYRICS_FONT_SIZE = 26
```

### 3.3 歌词对齐方案（重要）

分析结论：`C:\Users\liuenci\Downloads\untitled.txt` 是 **51 行纯文本，没有任何时间戳**；源 MIDI 中也没有歌词元事件（已用 mido 全量扫描，0 条）；网上未找到该曲现成 LRC。因此分两步对齐：

**第一步（已完成）**：txt 已复制为 `data\lyrics\人は猫.txt`，并生成了**均匀分布的时间戳骨架** `data\lyrics\人は猫.lrc`（0.6s~129.59s 每行间隔 2.58s）——这是"能跑起来"的初略估计，行间漂移约 ±2~5 秒。

**第二步（精确对齐，二选一）**：
- **方案 A（推荐，约 3 分钟）**：运行打点工具，听一句按一次空格，自动生成精确 LRC：
  ```bash
  python tools\lyrics_timing_helper.py
  # 空格=下一行开始 | Backspace=撤销 | S=跳过 | P=暂停 | Q=保存退出
  ```
  打出的时间戳基于人声起点，与播放器的自动换算基准一致，生成后即可直接使用。
- **方案 B（手工微调）**：直接编辑 `data\lyrics\人は猫.lrc` 中每行的 `[mm:ss.xx]`；若整体偏早/晚，只调 `LYRICS_OFFSET`（正值=提前显示）即可。

### 3.4 代码插入位置

| 位置 | 改动 |
|------|------|
| `parse_lrc()` | **新增**函数（第六部分C，支持一行多时间标签、自动排序） |
| `LyricsWindow` 类 | **新增**（第六部分C：窗口创建/绘制/`tick()`/销毁，独立窗口类 `V910LyricsWindow`） |
| `Win32PopupManager.__init__` | 新增 `self.lyrics = LyricsWindow(...)`、`_lyrics_sync_offset`、`_current_time` |
| `Win32PopupManager` 新方法 | `set_current_time()`、`set_lyrics_sync_offset()` |
| `_worker_loop()` | **修改**：初始化时 `self.lyrics.create()`；每帧 `set_current_time` + `tick()`；退出时 `destroy()` |
| `Player.run()` | **修改**：自动设置歌词同步基准 = `events[0]["start_time"]` |
| `Player._tick()` | **修改**：每帧 `set_current_time(current_time)` |

---

## 四、与 V9.0 的完整差异清单

**修改的函数（仅 6 个）**：`create_popup()`、`_worker_loop()`、`_calculate_melodic_position()`、`maybe_create_random_window()`、`Player._tick()`、`Player.run()`；另改常量 `MAX_POPUPS 120→80`、`LOG_PATH`、窗口标题、日志名。

**新增**：`parse_lrc()`、`LyricsWindow` 类、管理器 8 个新方法、约 60 行配置常量。

**未触碰**：`_popup_wnd_proc`、声音引擎、人声播放器、MV 视频播放器、声音更换/音量面板、避让系统、进度条状态显示、`main()` 流程。

**性能**：物理更新每帧仅处理 ≤3 个窗口；歌词重绘仅在行变化时发生；总窗口上限 80（静态弹窗自动让位于物理窗口）。

---

## 五、Git 提交（仓库已就绪）

```bash
cd /d F:\tranffg
git status                      # 查看新增/修改
git add src/popup_player/player_v9_1.py tools/lyrics_timing_helper.py data/lyrics docs/player_v9_1_README.md README.md
git commit -m "新增 V9.1：打击乐边缘物理弹跳 + 旋律动态分区 + 歌词悬浮窗"
```
