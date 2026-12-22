from pathlib import Path

STUB_EXT = '.stub'  # File extension for the stub library

_SRC_DIR = Path(__file__).resolve().parents[2]
SSLIBSDIR = _SRC_DIR / "ch09_staticSharedLibs/sslibs"

SSLIBSDIR.mkdir(exist_ok=True)