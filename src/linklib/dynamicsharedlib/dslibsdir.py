from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parents[2]
DSLIBSDIR = _SRC_DIR / "ch10_dynLinkLoad/dslibs"
EXT_DSLIB = ".lk"

DSLIBSDIR.mkdir(exist_ok=True)