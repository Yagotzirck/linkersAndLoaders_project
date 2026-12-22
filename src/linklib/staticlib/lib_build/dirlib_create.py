import glob, sys
from pathlib import Path

from linklib.object.object import Object
from .dirlib_helpers import dirlib_getDuplicatedSymsChecker
from .staticlibwriter_exceptions import DirlibWriterError

def dirlib_create(libPath:str, srcObjsPath:str) -> None:
    """Creates a directory-format library (IBM-like).

    See Linkers and Loaders' Project 6-1 for specs."""

    checkForDuplicatedSyms = dirlib_getDuplicatedSymsChecker()

    objs = [
        Object.readFromFilename(currFileName)
        for currFileName in glob.iglob(f"{srcObjsPath}/*.lk")
    ]

    if not objs:
        raise DirlibWriterError(
            f"The specified src folder {srcObjsPath} does not contain "
            "any .lk object files"
        )

    destPathObj = Path(libPath)
    mapFilePath = destPathObj / "MAP"
    if mapFilePath.exists():
        raise DirlibWriterError(
            "A library already exists in the specified "
            f"destination folder:\n{libPath}"
        )

    destPathObj.mkdir(exist_ok=True)

    with open(mapFilePath, 'w') as map_fp:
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
    if len(sys.argv) != 3:
        print(
            f"Usage: {Path(sys.argv[0]).name} <destPath> <srcObjsPath>",
            file=sys.stderr
        )
        sys.exit(1)
    dirlib_create(sys.argv[1], sys.argv[2])