# Build on each target OS: uv run --locked --group packaging pyinstaller packaging/newscrawler.spec
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, copy_metadata

root = Path(SPECPATH).parent
datas = collect_data_files('newscrawler_local') + collect_data_files('tzdata') + copy_metadata('newscrawler-local')
a = Analysis([str(root/'packaging'/'entrypoint.py')],pathex=[str(root/'src')],datas=datas,hiddenimports=['tzdata','zoneinfo'],hookspath=[],runtime_hooks=[],excludes=[])
pyz = PYZ(a.pure)
exe = EXE(pyz,a.scripts,[],exclude_binaries=True,name='newscrawler-local',debug=False,strip=False,upx=False,console=True)
coll = COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='newscrawler-local')
