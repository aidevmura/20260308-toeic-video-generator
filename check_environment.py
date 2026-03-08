"""
check_environment.py
実行環境の事前確認スクリプト
"""

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent

OK = "[OK]"
NG = "[NG]"
WARN = "[!!]"


def check(label: str, ok: bool, detail: str = "") -> bool:
    mark = OK if ok else NG
    detail_safe = detail.encode("cp932", errors="replace").decode("cp932")
    msg = f"  {mark} {label}"
    if detail_safe:
        msg += f" : {detail_safe}"
    print(msg)
    return ok


def section(title: str) -> None:
    print(f"\n{'-' * 50}")
    print(f"  {title}")
    print(f"{'-' * 50}")


results: list[bool] = []

# ── Python バージョン ──────────────────────────────────────────────────────────
section("Python バージョン")
ver = sys.version_info
ver_str = f"{ver.major}.{ver.minor}.{ver.micro}"
ok = ver.major == 3 and ver.minor >= 10
results.append(check("Python バージョン", ok, f"{ver_str} (3.10+ 推奨)"))

# ── 必要ライブラリ ────────────────────────────────────────────────────────────
section("必要ライブラリ")
LIBS = {
    "anthropic": "anthropic",
    "openai": "openai",
    "moviepy": "moviepy",
    "Pillow": "PIL",
    "sqlite3": "sqlite3",
    "python-dotenv": "dotenv",
    "pydantic": "pydantic",
    "tqdm": "tqdm",
    "requests": "requests",
    "numpy": "numpy",
}
for display, module in LIBS.items():
    try:
        mod = importlib.import_module(module)
        version = getattr(mod, "__version__", "—")
        results.append(check(display, True, version))
    except ImportError:
        results.append(check(display, False, "未インストール"))

# ── FFmpeg ─────────────────────────────────────────────────────────────────────
section("FFmpeg")
ffmpeg_path = shutil.which("ffmpeg")
if not ffmpeg_path:
    # MoviePy 内部の ffmpeg バイナリも確認
    try:
        import imageio_ffmpeg
        ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
if ffmpeg_path:
    try:
        out = subprocess.check_output(
            [ffmpeg_path, "-version"], stderr=subprocess.STDOUT, text=True
        )
        ver_line = out.splitlines()[0][:60]
        results.append(check("ffmpeg", True, ver_line))
    except Exception:
        results.append(check("ffmpeg", True, str(ffmpeg_path)))
else:
    results.append(check("ffmpeg", False, "Not found in PATH"))

# ── .env ファイル ─────────────────────────────────────────────────────────────
section(".env ファイル & APIキー")
env_path = BASE_DIR / ".env"
results.append(check(".env ファイル", env_path.exists(), str(env_path)))

# APIキーの存在チェック（値は表示しない）
from dotenv import load_dotenv  # noqa: E402
load_dotenv(env_path)

anthropic_key = os.getenv("ANTHROPIC_API_KEY", "")
openai_key = os.getenv("OPENAI_API_KEY", "")
results.append(check(
    "ANTHROPIC_API_KEY",
    bool(anthropic_key),
    "設定あり（値は非表示）" if anthropic_key else "未設定",
))
results.append(check(
    "OPENAI_API_KEY",
    bool(openai_key),
    "設定あり（値は非表示）" if openai_key else "未設定",
))

# ── outputs/ フォルダ ─────────────────────────────────────────────────────────
section("outputs/ フォルダ")
for folder in ["outputs", "outputs/images", "outputs/audio", "outputs/videos"]:
    p = BASE_DIR / folder
    results.append(check(folder, p.exists()))

# ── 結果サマリー ──────────────────────────────────────────────────────────────
print(f"\n{'=' * 50}")
all_ok = all(results)
if all_ok:
    print("  [OK] Environment check PASSED --- All items OK")
else:
    ng_count = results.count(False)
    print(f"  [NG] {ng_count} items have issues. Please check above.")
print(f"{'=' * 50}\n")

sys.exit(0 if all_ok else 1)
