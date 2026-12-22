"""Script to invoke from the command prompt to print information
about one or more object files.
Launch it without any args for usage instructions."""
import sys
from linklib.object.object import Object
from linklib.object.obj_exceptions import ObjectError

def objInfo(argv:list[str]) -> None:
    if len(argv) == 1:
        print(
            "Usage: "
            f"python {argv[0]} <objFile1.lk> <objFile2.lk> ... <objFileN.lk",
            file=sys.stderr
        )
        return

    objFiles = argv[1:]
    for objFile in objFiles:
        try:
            obj = Object.readFromFilename(objFile)
        except ObjectError as exc:
            print(exc, file=sys.stderr)
        else:
            print(obj)
            print(80 * '=')
            print()


if __name__ == "__main__":
    objInfo(sys.argv)