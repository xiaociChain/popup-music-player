# -*- coding: utf-8 -*-
"""
Windows 弹窗声音试听程序（极简版）
====================================
功能：点击按钮 -> 弹出模拟 Windows 系统弹窗 + 播放对应的系统声音 WAV 文件
使用方法：python sound_tester.py

设计思路：
    1. 闹钟 10 个只留 Alarm01，来电铃声 10 个只留 Ring01，其余全部保留
    2. 每个按钮对应一个去重后的声音文件
    3. 点击按钮时：
       - 用 winsound.PlaySound 异步播放 WAV 文件（唯一声音来源，不会有额外音）
       - 同时用 tkinter Toplevel 弹出模拟系统弹窗（外观与 Windows 系统弹窗一致）
    4. 弹窗标题统一为"人是猫"，2.5 秒后自动关闭

为什么不用真实的 MessageBoxW？
    MessageBoxW 内部会强制调用 MessageBeep 播放系统声音，
    与 winsound.PlaySound 播放的 WAV 文件重叠，导致同时听到两个声音。
    改用 tkinter Toplevel 模拟系统弹窗外观，声音只来自 winsound.PlaySound。
"""

# ============================================================
# 导入库
# ============================================================
import tkinter as tk          # GUI 界面 + 弹窗窗口
import winsound              # 播放 Windows WAV 声音
import os                    # 文件路径操作
import json                  # JSON 读写（保存去重列表）
from pathlib import Path

# 路径重构：项目根目录（tools/ 的上一级）
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

# ============================================================
# Windows 系统声音文件目录
# ============================================================
MEDIA_DIR = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Media")

# ============================================================
# 去重后的声音列表
# 规则：
#   - 闹钟 10 个 -> 只保留 Alarm01.wav
#   - 来电铃声 10 个 -> 只保留 Ring01.wav
#   - 系统事件 38 个 -> 全部保留（每个都不同）
#   - 语音助手 5 个 -> 全部保留
#   - 经典声音 7 个 -> 全部保留
# 合计：38 + 1 + 1 + 5 + 7 = 52 个
#
# 每个条目的字段：
#   file : WAV 文件名（不含路径，路径统一为 C:\Windows\Media\）
#   cat  : 分类名称
#   desc : 中文描述
#   icon : tkinter 系统图标名称（"error"/"warning"/"info"/"question"/None）
# ============================================================
SOUNDS = [
    # ==================== 系统事件（38 个）====================
    {"file": "Windows Background.wav",             "cat": "系统事件", "desc": "默认响声/星号/感叹号",       "icon": "info"},
    {"file": "Windows Balloon.wav",                "cat": "系统事件", "desc": "气球提示",                 "icon": "info"},
    {"file": "Windows Battery Critical.wav",       "cat": "系统事件", "desc": "电池严重短缺警报",           "icon": "error"},
    {"file": "Windows Battery Low.wav",            "cat": "系统事件", "desc": "电池不足警报",              "icon": "warning"},
    {"file": "Windows Critical Stop.wav",          "cat": "系统事件", "desc": "关键性停止（错误）",         "icon": "error"},
    {"file": "Windows Default.wav",                "cat": "系统事件", "desc": "默认响声（备用）",           "icon": None},
    {"file": "Windows Ding.wav",                   "cat": "系统事件", "desc": "提示音",                   "icon": "info"},
    {"file": "Windows Error.wav",                  "cat": "系统事件", "desc": "程序出错",                  "icon": "error"},
    {"file": "Windows Exclamation.wav",            "cat": "系统事件", "desc": "感叹号（警告）",             "icon": "warning"},
    {"file": "Windows Feed Discovered.wav",        "cat": "系统事件", "desc": "已发现源",                  "icon": "info"},
    {"file": "Windows Foreground.wav",             "cat": "系统事件", "desc": "前台切换",                  "icon": "info"},
    {"file": "Windows Hardware Fail.wav",          "cat": "系统事件", "desc": "设备未能连接",               "icon": "error"},
    {"file": "Windows Hardware Insert.wav",        "cat": "系统事件", "desc": "设备连接（USB 插入）",       "icon": "info"},
    {"file": "Windows Hardware Remove.wav",        "cat": "系统事件", "desc": "设备断开（USB 拔出）",       "icon": "info"},
    {"file": "Windows Information Bar.wav",        "cat": "系统事件", "desc": "通知栏",                   "icon": "info"},
    {"file": "Windows Logoff Sound.wav",           "cat": "系统事件", "desc": "Windows 注销",              "icon": "info"},
    {"file": "Windows Logon.wav",                  "cat": "系统事件", "desc": "Windows 登录",              "icon": "info"},
    {"file": "Windows Menu Command.wav",           "cat": "系统事件", "desc": "菜单命令",                  "icon": "info"},
    {"file": "Windows Message Nudge.wav",          "cat": "系统事件", "desc": "消息闪屏振动",               "icon": "info"},
    {"file": "Windows Minimize.wav",               "cat": "系统事件", "desc": "最小化",                   "icon": "info"},
    {"file": "Windows Navigation Start.wav",       "cat": "系统事件", "desc": "启动导航",                  "icon": "info"},
    {"file": "Windows Notify Calendar.wav",        "cat": "系统事件", "desc": "日历提醒",                  "icon": "info"},
    {"file": "Windows Notify Email.wav",           "cat": "系统事件", "desc": "新邮件通知",                "icon": "info"},
    {"file": "Windows Notify Messaging.wav",       "cat": "系统事件", "desc": "即时消息通知",              "icon": "info"},
    {"file": "Windows Notify System Generic.wav",  "cat": "系统事件", "desc": "系统通知",                  "icon": "info"},
    {"file": "Windows Notify.wav",                 "cat": "系统事件", "desc": "通知（备用）",              "icon": "info"},
    {"file": "Windows Pop-up Blocked.wav",         "cat": "系统事件", "desc": "阻止弹出窗口",              "icon": "warning"},
    {"file": "Windows Print complete.wav",         "cat": "系统事件", "desc": "打印结束",                  "icon": "info"},
    {"file": "Windows Proximity Connection.wav",   "cat": "系统事件", "desc": "NFC 连接",                 "icon": "info"},
    {"file": "Windows Proximity Notification.wav", "cat": "系统事件", "desc": "NFC 完成",                 "icon": "info"},
    {"file": "Windows Recycle.wav",                "cat": "系统事件", "desc": "清空回收站",                "icon": "info"},
    {"file": "Windows Restore.wav",                "cat": "系统事件", "desc": "窗口还原",                  "icon": "info"},
    {"file": "Windows Ringin.wav",                 "cat": "系统事件", "desc": "来电铃声",                  "icon": "info"},
    {"file": "Windows Ringout.wav",                "cat": "系统事件", "desc": "挂断铃声",                  "icon": "info"},
    {"file": "Windows Shutdown.wav",               "cat": "系统事件", "desc": "Windows 关机",              "icon": "error"},
    {"file": "Windows Startup.wav",                "cat": "系统事件", "desc": "Windows 启动",              "icon": "info"},
    {"file": "Windows Unlock.wav",                 "cat": "系统事件", "desc": "Windows 解锁",              "icon": "info"},
    {"file": "Windows User Account Control.wav",   "cat": "系统事件", "desc": "用户账户控制 UAC",          "icon": "warning"},

    # ==================== 闹钟（只保留 1 个）====================
    {"file": "Alarm01.wav",   "cat": "闹钟", "desc": "警报声",          "icon": "warning"},

    # ==================== 来电铃声（只保留 1 个）====================
    {"file": "Ring01.wav",    "cat": "来电铃声", "desc": "来电通知",      "icon": "info"},

    # ==================== 语音助手（5 个）====================
    {"file": "Speech Disambiguation.wav",  "cat": "语音助手", "desc": "消除歧义面板",   "icon": "info"},
    {"file": "Speech Misrecognition.wav",   "cat": "语音助手", "desc": "误识别",       "icon": "warning"},
    {"file": "Speech Off.wav",              "cat": "语音助手", "desc": "语音助手关闭",   "icon": "info"},
    {"file": "Speech On.wav",               "cat": "语音助手", "desc": "语音助手启用",   "icon": "info"},
    {"file": "Speech Sleep.wav",            "cat": "语音助手", "desc": "语音助手睡眠",   "icon": "info"},

    # ==================== 经典声音（7 个）====================
    {"file": "chimes.wav",    "cat": "经典声音", "desc": "风铃声",    "icon": "info"},
    {"file": "chord.wav",     "cat": "经典声音", "desc": "和弦",      "icon": "info"},
    {"file": "ding.wav",      "cat": "经典声音", "desc": "叮声",      "icon": "info"},
    {"file": "notify.wav",    "cat": "经典声音", "desc": "通知音",    "icon": "info"},
    {"file": "recycle.wav",   "cat": "经典声音", "desc": "回收站音效",  "icon": "info"},
    {"file": "ringout.wav",   "cat": "经典声音", "desc": "挂断音",    "icon": "info"},
    {"file": "tada.wav",      "cat": "经典声音", "desc": "Tada 音效", "icon": "info"},
]


# ============================================================
# 试听器主类
# ============================================================
class SoundTester:
    """Windows 弹窗声音试听器"""

    def __init__(self):
        """初始化 GUI 界面"""

        # ---- 创建主窗口 ----
        self.root = tk.Tk()
        self.root.title("Windows 弹窗声音试听")
        self.root.geometry("620x800")
        self.root.minsize(400, 400)

        # ---- 顶部标题区 ----
        title_label = tk.Label(
            self.root,
            text="Windows 弹窗声音试听程序",
            font=("Microsoft YaHei", 16, "bold"),
            pady=10,
        )
        title_label.pack(fill="x")

        subtitle_label = tk.Label(
            self.root,
            text="点击下方按钮 -> 弹出模拟系统弹窗 + 播放对应声音\n弹窗标题统一为「人是猫」，2.5 秒后自动关闭",
            font=("Microsoft YaHei", 9),
            fg="gray",
            justify="center",
            pady=5,
        )
        subtitle_label.pack(fill="x")

        # ---- 滚动区域 ----
        # 使用 Canvas + Scrollbar 实现可滚动列表
        scroll_container = tk.Frame(self.root)
        scroll_container.pack(fill="both", expand=True, padx=10, pady=5)

        self.canvas = tk.Canvas(scroll_container, highlightthickness=0)
        scrollbar = tk.Scrollbar(scroll_container, orient="vertical", command=self.canvas.yview)
        self.scroll_frame = tk.Frame(self.canvas)

        # 当内部 frame 大小变化时，更新滚动区域
        self.scroll_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # ---- 鼠标滚轮支持 ----
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # ---- 在滚动区域中创建按钮 ----
        self._create_buttons()

        # ---- 底部控制区 ----
        bottom_frame = tk.Frame(self.root)
        bottom_frame.pack(fill="x", padx=10, pady=10)

        stop_btn = tk.Button(
            bottom_frame,
            text="停止播放",
            command=self._stop_sound,
            font=("Microsoft YaHei", 11),
            width=15,
            bg="#ffcccc",
        )
        stop_btn.pack(side="left", padx=5)

        self.status_label = tk.Label(
            bottom_frame,
            text="就绪",
            font=("Microsoft YaHei", 9),
            fg="gray",
        )
        self.status_label.pack(side="left", padx=10)

        # ---- 统计信息 ----
        total = len(SOUNDS)
        info_label = tk.Label(
            bottom_frame,
            text=f"共 {total} 个声音",
            font=("Microsoft YaHei", 9),
            fg="gray",
        )
        info_label.pack(side="right", padx=5)

    # ============================================================
    # 在滚动区域中按分类创建按钮
    # ============================================================
    def _create_buttons(self):
        """按分类创建声音按钮"""

        current_cat = None  # 当前分类（用于检测分类切换）

        for i, sound in enumerate(SOUNDS):
            # ---- 分类切换时添加分类标题 ----
            if sound["cat"] != current_cat:
                current_cat = sound["cat"]
                cat_label = tk.Label(
                    self.scroll_frame,
                    text=f"--- {current_cat} ---",
                    font=("Microsoft YaHei", 11, "bold"),
                    fg="white",
                    bg="#4a6fa5",
                    pady=5,
                )
                cat_label.pack(fill="x", pady=(10, 2))

            # ---- 创建按钮 ----
            btn_text = f"  {sound['file']}  |  {sound['desc']}"
            btn = tk.Button(
                self.scroll_frame,
                text=btn_text,
                command=lambda s=sound: self._test_sound(s),
                font=("Consolas", 9),
                anchor="w",
                relief="groove",
                padx=10,
                pady=6,
                cursor="hand2",
            )
            btn.pack(fill="x", padx=2, pady=1)

    # ============================================================
    # 鼠标滚轮滚动
    # ============================================================
    def _on_mousewheel(self, event):
        """处理鼠标滚轮事件"""
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    # ============================================================
    # 核心：试听一个声音
    # ============================================================
    def _test_sound(self, sound):
        """
        点击按钮时的回调函数：
        1. 用 winsound.PlaySound 异步播放 WAV 文件（唯一声音来源）
        2. 用 tkinter Toplevel 弹出模拟系统弹窗（不发出任何额外声音）

        参数：
            sound: 声音字典，包含 file/cat/desc/icon 字段
        """
        # ---- 拼接完整文件路径 ----
        wav_path = os.path.join(MEDIA_DIR, sound["file"])

        # ---- 播放 WAV 文件 ----
        # SND_FILENAME: 指定路径为 WAV 文件
        # SND_ASYNC: 异步播放，立即返回不阻塞
        # 这是唯一的声音来源，不会有任何额外的系统默认音
        try:
            winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception as e:
            print(f"[播放失败] {sound['file']}: {e}")

        # ---- 更新状态标签 ----
        self.status_label.config(text=f"正在播放: {sound['desc']}")

        # ---- 弹出模拟系统弹窗 ----
        # 不使用 MessageBoxW（它会强制播放系统声音，导致重叠）
        # 改用 tkinter Toplevel 创建外观与系统弹窗一致的窗口
        self._show_popup(sound)

    # ============================================================
    # 弹出模拟系统弹窗（不发出任何声音）
    # ============================================================
    def _show_popup(self, sound):
        """
        用 tkinter Toplevel 创建模拟 Windows 系统弹窗
        外观与真实系统弹窗一致：灰色背景、系统图标、内容文字、确定按钮
        2.5 秒后自动关闭

        参数：
            sound: 声音字典
        """
        # ---- 创建弹窗窗口 ----
        popup = tk.Toplevel(self.root)
        popup.title("人是猫")
        popup.geometry("380x130+500+300")        # 宽380 x 高130，位于屏幕(500,300)
        popup.attributes("-topmost", True)       # 置顶显示
        popup.configure(bg="#f0f0f0")            # Windows 系统灰色背景

        # ---- 添加图标（左侧）----
        # tkinter 内置系统图标：error（红X）、warning（黄!）、info（蓝i）、question（问号）
        icon_name = sound.get("icon")
        if icon_name:
            icon_label = tk.Label(popup, bitmap=icon_name, bg="#f0f0f0")
            icon_label.pack(side="left", padx=(15, 10), pady=15)

        # ---- 添加内容文字（中间）----
        content_label = tk.Label(
            popup,
            text=sound["desc"],
            bg="#f0f0f0",
            font=("Microsoft YaHei", 10),
            wraplength=260,          # 文字自动换行宽度
            justify="left",
        )
        content_label.pack(side="left", expand=True, fill="both",
                           padx=(0, 10), pady=15)

        # ---- 添加"确定"按钮（右下角）----
        ok_button = tk.Button(
            popup,
            text="确定",
            command=popup.destroy,
            font=("Microsoft YaHei", 9),
            width=8,
        )
        ok_button.pack(side="right", padx=(0, 15), pady=(0, 10), anchor="se")

        # ---- 2.5 秒后自动关闭 ----
        popup.after(2500, lambda: popup.destroy() if popup.winfo_exists() else None)

    # ============================================================
    # 停止播放
    # ============================================================
    def _stop_sound(self):
        """停止当前正在播放的声音"""
        # 传入 None 停止所有异步播放
        winsound.PlaySound(None, winsound.SND_PURGE)
        self.status_label.config(text="已停止")

    # ============================================================
    # 运行主循环
    # ============================================================
    def run(self):
        """启动 GUI 主循环"""
        self.root.mainloop()


# ============================================================
# 辅助函数：保存去重后的声音列表到 JSON
# ============================================================
def save_unique_sounds(output_path):
    """将去重后的声音列表保存为 JSON 文件"""
    output = []
    for s in SOUNDS:
        output.append({
            "file": s["file"],
            "path": os.path.join(MEDIA_DIR, s["file"]),
            "category": s["cat"],
            "description": s["desc"],
            "icon_type": s["icon"] if s["icon"] else "none",
            "assign_instrument": "",       # 用户填写：分配的乐器
        })

    data = {
        "说明": "去重后的 Windows 声音列表（闹钟和铃声各只保留 1 个）",
        "总数": len(output),
        "sounds": output,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"去重声音列表已保存: {output_path} (共 {len(output)} 个)")


# ============================================================
# 主程序入口
# ============================================================
if __name__ == "__main__":
    # ---- 保存去重后的声音列表 ----
    save_unique_sounds(str(DATA_DIR / "windows_sounds_unique.json"))

    # ---- 启动试听 GUI ----
    print("=" * 50)
    print("  Windows 弹窗声音试听程序")
    print("  点击按钮试听声音 + 弹出模拟系统窗口")
    print("=" * 50)
    print()

    tester = SoundTester()
    tester.run()
