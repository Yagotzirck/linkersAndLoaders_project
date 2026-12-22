import sys
from pathlib import Path

from .filelibwriter import FilelibWriter

def filelib_add(libPath:str, srcObjsPaths:list[str]) -> None:
    """Adds objects to an existing directory-format library (a.out - like).

    See Linkers and Loaders' Project 6-3 for specs."""
    libWriter = FilelibWriter(libPath, 'e')
    libWriter.addObjs(srcObjsPaths)
    libWriter.saveToFile()


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(
            f"Usage: {Path(sys.argv[0]).name} <libPath> <newObj1> ... <newObjN>",
            file=sys.stderr
        )
        sys.exit(1)
    filelib_add(sys.argv[1], sys.argv[2:])