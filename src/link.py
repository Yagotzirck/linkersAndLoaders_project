"""Script to invoke from the command prompt to launch the linker.
Launch it without any args for usage instructions."""
import sys

from collections import defaultdict

from linklib.linker.linker import Linker
from linklib.cmdline_stuff import convertArgToInt, ArgError


SLIBSMARKER     = "-slibs"
SSLIBSMARKER    = "-sslibs"  # static shared libraries (chapter 9)
DSLIBSMARKER    = "-dslibs"  # dynamic shared libraries (chapter 10)
OBJSMARKER      = "-objs"
ENDIANMARKER    = "-byteorder"
OUTMARKER       = "-out"
STARTADDRMARKER = "-startaddr"
PAGESIZEMARKER  = "-pagesize"
WORDALIGNMARKER = "-wordalign"
OUT_TYPE_MARKER = "-type"
WRAPMARKER      = "-w"
GCMARKER        = "-gcentryseg"


def printUsageMsg(scriptName:str) -> None:
    usageMsg = (
        "Usage:\n"
        f"python {scriptName}\n"
        f"\t{ENDIANMARKER} <big|little> (default = little)\n"
        f"\t{OUTMARKER} <outObjFile.lk> \n"
        f"\t{OBJSMARKER} <objectsList> (mandatory if -type = <exe|dslib>)\n"
        f"\t{SLIBSMARKER} <staticLibsList> (mandatory with one input lib if -type = sslib)\n"
        f"\t{SSLIBSMARKER} <staticSharedLibsList> (optional)\n"
        f"\t{DSLIBSMARKER} <dynamicSharedLibsList> (optional)\n"
        f"\t{WRAPMARKER} <symbolsList> (optional)\n"
        f"\t{STARTADDRMARKER} <hexValue> (default = 0x1000)\n"
        f"\t{PAGESIZEMARKER}  <hexValue> (default = 0x1000)\n"
        f"\t{WORDALIGNMARKER} <hexValue> (default = 0x4)\n"
        f"\t{GCMARKER} <segName> (optional)\n"
        f"\t{OUT_TYPE_MARKER} <exe|sslib|dslib> (default = exe)\n\n"

        f"{ENDIANMARKER} specifies the architecture's "
        "endianness (either little or big);\n\n"

        f"{OUTMARKER} specifies the name for the output object "
        "file created by the linker;\n\n"

        f"{OBJSMARKER} specifies the list of the input object files\n"
        "to be linked together;\n\n"

        f"{SLIBSMARKER} specifies the list of static libraries resolving any\n"
        "possibly undefined symbols present in the input object files;\n\n"

        f"{SSLIBSMARKER} specifies the list of static shared library names (part of\n"
        "Chapter 9's static shared libraries project);\n\n"
        
        f"{DSLIBSMARKER} specifies the list of dynamic shared library names (part of\n"
        "Chapter 10's dynamic shared libraries project);\n\n"

        f"{WRAPMARKER} specifies the list of symbols to replace with a\n"
        f"wrapper; for instance, '{WRAPMARKER} symName' redirects all\n"
        "references to 'symName' to a new symbol 'wrap_symName', whereas\n"
        "the definition of 'symName' is renamed to 'real_symName'.\n\n"

        f"{STARTADDRMARKER}, {PAGESIZEMARKER} and {WORDALIGNMARKER} should "
        "be self-explanatory;\n\n"

        f"{GCMARKER} specifies the name of the segment containing the entry\n"
        "point, so that the garbage collector can discard all segments that\n"
        "aren't referenced starting from the entry point (part of\n"
        "Chapter 11's project);\n\n"

        f"{OUT_TYPE_MARKER} specifies the type of the output linked object:\n"
        "\t'exe':   final linked executable;\n\n"

        "\t'dslib': dynamic shared library (chapter 10); the resulting .lk\n"
        "\tfile will be saved in 'ch10_dynLinkLoad/dslibs/';\n\n"

        "\t'sslib': static shared library (chapter 9); an accompanying stub\n"
        "\tlibrary is created with .stub extension and the same name as the\n"
        "\toutput library (e.g. if the output linked file is 'libc.lk', a stub\n"
        "\tlibrary called 'libc.stub' is created as well).\n"
        "\tBoth the .lk and the .stub files are saved in the directory\n"
        "\t'ch09_staticSharedLibs/sslibs/'.\n\n"
    )
    print(usageMsg, file=sys.stderr)


def getArgs(argList:list[str]) -> defaultdict[str, list[str]]:
    """Helper method to extract arguments from the args' list.
    For simplicity, we always return a slice even if it consists
    of just one argument, and let the caller handle the rest.
    """

    def checkIfArgIsKnown(arg:str) -> None:
        validArgTypes = {
            SLIBSMARKER, SSLIBSMARKER, DSLIBSMARKER, OBJSMARKER, ENDIANMARKER,
            OUTMARKER, STARTADDRMARKER, PAGESIZEMARKER, WORDALIGNMARKER,
            OUT_TYPE_MARKER, WRAPMARKER, GCMARKER
        }

        if arg not in validArgTypes:
            raise ArgError(f"'{arg}' isn't a recognized arg-type marker")

    def validateMandatoryArgs(argGroups:defaultdict[str, list[str]])->None:
        MANDATORY_ARGTYPES = (OUTMARKER, )
        missingMandatoryArgs = []
        for mandatoryArgType in MANDATORY_ARGTYPES:
            if not argGroups[mandatoryArgType]:
                missingMandatoryArgs.append(mandatoryArgType)

        if missingMandatoryArgs:
            missingArgsStr = "\n\t".join(arg for arg in missingMandatoryArgs)
            raise ArgError(
                "The following argument markers are mandatory, but either "
                "haven't been specified or they aren't followed by any args:\n"
                f"{missingArgsStr}"
            )

    def validateSingleArgTypes(argGroups:defaultdict[str, list[str]]) -> None:
        MANDATORY_SINGLE_ARGTYPES   = (OUTMARKER, )

        optionalArgsDefaultValues = {
            OUT_TYPE_MARKER:    "exe",
            ENDIANMARKER:       "little",
            STARTADDRMARKER:    "0x1000",
            PAGESIZEMARKER:     "0x1000",
            GCMARKER:           "",
            WORDALIGNMARKER:    "0x4"
        }

        OPT_SINGLE_ARGTYPES = tuple(optionalArgsDefaultValues.keys())

        for singleArgType in MANDATORY_SINGLE_ARGTYPES:
            numArgs = len(argGroups[singleArgType])
            if numArgs != 1:
                endianArgsStr = ' '.join(
                    arg for arg in argGroups[singleArgType]
                )
                raise ArgError(
                    f"Expected one arg after {singleArgType}, "
                    f"got {numArgs}:\n"
                    f"{endianArgsStr}"
                )

        for optionalArgType in OPT_SINGLE_ARGTYPES:
            numArgs = len(argGroups[optionalArgType])
            if numArgs > 1:
                endianArgsStr = ' '.join(
                    arg for arg in argGroups[optionalArgType]
                )
                raise ArgError(
                    f"Expected at most one arg after {optionalArgType}, "
                    f"got {numArgs}:\n"
                    f"{endianArgsStr}"
                )
            elif numArgs == 0:
                # Set default values for unspecified optional args
                defaultValue = optionalArgsDefaultValues[optionalArgType]
                argGroups[optionalArgType] = [defaultValue]


    if not argList[0].startswith('-'):
        raise ArgError(
            f"First arg must be an arg-type marker (e.g. '{OBJSMARKER}'), "
            f"got '{argList[0]}' instead"
        )

    argGroups = defaultdict(list)
    currArgType = ''
    for arg in argList:
        if arg.startswith('-'):
            checkIfArgIsKnown(arg)
            currArgType = arg
        else:
            argGroups[currArgType].append(arg)

    validateMandatoryArgs(argGroups)
    validateSingleArgTypes(argGroups)
    return argGroups


def link(argv:list[str]) -> None:
    if len(argv) == 1:
        printUsageMsg(argv[0])
        return

    argGroups = getArgs(argv[1:])

    linkerArgs = {
        "out_name":             argGroups[OUTMARKER][0],
        "byteorder":            argGroups[ENDIANMARKER][0],
        "inStaticLibsPaths":    tuple(argGroups[SLIBSMARKER]),
        "ssLibsNames":          tuple(argGroups[SSLIBSMARKER]),             
        "dsLibsNames":          tuple(argGroups[DSLIBSMARKER]),             
        "out_type":             argGroups[OUT_TYPE_MARKER][0],
        "inObjsPaths":          tuple(argGroups[OBJSMARKER]),
        "symsToWrap":           tuple(argGroups[WRAPMARKER]),
        "gcEntrySeg":           argGroups[GCMARKER][0], 

        "out_startAddr": convertArgToInt(
            argGroups[STARTADDRMARKER][0], "startAddr"
        ),
        "pageSize": convertArgToInt(
            argGroups[PAGESIZEMARKER][0], "pageSize"
        ),
        "wordAlignment": convertArgToInt(
            argGroups[WORDALIGNMARKER][0], "wordAlignment"
        )
    }

    linker = Linker(**linkerArgs)

    linkedObj = linker.link(saveToFile=True)

    # Uncomment the following instructions if you want to see
    # the linker's results such as resolved symbols' values,
    # segments' relocated addresses, etc.
    #print(linker)
    #print(linkedObj)


if __name__ == "__main__":
    link(sys.argv)