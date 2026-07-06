#!/usr/bin/env python3
"""编码检测与转换工具 (Encoding Guard Skill 的核心脚本)

用法:
    python scripts/encoding_helper.py detect <file>          # 检测文件编码
    python scripts/encoding_helper.py to-utf8 <file>         # 转 UTF-8,生成 .utf8 副本 + .bak 备份
    python scripts/encoding_helper.py from-utf8 <file> --encoding <enc>  # 从 UTF-8 副本转回原编码
    python scripts/encoding_helper.py scan [dir]             # 扫描目录下所有源文件编码
"""
import sys
import os
import argparse
import shutil

# 强制 UTF-8 输出 (解决 Windows GBK 终端编码问题)
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

try:
    import chardet
except ImportError:
    print("[ERROR] 请先安装 chardet: pip install chardet", file=sys.stderr)
    sys.exit(2)

# 视为"可直接编辑"的编码 (UTF-8 家族)
SAFE_ENCODINGS = {"utf-8", "utf-8-sig", "ascii"}

# 源代码扩展名
SOURCE_EXTS = {".cpp", ".h", ".c", ".hpp", ".cc", ".cxx", ".hxx", ".c++",
               ".java", ".cs", ".go", ".rs", ".py", ".js", ".ts"}


def detect_encoding(file_path: str) -> tuple[str, float]:
    """检测文件编码,返回 (encoding, confidence)"""
    with open(file_path, "rb") as f:
        raw = f.read()
    if not raw:
        return "ascii", 1.0
    result = chardet.detect(raw)
    enc = (result.get("encoding") or "unknown").lower()
    conf = result.get("confidence") or 0.0
    # chardet 对 GBK 常报成 GB2312,统一标记
    if enc in ("gb2312", "gbk", "gb18030"):
        enc = "gbk"
    return enc, conf


def cmd_detect(args):
    enc, conf = detect_encoding(args.file)
    if not os.path.exists(args.file):
        print(f"[ERROR] 文件不存在: {args.file}", file=sys.stderr)
        sys.exit(1)
    safe = "[OK] 可直接编辑" if enc in SAFE_ENCODINGS else "[WARN] 需走安全流程"
    print(f"{args.file} -> {enc.upper()} (confidence: {conf:.2f})  {safe}")


def cmd_to_utf8(args):
    """转 UTF-8: 生成 .utf8 工作副本 + .bak 原始备份"""
    if not os.path.exists(args.file):
        print(f"[ERROR] 文件不存在: {args.file}", file=sys.stderr)
        sys.exit(1)

    enc, conf = detect_encoding(args.file)
    if enc in SAFE_ENCODINGS:
        print(f"[SKIP] {args.file} 已是 {enc.upper()},无需转码,可直接编辑。")
        return

    utf8_path = args.file + ".utf8"
    bak_path = args.file + ".bak"

    # 备份原文件
    shutil.copy2(args.file, bak_path)
    # 转码到 UTF-8（newline="" 关闭通用换行翻译，保留原始 CRLF/LF 行尾不被改成 LF）
    with open(args.file, "r", encoding=enc, errors="replace", newline="") as f:
        content = f.read()
    with open(utf8_path, "w", encoding="utf-8", newline="") as f:
        f.write(content)

    print(f"[OK] 原编码: {enc.upper()}")
    print(f"     备份  : {bak_path}")
    print(f"     工作副本: {utf8_path}")
    print(f"     下一步: 对 {utf8_path} 执行修改,然后运行:")
    print(f"       python scripts/encoding_helper.py from-utf8 {utf8_path} --encoding {enc}")


def cmd_from_utf8(args):
    """从 UTF-8 副本转回原编码,覆盖原文件"""
    if not os.path.exists(args.file):
        print(f"[ERROR] UTF-8 副本不存在: {args.file}", file=sys.stderr)
        sys.exit(1)

    # 原文件路径 = 去掉 .utf8 后缀
    if args.file.endswith(".utf8"):
        orig_path = args.file[:-5]
    else:
        orig_path = args.file

    enc = args.encoding.lower()
    # newline="" 保留 UTF-8 副本里的原始行尾（CRLF/LF），写回原编码文件时不被统一成 LF
    with open(args.file, "r", encoding="utf-8", newline="") as f:
        content = f.read()
    with open(orig_path, "w", encoding=enc, newline="") as f:
        f.write(content)

    print(f"[OK] 已转回 {enc.upper()}: {orig_path}")
    print(f"     下一步: python scripts/check_encoding.py {orig_path}")


def cmd_scan(args):
    """扫描目录下所有源文件编码"""
    root = args.dir or "."
    counts = {}
    non_utf8 = []
    for dirpath, dirnames, filenames in os.walk(root):
        # 跳过常见无关目录
        dirnames[:] = [d for d in dirnames if d not in
                       {".git", "build", "node_modules", "__pycache__",
                        ".vs", "x64", "Debug", "Release", "third_party", "3rdparty"}]
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in SOURCE_EXTS:
                continue
            fp = os.path.join(dirpath, fn)
            try:
                enc, _ = detect_encoding(fp)
            except Exception as e:
                print(f"[ERR] {fp}: {e}", file=sys.stderr)
                continue
            counts[enc] = counts.get(enc, 0) + 1
            if enc not in SAFE_ENCODINGS:
                non_utf8.append((fp, enc))

    print("=== 编码统计 ===")
    for enc, n in sorted(counts.items(), key=lambda x: -x[1]):
        flag = "" if enc in SAFE_ENCODINGS else "  [WARN]"
        print(f"  {enc.upper():15} {n:5} 个{flag}")

    if non_utf8:
        print(f"\n=== 非 UTF-8 文件 ({len(non_utf8)} 个, AI 编辑需走安全流程) ===")
        for fp, enc in non_utf8:
            print(f"  [WARN] {fp} -> {enc.upper()}")
    else:
        print("\n[OK] 所有源文件均为 UTF-8,可安全编辑。")


def main():
    parser = argparse.ArgumentParser(description="编码检测与转换工具")
    sub = parser.add_subparsers(dest="command", required=True)

    p_detect = sub.add_parser("detect", help="检测文件编码")
    p_detect.add_argument("file")
    p_detect.set_defaults(func=cmd_detect)

    p_to = sub.add_parser("to-utf8", help="转 UTF-8 (生成 .utf8 + .bak)")
    p_to.add_argument("file")
    p_to.set_defaults(func=cmd_to_utf8)

    p_from = sub.add_parser("from-utf8", help="从 UTF-8 副本转回原编码")
    p_from.add_argument("file")
    p_from.add_argument("--encoding", required=True, help="目标原编码,如 GBK")
    p_from.set_defaults(func=cmd_from_utf8)

    p_scan = sub.add_parser("scan", help="扫描目录下所有源文件编码")
    p_scan.add_argument("dir", nargs="?", default=".")
    p_scan.set_defaults(func=cmd_scan)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
