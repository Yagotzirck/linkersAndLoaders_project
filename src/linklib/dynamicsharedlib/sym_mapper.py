from typing import Iterable
from pathlib import Path

from .dslibsdir import DSLIBSDIR, EXT_DSLIB
from .dynamiclib_exceptions import DynlibSymMapperError
from ..object.object import Object, ObjType

class DynlibSymMapper:
    """Map each symbol exported from the specified shared libraries
    to the defining library's name."""
    __slots__ = (
        'symToLibMap',
        'usedLibs'
    )
    symToLibMap:    dict[str, str]
    usedLibs:       set[str]

    def __init__(self, libNames: Iterable[str]):
        libsByName:dict[str, Object] = dict()

        for libName in libNames:
            libName = Path(libName).stem

            if libName in libsByName:
                continue    # Skip duplicates
            libPath = str(DSLIBSDIR / f"{libName}{EXT_DSLIB}")
            lib = Object.readFromFilename(libPath)

            if lib.objType != ObjType.DynSharedLib:
                raise DynlibSymMapperError(
                    f"Object '{lib.objFileName}' isn't a "
                    "dynamic shared library"
                )

            libsByName[libName] = lib

        self.symToLibMap = {
            sym.name: libName
            for libName, libObj in libsByName.items()
            for sym in libObj.getDefSyms()
        }
        self.usedLibs = set()


    def isSymDefined(self, symName: str) -> bool:
        """Return True if there's a dynamic library exporting the symbol
        `symName`, and record the defining library name in `usedLibs`.

        Return False if no library defines the symbol.
        """
        if symName in self.symToLibMap:
            self.usedLibs.add(self.symToLibMap[symName])
            return True

        return False