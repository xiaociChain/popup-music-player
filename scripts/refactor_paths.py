# -*- coding: utf-8 -*-
"""
路径重构脚本 — 把 .py 文件里的硬编码绝对路径替换为基于项目根目录的路径
========================================================================
用法（在项目根目录 F:\\tranffg 下运行，建议先执行 scripts\\migrate.py）:
    python scripts\\refactor_paths.py --dry-run      # 预演：只打印将要做出的替换
    python scripts\\refactor_paths.py --yes          # 直接执行（不做交互确认）
    python scripts\\refactor_paths.py                # 交互确认后执行

设计原则:
    1. 只重构"活代码"：src/popup_player/player.py 和 tools/ 下的工具脚本
    2. archive/versions/ 里的 24 个历史版本属于冻结档案，一律不改
    3. 每个替换都是精确的原文匹配（出现次数必须恰好为 1，否则报错不动手）
    4. 改完后自动 py_compile 校验语法
    5. 功能不变：替换后所有路径仍指向同一批文件（迁移脚本已把文件放到对应位置）
    6. 幂等：已重构过的文件再次运行会自动跳过
"""

import argparse
import py_compile
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "refactor.log"

# ============================================================
# 替换规则表:  {文件相对路径: [(旧文本, 新文本), ...]}
# 旧文本必须与文件中的内容逐字完全一致（含空白和注释）
# ============================================================

PATCHES = {
    # --------------------------------------------------------
    # 1. 当前主程序（迁移后位于 src/popup_player/player.py）
    # --------------------------------------------------------
    "src/popup_player/player.py": [
        # 1a. 引入 pathlib（项目根目录基于 __file__ 计算）
        (
            "import os                   # 文件路径操作",
            "import os                   # 文件路径操作\n"
            "from pathlib import Path    # 路径重构：基于项目根目录计算路径",
        ),
        # 1b. 路径常量块整体替换（功能不变，路径指向迁移后的位置）
        (
            'MEDIA_DIR = r"C:\\Windows\\Media"\n'
            'MIDI_JSON_PATH = r"F:\\tranffg\\midi_analysis.json"\n'
            '# 人声文件路径（程序会自动用 pydub 裁剪前导静音）\n'
            'VOCALS_PATH = r"D:\\FFOutput\\人是猫_人声.wav"\n'
            'VOCALS_TRIMMED_PATH = r"F:\\tranffg\\vocals_trimmed.wav"\n'
            'LOG_PATH = r"F:\\tranffg\\player_v9_0.log"\n'
            '\n'
            '# V7.1.4：MV 视频文件路径（静音播放）\n'
            'MV_VIDEO_PATH = r"C:\\Users\\liuenci\\Downloads\\一个个solo起来-【洛天依原创】'
            '人是猫@张卡斯-art--一个个solo起来--art-1802d8bd0ec686964e541c32d37bf7d1.mp4"\n'
            '\n'
            '# V7.1.7：mpv 播放器路径（便携版）\n'
            'MPV_PATH = r"C:\\Users\\liuenci\\Downloads\\Compressed'
            '\\mpv-x86_64-v3-20260809-git-dd5d17d328\\mpv.exe"',
            '# ---- 项目路径（迁移后：全部基于项目根目录计算，不再写死绝对路径）----\n'
            'PROJECT_ROOT = Path(__file__).resolve().parents[2]   # src/popup_player/player.py → 项目根\n'
            'DATA_DIR = PROJECT_ROOT / "data"\n'
            'ASSETS_DIR = PROJECT_ROOT / "assets"\n'
            'LOGS_DIR = PROJECT_ROOT / "logs"\n'
            '\n'
            '# Windows 系统声音目录（从环境变量推导，不再写死盘符）\n'
            'MEDIA_DIR = str(Path(os.environ.get("SystemRoot", r"C:\\Windows")) / "Media")\n'
            'MIDI_JSON_PATH = str(DATA_DIR / "midi_analysis.json")\n'
            '# 人声文件路径（程序会自动用 pydub 裁剪前导静音）\n'
            'VOCALS_PATH = str(ASSETS_DIR / "vocals" / "人是猫_人声.wav")\n'
            'VOCALS_TRIMMED_PATH = str(ASSETS_DIR / "vocals" / "vocals_trimmed.wav")\n'
            'LOG_PATH = str(LOGS_DIR / "player_v9_0.log")\n'
            '\n'
            '# V7.1.4：MV 视频文件路径（静音播放）\n'
            '# 优先使用项目内 assets/video/人是猫.mp4（迁移时已复制进项目）\n'
            'MV_VIDEO_PATH = str(ASSETS_DIR / "video" / "人是猫.mp4")\n'
            '# 若项目内视频不存在，回退到机器上的原路径（保证功能不变）\n'
            '_MV_VIDEO_PATH_EXTERNAL = r"C:\\Users\\liuenci\\Downloads'
            '\\一个个solo起来-【洛天依原创】人是猫@张卡斯-art--一个个solo起来--art-1802d8bd0ec686964e541c32d37bf7d1.mp4"\n'
            'if not os.path.exists(MV_VIDEO_PATH) and os.path.exists(_MV_VIDEO_PATH_EXTERNAL):\n'
            '    MV_VIDEO_PATH = _MV_VIDEO_PATH_EXTERNAL\n'
            '\n'
            '# V7.1.7：mpv 播放器路径（便携版，外部程序不随项目迁移；找不到时自动搜索 PATH/常见目录）\n'
            'MPV_PATH = r"C:\\Users\\liuenci\\Downloads\\Compressed'
            '\\mpv-x86_64-v3-20260809-git-dd5d17d328\\mpv.exe"',
        ),
    ],

    # --------------------------------------------------------
    # 2. 工具：gen_sounds_map.py（声音映射表生成器）
    # --------------------------------------------------------
    "tools/gen_sounds_map.py": [
        (
            "import os\nimport json",
            "import os\nimport json\n"
            "from pathlib import Path\n"
            "\n"
            "# 路径重构：项目根目录（tools/ 的上一级）\n"
            "PROJECT_ROOT = Path(__file__).resolve().parents[1]\n"
            "DATA_DIR = PROJECT_ROOT / \"data\"",
        ),
        (
            '    media_dir = r"C:\\Windows\\Media"',
            '    media_dir = str(Path(os.environ.get("SystemRoot", r"C:\\Windows")) / "Media")',
        ),
        (
            '    output_path = r"F:\\tranffg\\windows_sounds_map.json"',
            '    output_path = str(DATA_DIR / "windows_sounds_map.json")',
        ),
    ],

    # --------------------------------------------------------
    # 3. 工具：sound_tester.py（声音试听器）
    # --------------------------------------------------------
    "tools/sound_tester.py": [
        (
            "import json                  # JSON 读写（保存去重列表）",
            "import json                  # JSON 读写（保存去重列表）\n"
            "from pathlib import Path\n"
            "\n"
            "# 路径重构：项目根目录（tools/ 的上一级）\n"
            "PROJECT_ROOT = Path(__file__).resolve().parents[1]\n"
            "DATA_DIR = PROJECT_ROOT / \"data\"",
        ),
        (
            'MEDIA_DIR = r"C:\\Windows\\Media"',
            'MEDIA_DIR = str(Path(os.environ.get("SystemRoot", r"C:\\Windows")) / "Media")',
        ),
        (
            '    save_unique_sounds(r"F:\\tranffg\\windows_sounds_unique.json")',
            '    save_unique_sounds(str(DATA_DIR / "windows_sounds_unique.json"))',
        ),
    ],

    # --------------------------------------------------------
    # 4. 工具：stretch_vocals.py（人声时间拉伸）
    #     注意：输入人声 C:\\Users\\liuenci\\Downloads\\tmp89108xpn.wav
    #     是一次性下载的原始素材，保持原样（外部输入文件）。
    # --------------------------------------------------------
    "tools/stretch_vocals.py": [
        (
            "import os\nimport json",
            "import os\nimport json\n"
            "from pathlib import Path\n"
            "\n"
            "# 路径重构：项目根目录（tools/ 的上一级）\n"
            "PROJECT_ROOT = Path(__file__).resolve().parents[1]\n"
            "DATA_DIR = PROJECT_ROOT / \"data\"\n"
            "ASSETS_DIR = PROJECT_ROOT / \"assets\"",
        ),
        (
            'with open(r"F:\\tranffg\\midi_analysis.json", "r", encoding="utf-8") as f:',
            'with open(str(DATA_DIR / "midi_analysis.json"), "r", encoding="utf-8") as f:',
        ),
        (
            'output_path = r"F:\\tranffg\\vocals_stretched.wav"',
            'output_path = str(ASSETS_DIR / "vocals" / "vocals_stretched.wav")',
        ),
        (
            'final_path = r"F:\\tranffg\\vocals_final.wav"',
            'final_path = str(ASSETS_DIR / "vocals" / "vocals_final.wav")',
        ),
    ],
}


def apply_patches(dry_run, log):
    """执行替换规则表，返回 (修改文件数, 失败数)"""
    changed = failed = 0
    for rel, patches in PATCHES.items():
        path = ROOT / rel
        if not path.exists():
            log(f"[跳过] {rel}: 文件不存在（请先运行 scripts\\migrate.py）")
            failed += 1
            continue

        text = path.read_text(encoding="utf-8")
        new_text = text
        applied = 0
        for old, new in patches:
            count = text.count(old)
            if count == 0:
                log(f"[跳过] {rel}: 未找到待替换文本（可能已重构过，幂等跳过）:\n     {old[:60]}...")
                continue
            if count > 1:
                log(f"[错误] {rel}: 待替换文本出现 {count} 次（预期 1 次），为安全起见不替换:\n     {old[:60]}...")
                failed += 1
                continue
            new_text = new_text.replace(old, new, 1)
            applied += 1
            log(f"[预览] {rel}:\n  - {old.splitlines()[0][:70]}\n  + {new.splitlines()[0][:70]}")

        if applied == 0:
            continue

        if not dry_run:
            path.write_text(new_text, encoding="utf-8")
            log(f"[完成] {rel}: 已写入 {applied} 处替换")
            try:
                py_compile.compile(str(path), doraise=True)
                log(f"[校验] {rel}: py_compile 语法检查通过")
            except py_compile.PyCompileError as e:
                log(f"[错误] {rel}: 语法检查失败: {e}")
                failed += 1
                continue
        else:
            log(f"[预演] {rel}: 共 {applied} 处替换（未写入文件）")
        changed += 1

    return changed, failed


def main():
    parser = argparse.ArgumentParser(description="硬编码路径 → 项目根相对路径 重构脚本")
    parser.add_argument("--dry-run", action="store_true",
                        help="只预览替换内容，不写入任何文件")
    parser.add_argument("--yes", action="store_true",
                        help="跳过交互确认，直接执行")
    args = parser.parse_args()

    def log(msg):
        print(msg)
        if not args.dry_run:
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(str(msg) + "\n")

    if not args.dry_run:
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write("")
    log("=" * 60)
    log("路径重构脚本启动" + ("（预演模式，不会写入任何文件）" if args.dry_run else ""))
    log(f"项目根目录: {ROOT}")
    log(f"待处理文件: {len(PATCHES)} 个")

    if not args.dry_run and not args.yes:
        print("-" * 60)
        print("将对以下文件执行精确文本替换（功能不变，仅改路径常量）:")
        for rel in PATCHES:
            print(f"  - {rel}")
        answer = input("输入 yes 确认执行，其他任意键取消: ").strip().lower()
        if answer != "yes":
            log("[取消] 用户未确认，未做任何改动")
            print("已取消。")
            return

    changed, failed = apply_patches(args.dry_run, log)
    log("-" * 60)
    log(f"重构完成: 修改 {changed} 个文件 / 失败 {failed}")
    if not args.dry_run and changed:
        log("建议验证: python -m py_compile src\\popup_player\\player.py tools\\*.py")
        log("建议试运行: python src\\popup_player\\player.py（确认弹窗/人声/视频正常）")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
