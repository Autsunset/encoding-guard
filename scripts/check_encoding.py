#!/usr/bin/env python3
"""编码校验工具 (Encoding Guard Skill)

校验文件编码是否被意外改变。支持两种模式:
1. 单文件校验: python scripts/check_encoding.py <file>
2. 全量扫描  : python scripts/check_encoding.py [--dir .]

校验逻辑:
- 有 git 时: 与 git 中的版本对比编码,不同则报错
- 无 git 时: 仅报告当前编码 (无法判断是否被改变)
"""
import sys
import os
import argparse
import subprocess

# 强制 UTF-8 输出 (解决 Windows GBK 终端编码问题)
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

try:
    import chardet
except ImportError:
    print("[ERROR] 请先安装 chardet: pip install chardet", file=sys.stderr)
    sys.exit(2)

SAFE_ENCODINGS = {"utf-8", "utf-8-sig", "ascii"}
SOURCE_EXTS = {".cpp", ".h", ".c", ".hpp", ".cc", ".cxx", ".hxx", ".c++",
               ".java", ".cs", ".go", ".rs", ".py", ".js", ".ts"}


def detect_encoding(file_path: str) -> tuple[str, float]:
    with open(file_path, "rb") as f:
        raw = f.read()
    if not raw:
        return "ascii", 1.0
    result = chardet.detect(raw)
    enc = (result.get("encoding") or "unknown").lower()
    if enc in ("gb2312", "gbk", "gb18030"):
        enc = "gbk"
    return enc, result.get("confidence") or 0.0


def git_encoding(file_path: str) -> str | None:
    """获取 git 中该文件 HEAD 版本的编码,无 git 返回 None"""
    try:
        result = subprocess.run(
            ["git", "show", f"HEAD:{file_path}"],
            capture_output=True, timeout=10,
        )
        if result.returncode != 0:
            return None
        raw = result.stdout
        if not raw:
            return "ascii"
        det = chardet.detect(raw)
        enc = (det.get("encoding") or "unknown").lower()
        if enc in ("gb2312", "gbk", "gb18030"):
            enc = "gbk"
        return enc
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def check_file(file_path: str, use_git: bool = True) -> int:
    """返回 0=通过, 1=编码被改变, 2=错误"""
    if not os.path.exists(file_path):
        print(f"[ERROR] 文件不存在: {file_path}", file=sys.stderr)
        return 2

    cur_enc, conf = detect_encoding(file_path)

    if not use_git:
        safe = "[OK]" if cur_enc in SAFE_ENCODINGS else "[WARN]"
        print(f"{safe} {file_path} -> {cur_enc.upper()} (confidence: {conf:.2f})")
        return 0

    git_enc = git_encoding(file_path)
    if git_enc is None:
        # 无 git,只报告当前编码
        safe = "[OK]" if cur_enc in SAFE_ENCODINGS else "[WARN]"
        print(f"{safe} {file_path} -> {cur_enc.upper()} (confidence: {conf:.2f})  [无 git 历史]")
        return 0

    if cur_enc == git_enc or (cur_enc in SAFE_ENCODINGS and git_enc in SAFE_ENCODINGS):
        print(f"[OK] {file_path} -> {cur_enc.upper()}  (git: {git_enc.upper()})")
        return 0
    else:
        print(f"[FAIL] {file_path} 编码被改变!  git:{git_enc.upper()} -> 当前:{cur_enc.upper()}")
        print(f"   恢复命令: git checkout -- {file_path}")
        return 1


def check_dir(root: str) -> int:
    exit_code = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in
                       {".git", "build", "node_modules", "__pycache__",
                        ".vs", "x64", "Debug", "Release", "third_party", "3rdparty"}]
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in SOURCE_EXTS:
                continue
            fp = os.path.join(dirpath, fn)
            # 转成相对路径便于 git 查询
            rel = os.path.relpath(fp, root)
            code = check_file(fp, use_git=True)
            if code == 1:
                exit_code = 1
    return exit_code


def main():
    parser = argparse.ArgumentParser(description="编码校验工具")
    parser.add_argument("file", nargs="?", help="要校验的文件 (省略则全量扫描)")
    parser.add_argument("--dir", default=".", help="扫描目录 (默认当前目录)")
    parser.add_argument("--no-git", action="store_true", help="不对比 git,仅报告当前编码")
    args = parser.parse_args()

    if args.file:
        sys.exit(check_file(args.file, use_git=not args.no_git))
    else:
        sys.exit(check_dir(args.dir))


if __name__ == "__main__":
    main()
