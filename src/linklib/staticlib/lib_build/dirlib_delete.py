import sys, os
from pathlib import Path

from .staticlibwriter_exceptions import DirlibWriterError

def dirlib_delete(libPath:str, objNames:list[str]) -> None:
    """Deletes the objects listed in objNames from an existing
    directory-format library (IBM-like).

    See Linkers and Loaders' Project 6-1 for specs."""

    if not objNames:
        raise DirlibWriterError(
            "You must specify one or more .lk object files "
            "to delete from the library"
        )

    destPathObj = Path(libPath)
    mapFilePath = destPathObj / "MAP"
    if not mapFilePath.exists():
        raise DirlibWriterError(
            "No library exists in the specified "
            f"folder:\n{libPath}"
        )

    # Remove the objects from the MAP file
    with open(mapFilePath, 'r') as map_fp:
        mapLines = map_fp.readlines()

    with open(mapFilePath, 'w') as map_fp:
        map_fp.writelines(
            line
            for line in mapLines
            if line.split()[0] not in objNames
        )

    # Delete the object files from the lib folder
    for objNameToDelete in objNames:
        objPathToDelete = Path(destPathObj / objNameToDelete)
        if not objPathToDelete.exists():
            print(
                f"{objPathToDelete} not found. Skipping...",
                file=sys.stderr
            )
            continue
        os.remove(objPathToDelete)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(
            f"Usage: {Path(sys.argv[0]).name} <destPath> <delObj1> ... <delObjN>",
            file=sys.stderr
        )
        sys.exit(1)
    dirlib_delete(sys.argv[1], sys.argv[2:])