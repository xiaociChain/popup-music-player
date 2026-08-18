# 弹窗音乐演奏器 V10.0 正式版说明（收尾修复版）

> 主程序：`src\popup_player\player_v10_0.py` ｜ 日志：`logs\player_v10_0.log`
> 运行：`python src\popup_player\player_v10_0.py`

V10.0 在 V9.5 基础上完成最后 4 个关键逻辑修复，作为正式版发布。

---

## 修复 1：打击乐"已抛弃"标记（不再传送回原位）

**现象**：窗口进入掉落销毁状态后，几秒内再次触发会被复用"传送回原位"。

**修复**：
- 每个撞墙/掉落窗口增加 `discarded` 标记，进入掉落销毁（swing→fall）时置 `True`；
- 新音符触发时：`discarded=False` → 复用并重置动画；`discarded=True` → **放弃复用**，
  直接销毁旧窗口并创建新窗口。

代码位置：`_update_drop_windows`（置标记）、`_spawn_drop_window`（判定复用）。

## 修复 2：歌词区域纳入禁区

**修复**：`LyricsWindow.create()` 记录窗口矩形（含 10px 边距），新增 `get_zone()`；
工作线程创建歌词窗口后立即 `add_avoid_zone("歌词", zone)`。
所有弹窗（静态/物理/撞墙）在创建与运动中统一经 `_avoid_all_zones` 强制避开。

## 修复 3：主旋律大步长蛇形错开

**修复**：
- 水平错开步长 `MELODIC_STAGGER_X = 60`（原 15/20），垂直步长 `MELODIC_STAGGER_Y = 40`；
- 错开过程撞到**屏幕边界或禁区**（GUI/视频/歌词）→ 方向反转（小物理反弹），继续错开；
- 累积错开限幅 4×步长，到达限幅自动反向，保证持续蛇形、永不堆叠；
- 测试：连续 16 个窗口步长恒为 60/40px，无一次堆叠。

代码位置：`_calculate_melodic_position` 的 `RANDOM_WALK` 分支。

## 修复 4：打击乐"6 边位置池"

**修复**：出生点不再用右下角格子阵，改为 6 条边位置池：

| 边 | 位置 |
|----|------|
| 上边 | y=50，x 沿屏宽错开 |
| 下边 | 任务栏上方 |
| 左边 | x=50，y 沿屏高错开 |
| 右边 | x=screen_w-POPUP_WIDTH-50 |
| GUI 上方 | y=GUI顶部-POPUP_HEIGHT-20 |
| MV 右侧 | x=MV右缘+20，y 沿 MV 高度错开 |

- 乐器**首次触发时轮转分配**一条边（前 6 种乐器各占一条，不同乐器天然分散）；
- 之后同乐器固定该边，沿边按生成计数**蛇形错开**（每 6 个窗口换向，间距 60px）。

代码位置：`_pick_perc_edge_position`（新增）、`_spawn_drop_window`（调用）。

---

## 验证结果（离线自动化全绿）

- `py_compile` 通过；
- 丢弃标记：未抛弃→复用重置；已抛弃→销毁并新建 ✅；
- 歌词禁区：重叠点 (700,20) 被推至 (700,80) ✅；
- 蛇形错开：连续 16 窗口步长恒 60/40px、零堆叠 ✅；
- 六边池：前 6 种乐器分配到 6 条不同边；同乐器固定同边并沿边错开 ✅；
- 窗口总数上限 80；无新增外部依赖。

## Git 提交

```bash
cd /d F:\tranffg
git add src/popup_player/player_v10_0.py docs/player_v10_0_README.md README.md
git commit -m "V10.0 正式版：丢弃标记 + 歌词禁区 + 大步长蛇形错开 + 打击乐六边位置池"
```
