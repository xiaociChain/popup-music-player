# 弹窗音乐演奏器 V7.2 说明文档

## 一、V7.2 核心升级

V7.2 将弹窗从静态定位升级为**数学曲线 + 物理沙盒动画系统**。每个窗口沿独特的数学曲线或物理轨迹运动，配合 60fps 动画引擎实现流畅视觉效果。

## 二、七种动画类型

### 创意一：数学曲线之舞（旋律乐器）

| 乐器 | 动画类型 | 数学公式 | 视觉效果 |
|------|---------|---------|---------|
| 大提琴 | 正弦波 | X = speed·t, Y = center_y + amp·sin(2π·f·t) | 从左到右水平移动，Y 轴正弦波上下起伏，像游动的蛇 |
| 音乐盒 | 利萨如曲线 | X = cx + Ax·sin(3·2πf·t + π/2), Y = cy + Ay·sin(2·2πf·t) | 复杂的 8 字形/花瓣形轨迹，象征清脆华丽音色 |
| 陶笛 | 螺旋上升 | angle = 3t, radius = 50 + 15t, Y -= 25t | 围绕中心点旋转并缓慢上升，像 DNA 螺旋 |
| 音栓风琴 | 螺旋上升 | 同陶笛（共用集块三） | 同上 |

### 创意二：物理沙盒（打击乐器）

| 乐器 | 动画类型 | 物理模拟 | 视觉效果 |
|------|---------|---------|---------|
| 低音鼓 | 桌面弹珠 | 重力 vy+=0.8, 反弹 vy=-vy·0.75, 摩擦 vx*=0.99 | 从顶部落下，碰任务栏反弹，滚到边缘消失 |
| 军鼓组 | 粒子喷泉 | 向上喷射 vy=-25, 重力下落 | 从底部中央向上喷射，抛物线落下 |
| 牛铃 | 同心圆 | X = cx + r·cos(θ), Y = cy + r·sin(θ) | 围绕屏幕中心匀速圆周运动 |
| 其余打击乐 | Toast 通知 | 滑入+旋转+融化 | 右下角滑入，旋转抖动，融化消失 |

### 创意三：Toast 通知（其余打击乐）

三阶段动画：

1. **滑入阶段**（0~0.3秒）：
   - 从屏幕右侧外滑入到右下角
   - 同时做 2-3 圈快速旋转抖动（Y 轴高频振荡，振幅随进度衰减）

2. **显示阶段**（0.3~2.0秒）：
   - 静止在屏幕右下角
   - 深色背景（RGB 30,30,30）+ 白色文字

3. **融化阶段**（最后 0.5 秒）：
   - 窗口从顶部开始"融化"塌陷
   - 顶部向下移动（y 增大），高度减小
   - 底部位置保持固定
   - 最终高度归零，窗口消失

## 三、动画引擎架构

```
主线程 (tkinter)
├── _tick() 事件循环
│   ├── pygame 播放声音
│   └── popup_manager.create_animated_popup() → 放入队列
└── root.mainloop()

工作线程 (60fps 动画引擎)
├── 每帧循环 (~16ms):
│   1. _process_creation_queue()
│   │   ├── 从队列取出请求
│   │   ├── CreateWindowEx 创建窗口
│   │   ├── 创建 AnimationState
│   │   └── ShowWindow 显示
│   2. 动画更新
│   │   ├── 遍历所有活跃窗口
│   │   ├── state.update(t) 计算新位置
│   │   └── 收集过期窗口
│   3. _batch_update_positions()
│   │   ├── BeginDeferWindowPos(n)
│   │   ├── DeferWindowPos(hdwp, hwnd, ...)
│   │   └── EndDeferWindowPos(hdwp)
│   4. 销毁过期窗口
│   5. PumpWaitingMessages (WM_PAINT)
│   └── 帧率控制 sleep(剩余时间)
```

## 四、性能优化

### DeferWindowPos 批量更新
- 一帧内所有窗口的位置更新通过 `BeginDeferWindowPos` / `DeferWindowPos` / `EndDeferWindowPos` 批量提交
- 避免逐个 `SetWindowPos` 的性能开销
- 如果 `DeferWindowPos` 失败，自动回退到逐个更新

### SWP_NOSIZE 优化
- 普通窗口：使用 `SWP_NOSIZE` 标志，仅更新位置（更快）
- 融化窗口：不使用 `SWP_NOSIZE`，同时更新位置和尺寸

### 帧率控制
- 目标 60fps（每帧 16.67ms）
- 使用 `time.perf_counter()` 高精度计时
- 帧完成后计算剩余时间并 sleep，避免 CPU 空转

## 五、屏幕分区

| 分区 | 范围 | 乐器 | 动画 |
|------|------|------|------|
| 左 1/3 | 0~640px | 大提琴 | 正弦波 |
| 中 1/3 | 640~1280px | 陶笛 & 音栓风琴 | 螺旋上升 |
| 右 1/3 | 1280~1920px | 音乐盒 | 利萨如 |
| 全屏 | 0~1920px | 低音鼓 | 桌面弹珠（顶部随机落下） |
| 底部中央 | 960±60px | 军鼓组 | 粒子喷泉 |
| 屏幕中心 | 960, 460 | 牛铃 | 同心圆 |
| 右下角 | 1600, 920 | 其余打击乐 | Toast 通知 |

## 六、物理参数

| 参数 | 值 | 说明 |
|------|------|------|
| GRAVITY | 0.8 px/frame² | 每帧垂直速度增加 0.8 |
| FRICTION | 0.99 | 每帧水平速度乘以 0.99 |
| BOUNCE | 0.75 | 反弹时保留 75% 能量 |
| TASKBAR_HEIGHT | 48px | 任务栏高度估算 |

## 七、运行方法

```
python F:\tranffg\player_v7_2.py
```

日志文件：`F:\tranffg\player_v7_2.log`

## 八、如何修改动画参数

### 修改数学曲线参数
在 `Win32AnimationManager._calc_params()` 方法中（约第 ~400 行）：

```python
# 正弦波（大提琴）参数
return {
    "amplitude": min(self.screen_h * 0.15, 120),  # 振幅
    "frequency": 0.4,                              # 频率（Hz）
    "speed": zone_w / 1.5,                         # 水平速度
}

# 利萨如（音乐盒）参数
return {
    "amplitude_x": 120,    # X 振幅
    "amplitude_y": 80,     # Y 振幅
    "freq_a": 3,           # X 频率系数
    "freq_b": 2,           # Y 频率系数
    "delta": math.pi / 2,  # 相位差
}
```

### 修改物理参数
在配置常量区（约第 ~75 行）：
```python
GRAVITY = 0.8      # 重力
FRICTION = 0.99    # 摩擦
BOUNCE = 0.75      # 弹性
```

### 修改动画持续时间
在 `ANIM_DURATIONS` 字典中（约第 ~140 行）：
```python
ANIM_DURATIONS = {
    "sine_wave": 1.5,   # 大提琴
    "lissajous": 1.5,   # 音乐盒
    "spiral_up": 1.5,   # 陶笛 & 音栓风琴
    "pinball": 2.0,     # 低音鼓
    "fountain": 1.5,    # 军鼓组
    "circle": 2.0,      # 牛铃
    "toast": 2.5,       # Toast 通知
}
```

### 修改乐器→动画映射
在 `MELODIC_ANIM_MAP` 或 `PERCUSSION_ANIM_MAP` 中修改映射关系。

## 九、继承功能

V7.2 完整继承以下功能：
- V7.1：pywin32 API 修复（CreateFontIndirect / ctypes.SetTimer / ExtTextOut）
- V7.0：原生 Windows 窗口 + 系统图标
- V6.0：打击乐四组制
- V5.0：音栓风琴声音
- V4.1：Listbox 替代 Combobox
- V4.0：声音更换 + 音量调节
- V3.0：人声裁剪静音 + 同步播放
