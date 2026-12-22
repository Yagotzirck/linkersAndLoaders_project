import sys
from pathlib import Path

from .dirlib_delete import dirlib_delete
from .dirlib_add import dirlib_add
from .staticlibwriter_exceptions import DirlibWriterError

def dirlib_replace(libPath:str, oldObj:str, newObj:str) -> None:
    """Given an existing directory-format library (IBM-like), replaces the
    object 'oldObj' already present in the library with newObj.
    
    See Linkers and Loaders' Project 6-1 for specs."""

    destPathObj = Path(libPath)
    oldObjPath = destPathObj / oldObj
    if not oldObjPath.exists():
        raise DirlibWriterError(
            f"The specified object to replace '{oldObj}' "
            "doesn't exist"
        )

    newObjPath = Path(newObj)
    if not newObjPath.exists():
        raise DirlibWriterError(
            f"The new object to insert '{newObj}' "
            "doesn't exist"
        )

    mapFilePath = destPathObj / "MAP"
    if not mapFilePath.exists():
        raise DirlibWriterError(
            "No library exists in the specified "
            f"folder:\n{libPath}"
        )

    # Remove the object to replace
    dirlib_delete(libPath, [oldObj])

    # Add the object that replaces the old one
    dirlib_add(libPath, [newObj])


if __name__ == '__main__':
    if len(sys.argv) != 4:
        print(
            f"Usage: {Path(sys.argv[0]).name} <destPath> <oldObjName> <newObjPath>",
            file=sys.stderr
        )
        sys.exit(1)
    dirlib_replace(sys.argv[1], sys.argv[2], sys.argv[3])