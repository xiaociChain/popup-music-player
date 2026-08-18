# 弹窗音乐演奏器 V7.5 — 使用说明

## 概述

V7.5 在 V7.4 基础上实现「动态偏移、智能弹跳、趣味动画」三大升级，让弹窗演奏更有层次感和趣味性。

---

## V7.5 新增功能

### 1. 生成位置动态偏移（蛇形布局）

每个乐器维护一个生成计数器 `gen_count`，每次创建窗口时递增。

- **旋律乐器**：5列换行的蛇形布局
  - `x = base_x + (count % 5) * offset_x + random(±5px)`
  - `y = base_y + (count // 5) * offset_y + random(±5px)`

- **打击乐器**：右下角向左上方斜向延伸
  - `x = base_x + (count % 5) * (-20) + random(±5px)`
  - `y = base_y + (count // 5) * (-30) + random(±5px)`

### 2. 弹跳窗口水平速度与游走

旋律窗口落地反弹时，赋予随机水平速度：

```python
self.vx = random.uniform(-4, 4)
```

- 每帧应用 `vx` 移动窗口横向位置
- 空气阻力 `vx *= 0.99` 逐渐减速
- 碰到屏幕边缘反向并保留 80% 速度

效果：两个弹跳窗口在任务栏上方自然游走、漂移。

### 3. 每乐器最多 2 个弹跳窗口

新增 `count_active_bouncing()` 方法：

```python
def count_active_bouncing(self, instrument, exclude=None):
    count = 0
    for state in self._windows:
        if (state.instrument == instrument
                and not state.destroyed
                and state is not exclude
                and state.state in (APPEARING, FALLING, THROWN_UP)):
            count += 1
    return count
```

落地时检查：
- 活跃窗口数 < 2 → 正常反弹
- 活跃窗口数 >= 2 → 不反弹，直接下落销毁

效果：即使乐器持续发声，屏幕上每种乐器最多只有 2 个窗口弹跳，CPU 占用稳定。

### 4. Toast 堆叠随机倒塌

- 堆叠 >= 5 个时，有 15% 概率触发倒塌
- 倒塌时所有 Toast 窗口：
  - 向上飘（`vy = random(-8, -4)`）
  - 水平散开（`vx = random(-5, 5)`）
  - X 轴正弦摇摆（3Hz，振幅 20px，随时间衰减）
- 倒塌后清空堆叠，重新开始

摇摆公式：
```python
sway = 20 * exp(-t * 0.5) * sin(2 * pi * 3 * t)
x = base_x + sway + vx * t
```

### 5. 分区调整

四个旋律乐器明确分区，步长各不相同：

| 乐器 | 基础位置 | 水平步长 | 垂直步长 | 屏幕区域 |
|------|----------|----------|----------|----------|
| 大提琴 | (50, 50) | 60 | 40 | 左侧 |
| 陶笛 | (700, 50) | 50 | 30 | 中左 |
| 音栓风琴 | (900, 150) | 40 | 30 | 中右 |
| 音乐盒 | (1350, 50) | 50 | 40 | 右侧 |

打击乐：从右下角 `(screen_w - 350, screen_h - 148)` 向左上方斜向延伸。

### 6. 状态面板增强

状态面板新增显示：
- 弹跳窗口数（含上限提示）
- Toast 堆叠数
- 即将发声的乐器列表
- 每个乐器的弹跳窗口计数

---

## 可调节参数

| 参数名 | 默认值 | 说明 |
|--------|--------|------|
| `MAX_WINDOWS` | 50 | 全局最大窗口数 |
| `MAX_BOUNCE_WINDOWS_PER_INSTRUMENT` | 2 | 每乐器最多弹跳窗口数 |
| `BOUNCE_VX_RANGE` | 4 | 反弹水平速度范围 (±4) |
| `GEN_OFFSET_RANDOM` | 5 | 生成位置随机偏移 (±5px) |
| `TOAST_AVALANCHE_THRESHOLD` | 5 | 触发倒塌的最小堆叠数 |
| `TOAST_AVALANCHE_PROBABILITY` | 0.15 | 倒塌概率 (15%) |
| `TOAST_MAX_STACK` | 8 | 最大 Toast 堆叠数 |
| `BOUNCE_DAMPING` | 0.7 | 反弹能量保留系数 |
| `GRAVITY` | 0.6 | 每帧重力加速度 |
| `DISPLAY_TIME` | 0.4 | 旋律乐器固定显示时间(秒) |
| `LOOKAHEAD_TIME` | 1.0 | "即将发声"预扫描窗口(秒) |

---

## 窗口状态机

```
旋律乐器:  APPEARING → FALLING → (落地反弹) → FALLING → ... → (停止发声) → 销毁
打击乐器:  THROWN_UP → FALLING → (落地重扔) → THROWN_UP → ... → (停止发声) → 销毁
Toast:     TOAST_STATIC → (显示超时/倒塌) → TOAST_FALLING → 销毁
```

---

## 运行方式

```bash
python F:\tranffg\player_v7_5.py
```

### 依赖文件

| 文件 | 路径 | 说明 |
|------|------|------|
| MIDI 分析数据 | `F:\tranffg\midi_analysis.json` | 乐器、音符时间、音高等 |
| 人声文件 | `D:\FFOutput\人是猫_人声.wav` | 原始人声（自动裁剪静音） |
| 裁剪后人声 | `F:\tranffg\vocals_trimmed.wav` | 自动生成 |
| 日志文件 | `F:\tranffg\player_v7_5.log` | 运行日志 |
| 系统声音 | `C:\Windows\Media\*.wav` | Windows 系统声音文件 |

### GUI 操作

- **停止**：停止播放并退出
- **更换声音**：为每个乐器选择不同的 WAV 文件
- **音量调节**：调节乐器总音量和人声音量

---

## V7.5 vs V7.4 对比

| 特性 | V7.4 | V7.5 |
|------|------|------|
| 生成位置 | 固定坐标，直线堆叠 | 蛇形布局 + 随机偏移 |
| 弹跳窗口 | 纯垂直弹跳 | 带水平速度游走 |
| 弹跳数量 | 无限制 | 每乐器最多 2 个 |
| Toast 堆叠 | 到顶全部下落 | 随机倒塌事件 + 摇摆效果 |
| 分区 | 粗略三分区 | 四乐器明确分区 |
| CPU 占用 | 可能较高 | 严格控制，稳定 |

---

## 技术要点

- **Win32 原生窗口**：`CreateWindowEx` + `WS_EX_TOPMOST | WS_EX_NOACTIVATE`
- **批量更新**：`BeginDeferWindowPos` / `DeferWindowPos` / `EndDeferWindowPos`
- **60fps 动画**：工作线程独立循环，帧率控制
- **线程安全**：队列通信，主线程发指令，工作线程处理
- **声音引擎**：pygame.mixer 64 声道，librosa 变调，缓存预加载
- **人声同步**：pydub 裁剪静音，第一个音符触发人声播放
