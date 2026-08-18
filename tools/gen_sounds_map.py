# -*- coding: utf-8 -*-
"""
Windows 声音映射表生成脚本
====================
扫描 C:\Windows\Media 目录下所有 WAV 文件，
生成包含文件信息、事件描述、乐器分配字段的 JSON 映射表。
"""

import os
import json
from pathlib import Path

# 路径重构：项目根目录（tools/ 的上一级）
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

# ============================================================
# Windows 系统声音文件与事件的映射关系
# 每个条目包含：文件名、对应的注册表事件ID、中文事件描述
# ============================================================
SOUND_EVENTS = {
    # ---- 系统事件声音 ----
    "Windows Background.wav": {
        "event_ids": [".Default", "SystemAsterisk", "SystemExclamation", "SystemNotification"],
        "description": "默认响声/星号/感叹号/系统通知"
    },
    "Windows Balloon.wav": {
        "event_ids": [],
        "description": "气球提示（已弃用）"
    },
    "Windows Battery Critical.wav": {
        "event_ids": ["CriticalBatteryAlarm"],
        "description": "电池严重短缺警报"
    },
    "Windows Battery Low.wav": {
        "event_ids": ["LowBatteryAlarm"],
        "description": "电池不足警报"
    },
    "Windows Critical Stop.wav": {
        "event_ids": ["SystemHand"],
        "description": "关键性停止（错误）"
    },
    "Windows Default.wav": {
        "event_ids": [".Default"],
        "description": "默认响声（备用）"
    },
    "Windows Ding.wav": {
        "event_ids": [],
        "description": "提示音"
    },
    "Windows Error.wav": {
        "event_ids": ["AppGPFault"],
        "description": "程序出错"
    },
    "Windows Exclamation.wav": {
        "event_ids": ["SystemExclamation"],
        "description": "感叹号（警告）"
    },
    "Windows Feed Discovered.wav": {
        "event_ids": ["FeedDiscovered"],
        "description": "已发现源"
    },
    "Windows Foreground.wav": {
        "event_ids": ["SystemForeground"],
        "description": "前台切换"
    },
    "Windows Hardware Fail.wav": {
        "event_ids": ["DeviceFail"],
        "description": "设备未能连接"
    },
    "Windows Hardware Insert.wav": {
        "event_ids": ["DeviceConnect"],
        "description": "设备连接（USB插入等）"
    },
    "Windows Hardware Remove.wav": {
        "event_ids": ["DeviceDisconnect"],
        "description": "设备中断连接（USB拔出等）"
    },
    "Windows Information Bar.wav": {
        "event_ids": ["SecurityBand"],
        "description": "通知栏"
    },
    "Windows Logoff Sound.wav": {
        "event_ids": ["WindowsLogoff"],
        "description": "Windows 注销"
    },
    "Windows Logon.wav": {
        "event_ids": ["WindowsLogon"],
        "description": "Windows 登录"
    },
    "Windows Menu Command.wav": {
        "event_ids": ["MenuCommand"],
        "description": "菜单命令"
    },
    "Windows Message Nudge.wav": {
        "event_ids": ["MessageNudge"],
        "description": "消息闪屏振动"
    },
    "Windows Minimize.wav": {
        "event_ids": ["Minimize"],
        "description": "最小化"
    },
    "Windows Navigation Start.wav": {
        "event_ids": ["Navigating"],
        "description": "启动导航"
    },
    "Windows Notify Calendar.wav": {
        "event_ids": ["Notification.Reminder"],
        "description": "日历提醒"
    },
    "Windows Notify Email.wav": {
        "event_ids": ["MailBeep", "Notification.Mail", "FaxBeep"],
        "description": "新邮件/新传真通知"
    },
    "Windows Notify Messaging.wav": {
        "event_ids": ["Notification.IM", "Notification.SMS"],
        "description": "即时消息/新短信通知"
    },
    "Windows Notify System Generic.wav": {
        "event_ids": ["Notification.Default"],
        "description": "系统通知"
    },
    "Windows Notify.wav": {
        "event_ids": [],
        "description": "通知（备用）"
    },
    "Windows Pop-up Blocked.wav": {
        "event_ids": ["BlockedPopup"],
        "description": "阻止的弹出窗口"
    },
    "Windows Print complete.wav": {
        "event_ids": ["PrintComplete"],
        "description": "打印结束"
    },
    "Windows Proximity Connection.wav": {
        "event_ids": ["ProximityConnection"],
        "description": "NFP 连接"
    },
    "Windows Proximity Notification.wav": {
        "event_ids": ["Notification.Proximity"],
        "description": "NFP 完成"
    },
    "Windows Recycle.wav": {
        "event_ids": ["EmptyRecycleBin"],
        "description": "清空回收站"
    },
    "Windows Restore.wav": {
        "event_ids": ["RestoreDown", "RestoreUp"],
        "description": "向下/向上还原"
    },
    "Windows Ringin.wav": {
        "event_ids": [],
        "description": "来电铃声"
    },
    "Windows Ringout.wav": {
        "event_ids": [],
        "description": "挂断铃声"
    },
    "Windows Shutdown.wav": {
        "event_ids": ["SystemExit"],
        "description": "Windows 关机"
    },
    "Windows Startup.wav": {
        "event_ids": [],
        "description": "Windows 启动"
    },
    "Windows Unlock.wav": {
        "event_ids": ["WindowsUnlock"],
        "description": "Windows 解锁"
    },
    "Windows User Account Control.wav": {
        "event_ids": ["WindowsUAC"],
        "description": "用户账户控制（UAC）"
    },

    # ---- 闹钟声音 ----
    "Alarm01.wav": {"event_ids": ["Notification.Looping.Alarm"], "description": "警报 1"},
    "Alarm02.wav": {"event_ids": ["Notification.Looping.Alarm2"], "description": "警报 2"},
    "Alarm03.wav": {"event_ids": ["Notification.Looping.Alarm3"], "description": "警报 3"},
    "Alarm04.wav": {"event_ids": ["Notification.Looping.Alarm4"], "description": "警报 4"},
    "Alarm05.wav": {"event_ids": ["Notification.Looping.Alarm5"], "description": "警报 5"},
    "Alarm06.wav": {"event_ids": ["Notification.Looping.Alarm6"], "description": "警报 6"},
    "Alarm07.wav": {"event_ids": ["Notification.Looping.Alarm7"], "description": "警报 7"},
    "Alarm08.wav": {"event_ids": ["Notification.Looping.Alarm8"], "description": "警报 8"},
    "Alarm09.wav": {"event_ids": ["Notification.Looping.Alarm9"], "description": "警报 9"},
    "Alarm10.wav": {"event_ids": ["Notification.Looping.Alarm10"], "description": "警报 10"},

    # ---- 来电铃声 ----
    "Ring01.wav": {"event_ids": ["Notification.Looping.Call"], "description": "来电通知 1"},
    "Ring02.wav": {"event_ids": ["Notification.Looping.Call2"], "description": "来电通知 2"},
    "Ring03.wav": {"event_ids": ["Notification.Looping.Call3"], "description": "来电通知 3"},
    "Ring04.wav": {"event_ids": ["Notification.Looping.Call4"], "description": "来电通知 4"},
    "Ring05.wav": {"event_ids": ["Notification.Looping.Call5"], "description": "来电通知 5"},
    "Ring06.wav": {"event_ids": ["Notification.Looping.Call6"], "description": "来电通知 6"},
    "Ring07.wav": {"event_ids": ["Notification.Looping.Call7"], "description": "来电通知 7"},
    "Ring08.wav": {"event_ids": ["Notification.Looping.Call8"], "description": "来电通知 8"},
    "Ring09.wav": {"event_ids": ["Notification.Looping.Call9"], "description": "来电通知 9"},
    "Ring10.wav": {"event_ids": ["Notification.Looping.Call10"], "description": "来电通知 10"},

    # ---- 语音助手声音 ----
    "Speech Disambiguation.wav": {"event_ids": ["PanelSound"], "description": "消除歧义面板"},
    "Speech Misrecognition.wav": {"event_ids": ["MisrecoSound"], "description": "误识别"},
    "Speech Off.wav": {"event_ids": ["HubOffSound"], "description": "语音助手关闭"},
    "Speech On.wav": {"event_ids": ["HubOnSound"], "description": "语音助手启用"},
    "Speech Sleep.wav": {"event_ids": ["HubSleepSound"], "description": "语音助手睡眠"},

    # ---- 经典遗留声音 ----
    "chimes.wav": {"event_ids": [], "description": "经典风铃声"},
    "chord.wav": {"event_ids": [], "description": "经典和弦"},
    "ding.wav": {"event_ids": [], "description": "经典叮声"},
    "notify.wav": {"event_ids": [], "description": "通知音"},
    "recycle.wav": {"event_ids": [], "description": "回收站音效"},
    "ringout.wav": {"event_ids": [], "description": "挂断音"},
    "tada.wav": {"event_ids": [], "description": "经典 Tada 音效"},
}


def generate_sounds_map():
    """扫描 Windows Media 目录，生成完整的声音映射表"""

    media_dir = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Media")
    sounds = []

    # 扫描目录下所有 WAV 文件
    for filename in sorted(os.listdir(media_dir)):
        if not filename.lower().endswith('.wav'):
            continue

        filepath = os.path.join(media_dir, filename)
        filesize = os.path.getsize(filepath)

        # 获取事件信息
        event_info = SOUND_EVENTS.get(filename, {
            "event_ids": [],
            "description": "未知事件"
        })

        # 确定分类
        if filename.startswith("Alarm"):
            category = "闹钟"
        elif filename.startswith("Ring"):
            category = "来电铃声"
        elif filename.startswith("Speech"):
            category = "语音助手"
        elif filename.startswith("Windows "):
            category = "系统事件"
        else:
            category = "经典声音"

        sounds.append({
            "file_name": filename,                           # 文件名
            "file_path": filepath,                           # 完整路径
            "file_size_bytes": filesize,                     # 文件大小（字节）
            "file_size_kb": round(filesize / 1024, 1),       # 文件大小（KB）
            "category": category,                            # 分类
            "event_ids": event_info["event_ids"],            # 注册表事件 ID
            "description": event_info["description"],        # 中文描述
            "assign_instrument": "",                         # 用户填写：分配的乐器
            "assign_track_index": None                      # 用户填写：对应的 MIDI 音轨编号
        })

    return {
        "说明": "Windows 系统声音映射表 - 请在 assign_instrument 字段填写你想分配的乐器名称",
        "提示": "共 " + str(len(sounds)) + " 个声音文件可用，每个文件可分配给一个或多个乐器/音轨",
        "media_directory": media_dir,
        "total_sounds": len(sounds),
        "sounds": sounds
    }


if __name__ == "__main__":
    result = generate_sounds_map()

    output_path = str(DATA_DIR / "windows_sounds_map.json")
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"Windows 声音映射表已生成: {output_path}")
    print(f"共 {result['total_sounds']} 个声音文件")

    # 打印分类统计
    categories = {}
    for s in result["sounds"]:
        cat = s["category"]
        categories[cat] = categories.get(cat, 0) + 1

    print("\n分类统计:")
    for cat, count in sorted(categories.items(), key=lambda x: -x[1]):
        print(f"  {cat}: {count} 个")
