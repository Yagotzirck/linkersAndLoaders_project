import sys
from pathlib import Path

from .filelibwriter import FilelibWriter

def filelib_delete(libPath:str, delObjIdx:int) -> None:
    """Deletes the object specified by the index 'delObjIdx' from an existing
    file-format library (a.out-like), where the index identifies the object's
    position/row (1-n) in the library's symbol table.

    Note that unlike the directory-format library we delete only one object
    at a time: working with a list of objects to delete is more complicated
    and not worth the effort (the only way to identify objects is either by
    symtable index or by offset, and both change after each object is deleted;
    it would have been easier if the file format's specs in the book included
    the original object's name to better identify it inside the library,
    but whatever.)

    See Linkers and Loaders' Project 6-3 for specs."""

    libWriter = FilelibWriter(libPath, 'e')
    libWriter.deleteObj(delObjIdx)
    libWriter.saveToFile()

if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(
            f"Usage: {Path(sys.argv[0]).name} <libPath> <delObjOffset1> ... <delObjOffsetN>",
            file=sys.stderr
        )
        sys.exit(1)

    delObjIdx = int(sys.argv[2])
    filelib_delete(sys.argv[1], delObjIdx)