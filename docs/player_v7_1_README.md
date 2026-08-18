# 弹窗音乐演奏器 V7.1 说明文档

## 一、V7.1 修复内容

V7.1 是 V7.0 的修复子版本，解决了三个 pywin32 API 不存在的错误：

| 错误 | 原因 | 修复方案 |
|------|------|---------|
| `win32gui.CreateFont` 不存在 | 当前 pywin32 版本未封装此函数 | 改用 `win32gui.LOGFONT()` + `win32gui.CreateFontIndirect(lf)` |
| `win32gui.SetTimer` 不存在 | 当前 pywin32 版本未封装此函数 | 改用 `ctypes.windll.user32.SetTimer(hwnd, id, ms, None)` |
| `win32gui.KillTimer` 不存在 | 同上 | 改用 `ctypes.windll.user32.KillTimer(hwnd, id)` |
| `win32gui.TextOut` 不存在 | pywin32 用 `ExtTextOut` 替代 | 改用 `win32gui.ExtTextOut(hdc, x, y, 0, None, text, None)` |

另外：
- 窗口标题统一为"人是猫"（与 v6.0 一致，不再用声音类型做标题）
- 窗口内容与 v6.0 tkinter 版本完全一致（乐器/音符/频率/变调）

## 二、验证测试

V7.1 已通过完整生命周期测试：
1. 创建字体（LOGFONT + CreateFontIndirect）→ 成功
2. 注册窗口类 → 成功
3. 创建原生窗口（CreateWindowEx，标题"人是猫"）→ 成功
4. WM_PAINT 绘制（DrawIcon + ExtTextOut 中文文字）→ 成功
5. SetTimer 设置 0.5 秒定时器 → 成功
6. WM_TIMER 触发 → KillTimer + DestroyWindow → 成功
7. WM_DESTROY 清理 → 成功

## 三、运行方法

```
python F:\tranffg\player_v7_1.py
```

日志文件：`F:\tranffg\player_v7_1.log`

## 四、与 V7.0 的差异

仅以下三处代码有变化（其余完全继承 V7.0）：

### 4.1 字体创建（_create_font 方法）
```python
# V7.0（报错）：
_popup_font = win32gui.CreateFont(14, 0, 0, 0, 400, ...)

# V7.1（修复）：
lf = win32gui.LOGFONT()
lf.lfHeight = 14
lf.lfWeight = 400
lf.lfCharSet = win32con.DEFAULT_CHARSET
lf.lfFaceName = "Microsoft YaHei"
_popup_font = win32gui.CreateFontIndirect(lf)
```

### 4.2 文字绘制（WM_PAINT）
```python
# V7.0（报错）：
win32gui.TextOut(hdc, 55, y, line)

# V7.1（修复）：
win32gui.ExtTextOut(hdc, 55, y, 0, None, line, None)
```

### 4.3 定时器（SetTimer / KillTimer）
```python
# V7.0（报错）：
win32gui.SetTimer(hwnd, 1, 500, None)
win32gui.KillTimer(hwnd, wparam)

# V7.1（修复）：
ctypes.windll.user32.SetTimer(hwnd, 1, 500, None)
ctypes.windll.user32.KillTimer(hwnd, wparam)
```

### 4.4 窗口标题
```python
# V7.0：
hwnd = win32gui.CreateWindowEx(..., title, ...)  # title = "错误"/"警告"等

# V7.1：
hwnd = win32gui.CreateWindowEx(..., "人是猫", ...)  # 统一标题
```

## 五、V7.0 功能说明（继承）

所有 V7.0 功能完全保留：
- pywin32 原生 Windows 窗口（CreateWindowEx）
- 集块定位系统（3 个集块 + 3 个屏幕分区）
- 系统图标（IDI_ERROR/IDI_WARNING/IDI_INFORMATION）
- 0.5 秒自动消失
- pygame 声音播放（升降调）
- 人声裁剪静音 + 同步播放
- 声音更换对话框
- 音量调节面板
