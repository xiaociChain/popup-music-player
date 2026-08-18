# 弹窗音乐演奏器 V9.4 说明文档

> 主程序：`src\popup_player\player_v9_4.py` ｜ 日志：`logs\player_v9_4.log`
> 运行：`python src\popup_player\player_v9_4.py`

V9.4 在 V9.3 基础上实现四项增强，**全部带独立开关，关闭即回退到 V9.3 行为**；
军鼓/电子军鼓的预定轨迹物理弹跳（需求 3）一字未改。

---

## 一、旋律乐器"音高动态映射"（取代固定分区）

**设计**：
- **垂直**：归一化音高（变调后的实际 MIDI 值，`midi_note` 参数）映射到全屏高度——
  高音 → 顶部（`PITCH_MAP_MIN_Y=50`）、中音 → 中部、低音 → 底部（屏幕底部预留 340px 避开 GUI 面板）；
- **水平**：保留各乐器原有水平分区（`MELODIC_POSITIONS` 的 `base_x/zone_width`），
  并按音高偏移：**高音偏左、低音偏右**，形成对角分布。

实现位置：`_calculate_melodic_position(instrument, frequency, current_time, midi_note=None)` 的
`PITCH_MAP` 分支（优先级最高）；`create_popup` 新增 `midi_note` 参数，
`Player._tick` 传入 `midi_note=freq_to_midi(event["frequency"])`。

配置：

```python
PITCH_MAP_ENABLED = True        # 总开关（False → 回到 V9.3 锚点/5模式逻辑）
PITCH_MAP_MIN_Y = 50            # 最高音顶部 y
PITCH_MAP_BOTTOM_MARGIN = 340   # 底部预留（GUI面板280 + 边距60）
```

## 二、大提琴专属"优美曲线"（相位延续，无中断跳变）

**设计**：大提琴在音高映射基础上叠加正弦/余弦飘移（水平 ±50px、垂直 ±45px）。

**解决"中断"问题**：每个旋律乐器维护独立相位字典 `_melodic_phase`；
相位由**连续时间**驱动——`update_melodic_phase(current_time)` 每帧推进
`phase += Δt × CELLO_CURVE_SPEED`。音符间断期间照样推进，新音符出现时
**继承当前相位**，曲线从上次位置继续演进，不会回到起点。

配置：

```python
CELLO_CURVE_ENABLED = True
CELLO_CURVE_AMP_X = 50          # 水平飘移幅度
CELLO_CURVE_AMP_Y = 45          # 垂直飘移幅度
CELLO_CURVE_SPEED = 0.6         # 相位推进速度（弧度/秒）
```

## 三、军鼓 & 电子军鼓（需求 3）

V9.3 预定轨迹物理弹跳**完全保留，一字未改**。
`PHYSICS_PERCUSSION_INSTRUMENTS = {"军鼓", "电子军鼓"}`（边击按需求移出）。

## 四、其他打击乐器"单窗口炫技 + 掉落"（需求 4）

**三种模式**（每乐器最多 1 个活跃窗口，字典 `_drop_windows`）：

| 模式 | 触发条件 | 行为 |
|------|---------|------|
| `swing` 炫技 | 1 秒内被再次触发（高频，`DROP_RAPID_GAP` 判定） | 水平快速摆动（±28px、2.6Hz），持续到音符结束；新触发**复用窗口并重置动画状态**；窗口已掉落中则重建 |
| `hold` 停留 | 普通触发 | 格子阵位置停留 ≥0.45 秒，音符结束（will_play_soon 不含该乐器）后转掉落 |
| `fall` 掉落 | 一次性乐器（全曲仅 1 次）/ 音符结束后 | 立即受重力（0.4 px/帧²）下落，不反弹，出屏销毁 |

- 通用掉落：**所有**非军鼓打击乐器最终都执行重力掉落（0.4 px/帧²，需求范围 0.3~0.5）；
- 本曲一次性乐器（实测 7 种）：开音三角铁、打点镲1、未知打击乐、沙锤、铃铛、闷音三角铁、飞溅镲；
- 窗口尺寸统一使用现有 `POPUP_WIDTH/POPUP_HEIGHT` 常量（您自行修改 290×160 自动生效）。

实现位置：`_spawn_drop_window`（创建/复用）、`_update_drop_windows`（每帧状态机）、
`_destroy_drop_window`；`create_popup` 打击乐路由（physics/drop 双通道）；
`Player.run` 统计每乐器音符总数 → `set_percussion_note_counts`。

配置：

```python
DROP_GRAVITY = 0.4          # 掉落重力
DROP_RAPID_GAP = 1.0        # 高频判定间隔
DROP_HOLD_MIN_TIME = 0.45   # 最短停留时间
DROP_SWING_AMP = 28         # 摆动幅度
DROP_SWING_HZ = 2.6         # 摆动频率
```

## 五、验证结果（离线自动化测试全部通过）

- `py_compile` 通过；
- 音高映射：4 个乐器高音均在 y=50（顶部）、低音均在 y=740（底部），水平限制在各自分区内；
- 相位延续：间断 2 秒后相位 = 1.200 rad（=2s×0.6），曲线位置随相位平滑演进；
- 路由：军鼓→physics、牛铃→drop(非高频/高频)、大提琴→static 全部正确；
- 状态机：hold→fall 转换、fall 重力下落、swing 摆动幅度 56px（峰-峰值）均正确；
- 窗口总数上限仍为 80（`MAX_POPUPS`）。

## 六、Git 提交

```bash
cd /d F:\tranffg
git status
git add src/popup_player/player_v9_3.py src/popup_player/player_v9_4.py docs/player_v9_4_README.md README.md tools/lyrics_timing_helper.py
git commit -m "V9.4：旋律音高动态映射 + 大提琴曲线相位延续 + 非军鼓炫技掉落（含V9.3弹跳预定轨迹）"
```

> 提示：您说 V9.3 尚未提交，上面命令把 V9.3 和 V9.4 一起入库。
