# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['src/voice_changer_x/__main__.py'],
    pathex=[],
    binaries=[],
    datas=[('src/voice_changer_x/logo.png', 'voice_changer_x'), ('src/voice_changer_x/logo.ico', 'voice_changer_x')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='VoiceChangerX',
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
    icon=['src/voice_changer_x/logo.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='VoiceChangerX',
)
