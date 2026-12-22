from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path

from ..object.object import Object

from .staticlib_exceptions import StaticlibError

class Staticlib(ABC):
    __slots__ = ('libPath',)
    libPath: str

    def __init__(self, libPath:str):
        self.libPath = libPath


    @abstractmethod
    def getObj(self, sym:str) -> Object | None:
        raise NotImplementedError("getObj() must be implemented by a subclass")

    @abstractmethod
    def getObjs(self) -> tuple[Object, ...]:
        raise NotImplementedError("getObjs() must be implemented by a subclass")


    @staticmethod
    def fromPath(libPath:str) -> Staticlib:
        """Return a Filelib or Dirlib for the given path.

        Raises:
            StaticlibError: If libPath is neither an existing file
                nor an existing directory.
        """
        from .filelib import Filelib
        from .dirlib import Dirlib

        libPathObj = Path(libPath)

        if libPathObj.is_dir():
            return Dirlib(libPath)

        if libPathObj.is_file():
            return Filelib(libPath)

        raise StaticlibError(
            f"{libPath} is neither a file nor a directory "
            "(maybe it's a malformed path?)"
        )