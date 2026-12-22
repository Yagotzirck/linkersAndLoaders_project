from pathlib import Path

from .staticlib import Staticlib
from ..object.object import Object

from .staticlib_exceptions import DirlibError

class Dirlib(Staticlib):
    SYMTBL_FILENAME = 'MAP'
    __slots__ = ('symObjFiles',)
    symObjFiles: dict[str, str]

    def __init__(self, libPath:str):
        super().__init__(libPath)
        symTblPath = Path(libPath) / self.SYMTBL_FILENAME
        if not symTblPath.is_file():
            raise DirlibError(
                f"The dir library {libPath} doesn't contain the "
                f"symbol table file '{self.SYMTBL_FILENAME}'"
            )

        # Read the symbol table in the dict symObjFiles as
        # key-value pairs, where to each symbol (key) is associated
        # the filename of the object that defines that symbol.
        self.symObjFiles = dict()
        with open(symTblPath, 'rt') as symTbl_fp:
            for line in symTbl_fp:
                currSyms = line.split()
                currObjFilename = currSyms[0] # obj file has same name as 1st sym
                for sym in currSyms:
                    # Associate the symbol to the object file defining it
                    self.symObjFiles[sym] = currObjFilename


    def getObj(self, sym:str) -> Object | None:
        """Given the symbol name 'sym', returns the object that defines 'sym'
        if it is contained inside the library; otherwise, None is returned."""
        objFilename = self.symObjFiles.get(sym)
        return (
            None if objFilename is None
            else
            Object.readFromFilename(str(Path(self.libPath) / objFilename))
        )


    def getObjs(self) -> tuple[Object, ...]:
        """Read and return each unique object file referenced by this library."""
        # A file may be referenced by multiple symbols;
        # use a set to deduplicate paths.
        objPaths = set(
            str(Path(self.libPath) / objFilename)
            for objFilename in self.symObjFiles
        )

        return tuple(
            Object.readFromFilename(objPath)
            for objPath in objPaths
        )