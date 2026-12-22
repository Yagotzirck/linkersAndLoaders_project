"""Script to invoke from the command prompt to wrap a routine
in a specified object, independently from the linker (part of
Project 8.2).
Launch it without any args for usage instructions."""
import sys

from linklib.object.object import Object
from linklib.cmdline_stuff import ArgError, validate_byteorder

def wrap_routine(argv:list[str]) -> None:
    if len(argv) != 4:
        print(
            "Usage: "
            f"python {argv[0]} <routineSymName> <objFile.lk> <byteorder>\n",
            "where <byteorder> = 'big' | 'little'.",
            file=sys.stderr
        )
        return

    routineSymName = argv[1]
    objFilename = argv[2]
    byteorder = argv[3]

    if not validate_byteorder(byteorder):
        raise ArgError(
            f"byteorder must be either 'big' or 'little', got '{byteorder}'"
        )

    obj = Object.readFromFilename(objFilename)
    obj.wrap_routine(
        {routineSymName}, # the method expects a set
        byteorder
    )
    obj.save_file(objFilename)

if __name__ == "__main__":
    wrap_routine(sys.argv)