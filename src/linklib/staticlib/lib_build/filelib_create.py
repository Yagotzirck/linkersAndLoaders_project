import sys
from pathlib import Path

from .filelibwriter import FilelibWriter

def filelib_create(libFile:str, srcObjsPath:str) -> None:
    """Creates a file-format library (.a archive-like).

    See Linkers and Loaders' Project 6-3 for specs."""
    libWriter = FilelibWriter(libFile, 'n')
    libWriter.addObjsInDir(srcObjsPath)
    libWriter.saveToFile()

            

if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(
            f"Usage: {Path(sys.argv[0]).name} <libPath> <srcObjsPath>",
            file=sys.stderr
        )
        sys.exit(1)
    filelib_create(sys.argv[1], sys.argv[2])