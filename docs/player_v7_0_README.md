# 弹窗音乐演奏器 V7.0 说明文档

## 一、程序概述

V7.0 是弹窗音乐演奏器的第七个版本，核心升级是将弹窗窗口从 tkinter `Toplevel` 升级为 **pywin32 原生 Windows 窗口**（`win32gui.CreateWindowEx`）。

每个弹窗窗口：
- 加载对应的 Windows 系统图标（红色 X / 黄色三角 / 蓝色 i）
- 窗口标题对应 Windows 事件类型（错误 / 警告 / 通知等）
- 0.5 秒后自动消失（通过 `SetTimer` 实现）
- 使用集块定位系统在屏幕特定分区中出现

声音仍由 pygame 播放（支持升降调），避免 `MessageBox` 自动播放系统声音导致双重音。

## 二、V7.0 核心改动

### 2.1 tkinter → pywin32 弹窗升级

| 项目 | V6.0 (tkinter) | V7.0 (pywin32) |
|------|---------------|----------------|
| 窗口创建 | `tk.Toplevel()` | `win32gui.CreateWindowEx()` |
| 窗口样式 | tkinter 标准窗口 | 原生 Windows 窗口（标题栏 + 系统图标） |
| 图标 | 无 | 系统图标（IDI_ERROR/IDI_WARNING/IDI_INFORMATION） |
| 自动关闭 | `root.after()` + `withdraw()` | `SetTimer()` + `DestroyWindow()` |
| 消息处理 | tkinter 事件循环 | win32gui 消息泵（工作线程） |
| 线程模型 | 单线程 | 主线程（tkinter）+ 工作线程（win32 消息泵） |

### 2.2 集块定位系统

3 个集块，每个集块有独立的屏幕分区和位置算法：

#### 集块一：沉稳下坠（大提琴）
- **分区**：屏幕左 1/3 区域（0 ~ 640 像素）
- **偏移**：每次 X+50, Y+30（向右下方推进）
- **视觉效果**：形成向右下角"坠落"的阶梯，符合大提琴低音区的厚重感
- **重置逻辑**：碰到屏幕下边缘时，跳回顶部最左侧重新开始

#### 集块二：轻快上升（音乐盒）
- **分区**：屏幕右 1/3 区域（1280 ~ 1920 像素）
- **偏移**：每次 X+40, Y-20（向右上方推进）
- **视觉效果**：形成"喷泉上扬"的阶梯，像音符在飞散
- **重置逻辑**：顶到屏幕上边缘时，重置到底部

#### 集块三：左右摇摆（陶笛 & 音栓风琴）
- **分区**：屏幕中间 1/3 区域（640 ~ 1280 像素）
- **偏移**：X+45 持续向右，Y 交替 +15/-15
- **视觉效果**：形成 S 形蛇形蜿蜒长龙
- **重置逻辑**：碰到右边界时重置到左边界

#### 打击乐
- **分区**：屏幕下半部分随机位置
- **定位**：X 随机（0 ~ 屏幕宽度），Y 随机（屏幕中部 ~ 底部）

## 三、声音 → Windows 窗口类型映射

每种 Windows 声音文件对应一种原生窗口类型（图标 + 标题）：

| 声音文件 | 对应 Windows API | 图标 | 窗口标题 | 图标ID |
|---------|-----------------|------|---------|--------|
| Windows Error.wav | MessageBox(MB_ICONERROR) | 红色 X | 错误 | IDI_ERROR (32513) |
| Windows Critical Stop.wav | MessageBox(MB_ICONSTOP) | 红色 X | 严重错误 | IDI_ERROR (32513) |
| Windows Hardware Fail.wav | MessageBox(MB_ICONERROR) | 红色 X | 硬件故障 | IDI_ERROR (32513) |
| Windows Battery Critical.wav | MessageBox(MB_ICONSTOP) | 红色 X | 电量严重不足 | IDI_ERROR (32513) |
| Windows Exclamation.wav | MessageBox(MB_ICONEXCLAMATION) | 黄色三角 | 警告 | IDI_WARNING (32515) |
| Windows Battery Low.wav | SystemParametersInfo | 黄色三角 | 电量低 | IDI_WARNING (32515) |
| Windows Pop-up Blocked.wav | Custom | 黄色三角 | 弹出窗口已阻止 | IDI_WARNING (32515) |
| Windows Default.wav | MessageBox(MB_OK) | 应用图标 | 消息 | IDI_APPLICATION (32512) |
| Windows Ding.wav | MessageBox(MB_ICONASTERISK) | 蓝色 i | 提示 | IDI_INFORMATION (32516) |
| Windows Balloon.wav | Shell_NotifyIcon(NIF_INFO) | 蓝色 i | 气球通知 | IDI_INFORMATION (32516) |
| Windows Notify.wav | Shell_NotifyIcon(NIF_INFO) | 蓝色 i | 通知 | IDI_INFORMATION (32516) |
| chimes.wav | Shell_NotifyIcon(NIF_INFO) | 蓝色 i | 系统提示 | IDI_INFORMATION (32516) |

**重要说明**：V7.0 不实际调用 `MessageBox` 或 `Shell_NotifyIcon`，因为它们会自动播放系统声音，与 pygame 播放的声音重复。V7.0 用 `CreateWindowEx` 创建外观相同的原生窗口，声音由 pygame 单独播放（支持升降调）。

## 四、乐器 → 声音 → 窗口类型对应表

### 旋律乐器

| 乐器 | 声音文件 | 窗口标题 | 图标 | 集块 |
|------|---------|---------|------|------|
| 大提琴 | Windows Balloon.wav | 气球通知 | 蓝色 i | 集块一（沉稳下坠） |
| 陶笛 | Windows Notify.wav | 通知 | 蓝色 i | 集块三（左右摇摆） |
| 音乐盒 | chimes.wav | 系统提示 | 蓝色 i | 集块二（轻快上升） |
| 音栓风琴 | Windows Battery Critical.wav | 电量严重不足 | 红色 X | 集块三（左右摇摆） |

### 打击乐（v6.0 四组制）

| 组别 | 乐器 | 声音文件 | 窗口标题 | 图标 |
|------|------|---------|---------|------|
| 组1 | 低音鼓 | Windows Default.wav | 消息 | 应用图标 |
| 组2 | 军鼓/边击/拍手/踩镲 | Windows Critical Stop.wav | 严重错误 | 红色 X |
| 组3 | 牛铃 | Windows Ding.wav | 提示 | 蓝色 i |
| 组4 | 高音地嗵/镲片/击木/三角铁/沙锤 | Windows Error.wav | 错误 | 红色 X |

## 五、运行方法

```
python F:\tranffg\player_v7_0.py
```

### 运行前检查
1. 确保已安装 pywin32：`pip install pywin32`
2. 确保已安装 librosa、pydub、pygame
3. 确保 `F:\tranffg\midi_analysis.json` 存在
4. 确保 `D:\FFOutput\人是猫_人声.wav` 存在

### 运行流程
1. 程序启动 → 预加载声音 → 加载并裁剪人声静音
2. 开始播放 → 每个事件触发时：
   - pygame 播放对应声音（带升降调）
   - Win32PopupManager 创建原生 Windows 弹窗
   - 弹窗按集块定位系统出现在屏幕特定位置
   - 0.5 秒后弹窗自动消失
3. 第一个事件触发时同时播放人声

## 六、控制面板说明

控制面板使用 tkinter（后台工具，非视觉效果）：

| 按钮 | 功能 |
|------|------|
| 停止 | 停止播放，关闭所有弹窗 |
| 更换声音 | 打开声音更换对话框，运行时替换乐器声音 |
| 音量调节 | 实时调节乐器总音量和人声音量 |

状态显示区域显示：
- 当前时间 / 总时长
- 同时活跃乐器数
- 最近 1.5 秒内事件数
- 主音量百分比
- 活跃弹窗数（V7.0 新增）
- 每个活跃乐器的最新音符信息

## 七、如何修改乐器声音

### 方法一：运行时修改（推荐）
1. 点击「更换声音」按钮
2. 在对应乐器的 Listbox 中选择新的 WAV 文件
3. 点击「应用更换」
4. 程序会自动清除旧缓存 → 重新分析基频 → 重算 pitch_shift → 重新预加载

### 方法二：代码层面修改
在 `player_v7_0.py` 中修改以下常量：

```python
# 旋律乐器声音映射（第 ~90 行）
MELODIC_MAP = {
    "Cello":           ("Windows Balloon.wav",            "大提琴"),
    "Ocarina":         ("Windows Notify.wav",             "陶笛"),
    "Music Box":       ("chimes.wav",                     "音乐盒"),
    "Drawbar Organ":   ("Windows Battery Critical.wav",   "音栓风琴"),
}

# 打击乐声音映射（第 ~100 行）
PERCUSSION_MAP = {
    35: ("Windows Default.wav",       "低音鼓"),
    38: ("Windows Critical Stop.wav", "军鼓"),
    # ...
}
```

### 修改人声文件
```python
VOCALS_PATH = r"D:\FFOutput\人是猫_人声.wav"  # 第 ~65 行
```

### 修改窗口自动关闭时间
```python
POPUP_TIMEOUT_MS = 500  # 第 ~78 行，单位毫秒
```

### 修改集块偏移参数
在 `Win32PopupManager.__init__` 中（约第 ~230 行）：
```python
self._blocks = {
    1: {
        "offset_x": 50,   # 大提琴 X 偏移
        "offset_y": 30,   # 大提琴 Y 偏移
        ...
    },
    2: {
        "offset_x": 40,   # 音乐盒 X 偏移
        "offset_y": -20,   # 音乐盒 Y 偏移
        ...
    },
    3: {
        "offset_x": 45,   # 陶笛&音栓风琴 X 偏移
        "offset_y": 15,   # 陶笛&音栓风琴 Y 交替幅度
        ...
    },
}
```

## 八、技术架构

```
主线程 (tkinter)
├── 控制面板 (按钮、状态显示、进度条)
├── _tick() 事件循环
│   ├── pygame 播放声音
│   └── popup_manager.create_popup() → 放入队列
└── root.mainloop()

工作线程 (win32gui)
├── 初始化：加载图标、创建字体、注册窗口类
├── 主循环：
│   ├── 从队列取出弹窗请求
│   ├── CreateWindowEx 创建原生窗口
│   ├── SetWindowPos 定位
│   ├── ShowWindow 显示（不抢焦点）
│   ├── SetTimer 设置 0.5s 自动关闭
│   └── PumpWaitingMessages 处理消息泵
├── WM_PAINT → 绘制图标 + 文字
├── WM_TIMER → KillTimer + DestroyWindow
└── WM_DESTROY → 清理窗口数据
```

## 九、日志文件

日志路径：`F:\tranffg\player_v7_0.log`

记录内容：
- 声音预加载进度
- 人声裁剪信息（前导静音、尾部静音、裁剪后时长）
- 每个事件的详细信息（乐器、音符、频率、变调）
- 弹窗创建/销毁信息
- 错误和异常信息
