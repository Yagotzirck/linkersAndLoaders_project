import sys
from pathlib import Path

from .filelibwriter import FilelibWriter

def filelib_replace(libPath:str, oldObj:int, newObj:str) -> None:
    """Given an existing file-format library (a.out-like), replaces the
    object 'oldObj' (an index of the object in the lib's symtable) already
    present in the library with newObj (an object file path).
    
    See Linkers and Loaders' Project 6-3 for specs."""

    libWriter = FilelibWriter(libPath, 'e')
    libWriter.deleteObj(oldObj)
    libWriter.addObj(newObj)
    libWriter.saveToFile()

if __name__ == '__main__':
    if len(sys.argv) != 4:
            print(
                f"Usage: {Path(sys.argv[0]).name} <destPath> <oldObjName> <newObjPath>",
                file=sys.stderr
            )
            sys.exit(1)
    filelib_replace(sys.argv[1], int(sys.argv[2]), sys.argv[3])