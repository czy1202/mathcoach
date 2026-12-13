"""mathcoach 桌面启动器。

双击打包后的 exe（或运行 python launcher.py）后：

1. 准备同目录下的 .env；
2. 把知识库路径指向随包分发的 kb/；
3. 在 127.0.0.1 上挑选可用端口并启动本地 FastAPI 服务；
4. 自动打开浏览器：首次运行进入网页设置页填写 API Key，之后直接进主界面。

打包版启动成功后会隐藏黑色控制台窗口；页面右上角的“退出”按钮可停止服务。
"""

from __future__ import annotations

import os
import secrets
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

DEFAULT_PORT = 8000
PORT_TRIES = 10


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def bundle_dir() -> Path:
    """打包后的资源目录（PyInstaller 解压目录）；源码模式就是项目根目录。"""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def app_dir() -> Path:
    """可写目录：exe 所在目录，或源码模式的项目根目录。"""
    if _is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _setup_console() -> None:
    """Windows 控制台默认不是 UTF-8，先切一下避免中文乱码。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _ensure_env_file() -> Path:
    env_path = app_dir() / ".env"
    if env_path.exists():
        return env_path

    example = bundle_dir() / ".env.example"
    content = (
        example.read_text(encoding="utf-8")
        if example.exists()
        else ""
    )
    env_path.write_text(content, encoding="utf-8")
    return env_path


def _load_env(env_path: Path) -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path, override=False)
        return
    except Exception:
        pass

    # dotenv 不可用时的极简兜底：只解析 KEY=VALUE
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _apply_bundled_paths() -> None:
    """桌面版使用随包分发的 kb/；源码模式也指向项目里的 kb/。

    打包后 `.env` 是从 `.env.example` 复制的，里面是 `kb/...` 相对路径；
    它们会相对 exe 目录解析，而资源在 `_internal/` 下。因此打包模式必须
    用绝对路径覆盖，而不是 setdefault。
    """
    kb = bundle_dir() / "kb"
    if kb.exists():
        paths = {
            "CMC_INDEX_PATH": kb / "problems.jsonl",
            "CMC_ANSWERS_PATH": kb / "answers.jsonl",
            "CMC_EMBEDDINGS_PATH": kb / "embeddings.npz",
            "CMC_LATEX_PATH": kb / "question_latex.json",
        }
        for key, value in paths.items():
            if _is_frozen():
                os.environ[key] = str(value)
            else:
                os.environ.setdefault(key, str(value))

    if _is_frozen():
        # 轻量桌面版不带 BGE/torch，检索固定走 BM25，避免每次启动等模型。
        os.environ["CMC_RETRIEVER"] = "bm25"


def _pick_port(start: int = DEFAULT_PORT) -> int:
    for port in range(start, start + PORT_TRIES):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return start


def _open_browser_later(url: str, delay: float = 1.5) -> None:
    time.sleep(delay)
    try:
        webbrowser.open(url)
    except Exception:
        pass


def _hide_console_later(delay: float = 2.5) -> None:
    """启动成功后隐藏 Windows 控制台，避免用户看到黑窗口。"""
    time.sleep(delay)
    try:
        import ctypes

        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass


def _entry_path() -> str:
    """没有 Key 时先打开设置页，否则直接进主界面。"""
    return "/" if os.environ.get("OPENAI_API_KEY", "").strip() else "/setup"


def _print_banner(url: str) -> None:
    print()
    print("  mathcoach 已启动")
    print(f"  访问地址：{url}")
    print("  浏览器会自动打开；页面右上角“退出”可以停止服务。")
    print()


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    no_browser = "--no-browser" in args or os.environ.get(
        "MATHCOACH_NO_BROWSER"
    ) == "1"

    # PyInstaller 子进程模式：只执行沙箱脚本，不启动服务、不打开浏览器。
    if "--run-python" in args:
        index = args.index("--run-python")
        if index + 1 >= len(args):
            print("缺少脚本路径。", file=sys.stderr)
            return 2
        import runpy

        try:
            runpy.run_path(args[index + 1], run_name="__main__")
        except SystemExit:
            raise
        except Exception:
            import traceback

            traceback.print_exc()
            return 1
        return 0

    _setup_console()
    os.chdir(app_dir())

    env_path = _ensure_env_file()
    _load_env(env_path)
    _apply_bundled_paths()

    # 首次启动由网页设置页填写 Key；token 防止其他网页/进程乱调设置接口。
    # 测试或高级用法可通过环境变量固定 token。
    token = os.environ.get("MATHCOACH_SETUP_TOKEN") or secrets.token_urlsafe(8)
    os.environ["MATHCOACH_SETUP_TOKEN"] = token
    os.environ["MATHCOACH_DESKTOP"] = "1"
    os.environ["MATHCOACH_ENV_PATH"] = str(env_path)

    port = _pick_port()
    url = (
        f"http://127.0.0.1:{port}{_entry_path()}"
        f"?token={token}"
    )
    _print_banner(url)
    if not no_browser:
        threading.Thread(
            target=_open_browser_later, args=(url,), daemon=True
        ).start()
    if _is_frozen():
        threading.Thread(target=_hide_console_later, daemon=True).start()

    import uvicorn

    from web.app import app

    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    except KeyboardInterrupt:
        pass
    finally:
        print("\nmathcoach 已停止。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
