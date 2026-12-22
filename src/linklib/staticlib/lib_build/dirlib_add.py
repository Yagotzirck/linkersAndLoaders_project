import sys
from pathlib import Path

from linklib.object.object import Object
from .dirlib_helpers import dirlib_getDuplicatedSymsChecker
from .staticlibwriter_exceptions import DirlibWriterError

def dirlib_add(libPath:str, srcObjsPaths:list[str]) -> None:
    """Adds objects to an existing directory-format library (IBM-like).

    See Linkers and Loaders' Project 6-1 for specs."""

    if not srcObjsPaths:
        raise DirlibWriterError(
            "You must specify one or more .lk object files "
            "to add to the library"
        )

    objs = [
        Object.readFromFilename(currFileName)
        for currFileName in srcObjsPaths
    ]


    destPathObj = Path(libPath)
    mapFilePath = destPathObj / "MAP"
    if not mapFilePath.exists():
        raise DirlibWriterError(
            "No library exists in the specified "
            f"folder:\n{libPath}"
        )

    checkForDuplicatedSyms = dirlib_getDuplicatedSymsChecker(mapFilePath)

    with open(mapFilePath, 'a') as map_fp:
        for obj in objs:
            defSyms = obj.getDefSyms()
            if not defSyms:
                # We're inserting only objects containing defined symbols,
                # since an object without def. symbols wouldn't make sense
                # inside a library
                # (it wouldn't resolve any undefined symbol contained in the
                # program where the library is being imported, or in any
                # other object imported from the library itself).
                print(
                    (
                        f"{obj.objFileName} doesn't contain any defined symbols "
                        "and therefore it won't be included in the library"
                    ),
                    file=sys.stderr
                )
                continue

            checkForDuplicatedSyms(defSyms, obj.objFileName)

            print(
                ' '.join(sym.name for sym in defSyms),
                file=map_fp
            )

            # Write the lib object in the output lib folder, assigning to it
            # the name of the first defined symbol it contains
            obj.save_file(str(destPathObj / defSyms[0].name))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(
            f"Usage: {Path(sys.argv[0]).name} <destPath> <newObj1> ... <newObjN>",
            file=sys.stderr
        )
        sys.exit(1)
    dirlib_add(sys.argv[1], sys.argv[2:])