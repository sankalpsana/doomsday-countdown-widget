# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ["widget.py"],
    pathex=[],
    binaries=[],
    datas=[
        ("assets/*.png", "assets"),
        ("assets/app.ico", "assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "numpy",
        "pandas",
        "scipy",
        "matplotlib",
        "torch",
        "cv2",
        "unittest",
        "pydoc",
        "doctest",
        "test",
    ],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DoomsdayWidget",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets\\app.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="DoomsdayWidget",
)
