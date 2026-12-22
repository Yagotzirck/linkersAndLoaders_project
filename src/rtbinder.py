"""Script to invoke from the command prompt to launch the runtime binder
(part of Project 10.2).
Launch it without any args for usage instructions."""
import sys

from linklib.loader.runtimebinder import RuntimeBinder
from linklib.cmdline_stuff import convertArgToInt, validate_byteorder, ArgError


def rtbinder(argv:list[str]) -> None:
    if len(argv) < 2:
        print(
            "Usage: "
            f"python {argv[0]} <exeObjPath.lk> <pageAlignment> <byteorder>\n"
            "\t<exeObjPath.lk> is mandatory\n"
            "\t<pageAlignment> is a hex value  (default = 1000)\n"
            "\t<byteorder> = 'big' | 'little' (default = 'little')"
            , file=sys.stderr
        )
        return

    exeObjPath = argv[1]

    pageAlignment = (
        convertArgToInt(argv[2], "pageAlignment") if len(argv) >= 3
        else 0x1000
    )

    byteorder = (
        argv[3] if len(argv) >= 4
        else "little"
    )

    if not validate_byteorder(byteorder):
        raise ArgError(
            f"byteorder must be either 'big' or 'little', got '{byteorder}'"
        )

    rtBinder = RuntimeBinder(exeObjPath, pageAlignment, byteorder)
    print(rtBinder)


if __name__ == "__main__":
    rtbinder(sys.argv)