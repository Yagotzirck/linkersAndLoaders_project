from linklib.object.symbol import Symbol
from .staticlibwriter_exceptions import DirlibWriterError

def dirlib_getDuplicatedSymsChecker(mapFilePath=None):
    def checkForDuplicatedSyms(
        currSyms:list[Symbol],
        currObjFileName: str,
    ) -> None:
        """Helper method that makes sure none of the symbols in the
        'currSyms' list from the currently examined object 'currObjFileName'
        have been previously encountered."""
        for sym in currSyms:
            olderSymDefinerObjName = defSymsObjs.get(sym.name)
            if olderSymDefinerObjName is not None:
                raise DirlibWriterError(
                    f"The symbol '{sym.name}' is defined more than once\n"
                    f"\tFirst object: {olderSymDefinerObjName}\n"
                    f"\tSecond object: {currObjFileName}\n"
                )
            else:   # Insert the symbol in the dict
                defSymsObjs[sym.name] = currObjFileName

    # Use a dict to scan for defined symbols occurring more than once.
    #   Key:    defined symbol
    #   Value:  object file where the symbol has been found 
    defSymsObjs = dict()
    if mapFilePath is not None:
        # If a MAP file path is specified, populate the dict with the
        # symbols already defined in it.
        # We go under the assumption that the MAP file was properly
        # created and no duplicate symbols are defined in it
        with open(mapFilePath, 'r') as map_fp:
            for line in map_fp:
                syms = line.split()
                libObjName = syms[0]
                for sym in syms:
                    defSymsObjs[sym] = libObjName

    return checkForDuplicatedSyms