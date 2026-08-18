# -*- coding: utf-8 -*-
"""
项目迁移脚本（安全版）— 把根目录平铺的旧文件迁移到标准结构
================================================================
用法（在项目根目录 F:\\tranffg 下运行）:
    python scripts\\migrate.py --dry-run            # 预演：只打印完整计划，不做任何改动
    python scripts\\migrate.py                      # 交互确认后执行
    python scripts\\migrate.py --yes                # 跳过交互确认，直接执行
    python scripts\\migrate.py --yes --copy-externals   # 同时复制外部资源（人声/MV视频/源MIDI）

安全措施:
    1. 默认不执行任何操作，必须先 --dry-run 预览或交互确认
    2. 目标位置已存在同名文件时跳过（绝不覆盖），除非 --force
    3. 每个移动/复制操作都校验源与目标文件大小一致
    4. 全程记录日志到 logs/migration.log
    5. 可重复运行：已迁移的文件（源不存在）会自动跳过

迁移后运行:
    python scripts\\refactor_paths.py --dry-run     # 预览路径重构
    python scripts\\refactor_paths.py --yes         # 执行路径重构
"""

import argparse
import shutil
import sys
from pathlib import Path

# 解决 Windows 控制台中文乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]   # 项目根目录 F:\tranffg

# ------------------------------------------------------------
# 目标目录结构（迁移时自动创建）
# ------------------------------------------------------------
NEW_DIRS = [
    "src/popup_player",      # 当前主程序
    "tools",                 # 开发/分析工具脚本
    "data/midi",             # 数据文件（源 MIDI）
    "assets/vocals",         # 资源：人声 WAV
    "assets/video",          # 资源：MV 视频
    "docs",                  # 文档
    "logs",                  # 日志
    "archive/versions",      # 历史版本源码（冻结，不再修改）
]

# 固定迁移的工具脚本（保持原名）
TOOL_SCRIPTS = [
    "midi_analyzer.py",
    "gen_sounds_map.py",
    "sound_tester.py",
    "stretch_vocals.py",
    "popup_template.py",
]

# 外部资源复制表（源路径 → 项目内相对路径）
# 这些文件在项目文件夹之外，迁移时"复制"而不是"移动"（原件保留）
EXTERNAL_COPIES = [
    (
        r"D:\FFOutput\人是猫_人声.wav",
        "assets/vocals/人是猫_人声.wav",
        "外部人声（复制进项目）",
    ),
    (
        r"C:\Users\liuenci\Downloads\一个个solo起来-【洛天依原创】人是猫@张卡斯-art--一个个solo起来--art-1802d8bd0ec686964e541c32d37bf7d1.mp4",
        "assets/video/人是猫.mp4",
        "外部 MV 视频（复制进项目）",
    ),
    (
        r"C:\Users\liuenci\Downloads\[洛天依]人是猫.mid",
        "data/midi/人是猫.mid",
        "外部源 MIDI（备份进项目）",
    ),
]

LOG_FILE = ROOT / "logs" / "migration.log"


def collect_plan(include_externals: bool):
    """扫描当前文件，生成完整的迁移计划列表 [(src, dst, 方式, 说明), ...]"""
    plan = []

    # 1. 当前主程序 v9.0 → src/popup_player/player.py
    src = ROOT / "player_v9_0.py"
    if src.exists():
        plan.append((src, ROOT / "src" / "popup_player" / "player.py", "move", "当前主程序 v9.0"))

    # 2. 其余所有 player_v*.py → archive/versions/（冻结历史）
    for p in sorted(ROOT.glob("player_v*.py")):
        if p.name == "player_v9_0.py":
            continue
        plan.append((p, ROOT / "archive" / "versions" / p.name, "move", "历史版本"))

    # 3. 工具脚本 → tools/
    for name in TOOL_SCRIPTS:
        src = ROOT / name
        if src.exists():
            plan.append((src, ROOT / "tools" / name, "move", "工具脚本"))

    # 4. 数据 JSON → data/
    for p in sorted(ROOT.glob("*.json")):
        plan.append((p, ROOT / "data" / p.name, "move", "数据文件"))

    # 5. WAV 资源 → assets/vocals/
    for p in sorted(ROOT.glob("*.wav")):
        plan.append((p, ROOT / "assets" / "vocals" / p.name, "move", "人声资源"))

    # 6. 文档 MD → docs/（根目录新 README.md 除外）
    for p in sorted(ROOT.glob("*.md")):
        if p.name == "README.md":
            continue
        plan.append((p, ROOT / "docs" / p.name, "move", "文档"))

    # 7. 日志 → logs/（本脚本自己的日志除外，避免自己搬自己）
    for p in sorted(ROOT.glob("*.log")):
        if p.name in ("migration.log", "refactor.log"):
            continue
        plan.append((p, ROOT / "logs" / p.name, "move", "日志"))

    # 8. 外部资源复制（可选）
    if include_externals:
        for src_str, dst_rel, desc in EXTERNAL_COPIES:
            plan.append((Path(src_str), ROOT / dst_rel, "copy", desc))

    return plan


def ensure_dirs(log):
    for rel in NEW_DIRS:
        (ROOT / rel).mkdir(parents=True, exist_ok=True)
    log("目录结构已就绪: " + ", ".join(NEW_DIRS))


def run_plan(plan, dry_run, force, log):
    moved = copied = skipped = failed = 0
    for src, dst, action, desc in plan:
        rel_dst = dst.relative_to(ROOT)

        # 已迁移过（源不存在）：跳过
        if not src.exists():
            skipped += 1
            log(f"[跳过] {desc}: 源已不存在（可能已迁移）→ {rel_dst}")
            continue

        # 源和目标相同：跳过
        try:
            same = src.resolve() == dst.resolve()
        except OSError:
            same = str(src) == str(dst)
        if same:
            skipped += 1
            continue

        # 目标已存在：除非 --force，否则跳过（绝不覆盖）
        if dst.exists() and not force:
            skipped += 1
            log(f"[跳过] {desc}: 目标已存在 {rel_dst}（如需覆盖请加 --force）")
            continue

        if dry_run:
            log(f"[预演] {action:4s} {desc:12s} {src.name} → {rel_dst}")
            if action == "move":
                moved += 1
            else:
                copied += 1
            continue

        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            size_before = src.stat().st_size
            if action == "move":
                shutil.move(str(src), str(dst))
            else:
                shutil.copy2(str(src), str(dst))
            size_after = dst.stat().st_size
            if size_before != size_after:
                raise RuntimeError(
                    f"大小校验失败: 源 {size_before} 字节 ≠ 目标 {size_after} 字节")
            log(f"[完成] {action:4s} {desc:12s} {src.name} → {rel_dst} ({size_after} 字节)")
            if action == "move":
                moved += 1
            else:
                copied += 1
        except Exception as e:
            failed += 1
            log(f"[失败] {desc} {src} → {rel_dst}: {e}")

    return moved, copied, skipped, failed


def clean_pycache(log):
    """删除所有 __pycache__ 缓存目录（可由 Python 自动重建）"""
    removed = 0
    for p in ROOT.rglob("__pycache__"):
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
            removed += 1
            log(f"[清理] 已删除缓存目录 {p.relative_to(ROOT)}")
    return removed


def create_package_file(log):
    """创建 src/popup_player/__init__.py（标记为 Python 包）"""
    init_file = ROOT / "src" / "popup_player" / "__init__.py"
    if not init_file.exists():
        init_file.write_text(
            '"""弹窗音乐演奏器主程序包（v9.0，由 F:\\tranffg\\player_v9_0.py 迁移而来）"""\n',
            encoding="utf-8")
        log(f"[完成] 创建 {init_file.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description="项目文件安全迁移脚本")
    parser.add_argument("--dry-run", action="store_true",
                        help="只打印迁移计划，不做任何改动")
    parser.add_argument("--yes", action="store_true",
                        help="跳过交互确认，直接执行")
    parser.add_argument("--force", action="store_true",
                        help="允许覆盖已存在的目标文件（慎用）")
    parser.add_argument("--copy-externals", action="store_true",
                        help="把项目外的人声/MV视频/源MIDI 复制进项目")
    args = parser.parse_args()

    def log(msg):
        line = str(msg)
        print(line)
        if not args.dry_run:
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")

    # 安全检查：项目根标记
    if not (ROOT / "player_v9_0.py").exists() \
            and not (ROOT / "src" / "popup_player" / "player.py").exists():
        print(f"[错误] 未在项目根目录运行脚本？当前项目根: {ROOT}")
        sys.exit(2)

    if not args.dry_run:
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write("")
    log("=" * 60)
    log("迁移脚本启动" + ("（预演模式，不会做任何改动）" if args.dry_run else ""))
    log(f"项目根目录: {ROOT}")

    plan = collect_plan(args.copy_externals)
    if not plan:
        log("[提示] 没有发现需要迁移的文件（可能已经迁移完成）")

    if args.dry_run:
        moved, copied, skipped, failed = run_plan(plan, True, False, log)
        log("-" * 60)
        log(f"预演结果: 将移动 {moved} 个 / 复制 {copied} 个 / 跳过 {skipped} 个（未创建目录、未移动任何文件）")
        log("确认无误后运行: python scripts\\migrate.py --yes --copy-externals")
        return

    # 交互确认
    if not args.yes:
        print("-" * 60)
        print("即将执行的迁移内容:")
        for src, dst, action, desc in plan:
            if src.exists():
                print(f"  {action:4s} {desc:12s} {src.name} → {dst.relative_to(ROOT)}")
        print(f"  另外将创建目录结构并清理所有 __pycache__ 缓存目录。")
        answer = input("输入 yes 确认执行，其他任意键取消: ").strip().lower()
        if answer != "yes":
            log("[取消] 用户未确认，未做任何改动")
            print("已取消。")
            return

    ensure_dirs(log)
    moved, copied, skipped, failed = run_plan(plan, False, args.force, log)
    removed = clean_pycache(log)
    create_package_file(log)

    log("-" * 60)
    log(f"迁移完成: 移动 {moved} / 复制 {copied} / 跳过 {skipped} / 失败 {failed} / 清理缓存目录 {removed}")
    log("下一步: python scripts\\refactor_paths.py --dry-run   # 预览路径重构")
    log("        python scripts\\refactor_paths.py --yes       # 执行路径重构")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
