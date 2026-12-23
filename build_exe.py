"""Build the standalone XTS_License_Generator.exe with PyInstaller.

Run: uv run python build_exe.py
Output: dist/XTS_License_Generator.exe (single file, no Python needed on target PC).
"""
import PyInstaller.__main__
from pathlib import Path

ROOT = Path(__file__).parent

PyInstaller.__main__.run([
    str(ROOT / "admin_ui.py"),
    "--name=XTS_License_Generator",
    "--onefile",
    "--windowed",
    "--clean",
    "--noconfirm",
    "--collect-data=customtkinter",
    f"--icon={ROOT / 'assets' / 'XTS_License_Generator.ico'}",
    f"--add-data={ROOT / 'assets' / 'XTS_License_Generator.ico'};assets",
    f"--distpath={ROOT / 'dist'}",
    f"--workpath={ROOT / 'build'}",
    f"--specpath={ROOT / 'build'}",
])
