from typing import Iterable

from .staticlib import Staticlib
from ..object.object import Object

class StaticlibContainer:
    __slots__ = ('libs',)
    libs: tuple[Staticlib, ...]

    def __init__(self, libPaths:Iterable[str]):
        self.libs = tuple(
            Staticlib.fromPath(libPath)
            for libPath in libPaths
        )


    def getObj(self, symName: str) -> Object | None:
        """Searches the contained libraries in order and returns the first
        object defining 'symName'; if no library defines the requested symbol,
        None is returned.
        """
        for lib in self.libs:
            objDefiningSymName = lib.getObj(symName)
            if objDefiningSymName is not None:
                return objDefiningSymName

        return None


    def getNumLibs(self) -> int:
        return len(self.libs)

    def get1stLibObjs(self) -> tuple[Object, ...]:
        return self.libs[0].getObjs()