# 弹窗音乐演奏器 V7.4 说明文档

## 一、V7.3 问题分析

用户反馈 V7.3 存在四个问题，分析如下：

### 问题 1：旋律乐器瞬移
- **现象**：窗口碰到任务栏后瞬移回起始位置
- **原因**：`reset_to_appearing()` 直接把 `x, y` 设回 `home_x, home_y`
- **修复**：改为物理反弹 `vy = -abs(vy) * 0.7`，窗口在任务栏上反复弹跳

### 问题 2：窗口太少
- **现象**：每种乐器只有 1 个窗口在跳，看不到堆叠效果
- **原因**：`_instrument_windows` 是 dict，以乐器名为键，每个乐器只存 1 个 AnimationState
- **修复**：改为 `_windows` 列表，每次事件创建新窗口，不再复用

### 问题 3：打击乐"左脚踩右脚"
- **现象**：打击乐窗口复用时从半空获得向上速度，飞出屏幕；结束时从上方掉下
- **原因**：`reset_to_thrown()` 只重置速度，没有重置位置到右下角
- **修复**：落地时如果即将发声，重置位置到右下角 `x = screen_w - 300 - 30`，`y = ground_y`

### 问题 4：Toast 太慢
- **现象**：win10toast 系统通知有延迟，无法快速堆叠
- **原因**：win10toast 调用 `Shell_NotifyIcon`，受系统动画和专注助手限制
- **修复**：放弃 win10toast，改用自定义堆叠窗口（深色背景 + 白色文字）

## 二、V7.4 核心改动

### 2.1 多窗口系统（每次创建新窗口）

```
V7.3: _instrument_windows = {乐器名: AnimationState}  → 每种乐器1个窗口
V7.4: _windows = [AnimationState, ...]                 → 每次事件1个新窗口
```

- 旋律乐器连续发声时，多个窗口依次出现，向下堆叠
- 容量上限 `MAX_WINDOWS = 50`，超过时移除最早的下落中窗口

### 2.2 旋律乐器：物理反弹

```
窗口出现 → 固定位置显示 0.4s → 自由落体 → 碰到任务栏
                                              ↓
                                     will_play_soon?
                                       ↓        ↓
                                      是        否
                                       ↓        ↓
                                   物理反弹    继续掉落
                                   vy=-vy*0.7  出屏幕销毁
```

- **反弹**：`vy = -abs(vy) * 0.7`（保留 70% 能量）
- **最低速度**：`abs(vy) < 3` 时设为 `-5`（防止反弹太低卡在地面）
- **不再发声时**：窗口从地面继续下落出屏幕销毁

### 2.3 打击乐器（pinball）：从右下角扔出

```
窗口出现(右下角) → 向上初速度 → 上升 → 下落 → 碰任务栏
                                                    ↓
                                           will_play_soon?
                                             ↓        ↓
                                            是        否
                                             ↓        ↓
                                        重置到右下角  销毁
                                        重新扔出
```

- **修复 V7.3 bug**：落地时重置位置到右下角 `x = screen_w - 300 - 30`，`y = ground_y`
- **不再从半空获得速度**：位置和速度同时重置

### 2.4 Toast 组：自定义堆叠窗口

```
第1个 Toast → 右下角出现（y=952）
第2个 Toast → 上方堆叠（y=877）
第3个 Toast → 继续堆叠（y=802）
...
第8个 Toast → 堆到顶部（y=427）
第9个 Toast → 全部下落消失！然后重新从底部开始堆叠
```

- **不用 win10toast**：改用自定义窗口（深色背景 RGB 30,30,30 + 白色文字）
- **堆叠间距**：每个 Toast 向上偏移 `70 + 5 = 75px`
- **最大堆叠**：8 个，到顶后全部下落
- **下落**：所有 Toast 同时进入 `TOAST_FALLING` 状态，自由落体后销毁

### 2.5 AnimationState 状态机

V7.4 新增两个 Toast 状态：

| 状态 | 用途 | 行为 |
|------|------|------|
| APPEARING | 旋律：固定显示 | 显示 0.4s 后进入 FALLING |
| FALLING | 旋律/打击：下落 | 重力加速，碰地面后反弹或销毁 |
| THROWN_UP | 打击：向上飞 | 受重力减速，vy>0 时进入 FALLING |
| TOAST_STATIC | Toast：静态显示 | 从右侧滑入，显示 2s 后进入 TOAST_FALLING |
| TOAST_FALLING | Toast：下落消失 | 自由落体出屏幕后销毁 |

## 三、与 V7.3 对比

| 特性 | V7.3 | V7.4 |
|------|------|------|
| 窗口管理 | 按乐器复用（dict） | 全局列表（list） |
| 旋律落地 | 瞬移回原位 | 物理反弹 |
| 打击落地 | 只重置速度（bug） | 重置位置+速度 |
| Toast | win10toast 系统通知 | 自定义堆叠窗口 |
| 窗口总数 | 11（每乐器1个） | 最多 50（每次新建） |
| Toast 堆叠 | 不支持 | 向上堆叠到顶后全部掉落 |

## 四、物理参数

| 参数 | 值 | 说明 |
|------|------|------|
| GRAVITY | 0.6 px/frame² | 每帧垂直速度增加 0.6 |
| BOUNCE_DAMPING | 0.7 | 反弹保留 70% 能量 |
| DISPLAY_TIME | 0.4s | 旋律固定显示时间 |
| LOOKAHEAD_TIME | 1.0s | "即将发声"扫描范围 |
| MAX_WINDOWS | 50 | 最大同时活跃窗口数 |
| TOAST_MAX_STACK | 8 | Toast 最大堆叠数量 |
| TOAST_DISPLAY_TIME | 2.0s | Toast 显示时间 |

## 五、运行方法

```
python F:\tranffg\player_v7_4.py
```

日志文件：`F:\tranffg\player_v7_4.log`

## 六、如何修改参数

### 修改反弹强度
```python
BOUNCE_DAMPING = 0.7  # 0=不反弹, 1=完全弹性
```

### 修改显示时间
```python
DISPLAY_TIME = 0.4  # 旋律乐器固定显示时间（秒）
```

### 修改窗口容量
```python
MAX_WINDOWS = 50  # 最大同时活跃窗口数
```

### 修改 Toast 堆叠
```python
TOAST_MAX_STACK = 8     # 到顶后全部掉落
TOAST_DISPLAY_TIME = 2.0  # 显示时间
```

### 修改旋律乐器位置
在 `MELODIC_POSITIONS` 字典中修改起始位置和偏移量。

### 修改打击乐动画分组
在 `PERCUSSION_ANIM_MAP` 中将 "toast" 改为 "pinball"（反之亦然）。

## 七、继承功能

- V7.3：DeferWindowPos 批量更新 + "即将发声"预扫描
- V7.2：DeferWindowPos + 60fps 动画引擎
- V7.1：pywin32 API 修复（LOGFONT / ctypes / ExtTextOut）
- V7.0：原生 Windows 窗口 + 系统图标
- V6.0：打击乐四组制
- V5.0：音栓风琴声音
- V4.1：Listbox 替代 Combobox
- V4.0：声音更换 + 音量调节
- V3.0：人声裁剪静音 + 同步播放
