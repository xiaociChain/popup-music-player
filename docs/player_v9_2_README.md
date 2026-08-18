# 弹窗音乐演奏器 V9.2 修复版说明

> 主程序：`src\popup_player\player_v9_2.py` ｜ 日志：`logs\player_v9_2.log`
> 运行：`python src\popup_player\player_v9_2.py`

## 本版修复内容（相对 V9.1）

### 修复 1：物理弹跳出生点空区间 BUG（致命）

**现象**：启动后第一个物理打击音符（军鼓/电子军鼓/边击）触发时抛异常：

```
ValueError: empty range in randrange(1600, 1571)
Exception in thread Thread-1 (_worker_loop)
```

**原因**：右侧出生点的随机区间写反了方向。在 1920 宽屏幕上：
`randint(screen_w - 320, screen_w - 350)` = `randint(1600, 1570)`，起点大于终点 → 空区间。
（左侧区间 `randint(0, max(320-350, 0))` 虽不报错，但永远取 0，也一并修正。）

**连锁反应**：该异常发生在弹窗工作线程且无兜底 → 工作线程死亡 →
所有弹窗（静态+物理）停止创建、歌词 `tick()` 停止执行（歌词窗口本身已创建，
但再也没有线程给它喂时间）→ 表现为"弹窗不显示 + 歌词不显示"。

**修复**：
- 右侧出生点改为「窗口右缘落在右侧边缘带内」：`x ∈ [screen_w - WIDTH - MARGIN, screen_w - WIDTH]`；
- 左侧出生点改为 `0 ~ MARGIN` 内随机（原来固定为 0）；
- 两种区间都加了窄屏防护，任何分辨率下都不会再出现空区间/出屏。

### 修复 2：工作线程全面容错（防御性）

工作线程的三处新代码全部加异常兜底，今后任何单点错误只写日志、不再杀死线程：

| 位置 | 兜底内容 |
|------|---------|
| `_worker_loop` 物理请求分支 | `try/except` 包住 `_spawn_physics_window` |
| `_worker_loop` 每帧物理更新 | `try/except` 包住 `_update_physics` |
| `_worker_loop` 每帧歌词刷新 | `try/except` 包住 `set_current_time` + `tick` |

## 验证结果

- `py_compile` 通过；模块导入通过；
- 出生点区间在 1920 / 1366 / 1024 / 800 四种屏宽下各模拟 2000 次，无异常、无出屏；
- LRC 解析通过（您新打点的 51 行时间戳，首行 2.34s、末行 127.62s，时间轴单调）；
- 三处异常兜底与版本标识检查全部通过。

## 运行

```bash
python src\popup_player\player_v9_2.py
```

预期表现：音符弹窗正常出现；军鼓/电子军鼓/边击从左右边缘弹跳；顶部歌词悬浮窗随演唱更新。

## Git 提交

```bash
cd /d F:\tranffg
git status
git add src/popup_player/player_v9_2.py docs/player_v9_2_README.md README.md
git commit -m "V9.2 修复：物理弹跳出生点空区间 BUG + 工作线程容错"
```
