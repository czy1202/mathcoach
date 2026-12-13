# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：Windows 桌面版（onedir）。

用法：
    python -m PyInstaller --noconfirm --clean mathcoach.spec

产物：
    dist/mathcoach/mathcoach.exe

说明：
- 只打包运行 Web 需要的依赖，不包含 sentence-transformers / torch；
  桌面版检索固定走 BM25（见 launcher.py）。
- kb/ 与 web/static 作为数据文件打进包内。
"""

from PyInstaller.utils.hooks import collect_submodules

hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("fastapi")
    + collect_submodules("web")
    + collect_submodules("rag")
)

datas = [
    ("web/static", "web/static"),
    ("kb", "kb"),
    (".env.example", "."),
]

a = Analysis(
    ["launcher.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "sentence_transformers",
        "torch",
        "transformers",
        "scipy",
        "pandas",
        "matplotlib",
        "IPython",
        "notebook",
        "pytest",
        "eval.ocr_eval",
        "eval.ablation",
        "eval.run_eval",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="mathcoach",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="web/static/icons/mathcoach.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="mathcoach",
)
