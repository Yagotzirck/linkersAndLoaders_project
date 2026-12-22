import io
from typing import NamedTuple, BinaryIO
from pathlib import Path

from .staticlib import Staticlib
from ..object.object import Object

from .staticlib_exceptions import FilelibError

class ObjProps(NamedTuple):
    offset: int
    size:   int

class Filelib(Staticlib):
    MAGICID = 'LIBRARY'
    __slots__ = (
        'symObjProps',
        'hdrExtraFields'
    )
    symObjProps: dict[str, ObjProps]
    hdrExtraFields: tuple[str, ...]

    def __init__(self, libPath:str):
        super().__init__(libPath)

        if not Path(libPath).is_file():
            raise FilelibError(f"Library file '{libPath}' doesn't exist")

        with open(libPath, 'rb') as lib_fp:
            hdrFields = lib_fp.readline().decode().split()
            if len(hdrFields) < 3:
                raise FilelibError(
                    "The library's 1st line must have at least 3 fields, "
                    f"got {len(hdrFields)}"
                )

            if hdrFields[0] != self.MAGICID:
                raise FilelibError(
                    "The library's 1st line must start with the "
                    f"magic id '{self.MAGICID}', got '{hdrFields[0]}'"
                )

            numObjs = self._read_hex(hdrFields[1], 'numObjs')
            symTblOffset = self._read_hex(hdrFields[2], 'symTblOffset')
            self.hdrExtraFields = tuple(hdrFields[3:])
            

            # Read the symbol table in the dict symObjProps as key-value
            # pairs, where to each symbol (key) are associated the offset
            # and size (value) of the object that defines that symbol.
            self.symObjProps = dict()
            lib_fp.seek(symTblOffset)
            for i in range(numObjs):
                objOff, rawObjSize, *objDefSyms = lib_fp.readline().decode().split()

               # convert objOff and rawObjSize from str to int
                objOff = self._read_hex(objOff, f'objOff (obj #{i})')
                rawObjSize = self._read_hex(
                    rawObjSize, f'rawObjSize (obj #{i})'
                )

                # Associate the symbol to the offset and size
                # of the object defining it
                for sym in objDefSyms:
                    self.symObjProps[sym] = ObjProps(objOff, rawObjSize)


    def getObj(self, sym:str) -> Object | None:
        """Given the symbol name 'sym', returns the object that defines 'sym'
        if it is contained inside the library; otherwise, None is returned."""
        objProps = self.symObjProps.get(sym)
        if objProps is None:
            return None

        with open(self.libPath, 'rb') as lib_fp:
            return self._instantiateObj(lib_fp, objProps)
        

    def getObjs(self) -> tuple[Object, ...]:
        """Read and return each unique object file referenced by this library."""
        # An object may be referenced by multiple symbols; use an intermediate set
        # to deduplicate offset references.

        # Also, sort by the objects' offsets inside the library
        # (not strictly necessary, but we'll have an order correspondence
        # when building the static shared library in chapter 9, allowing
        # for better debugging / checking).
        objsProps = sorted(
            set(self.symObjProps.values()),
            key=lambda x:x.offset
        )

        with open(self.libPath, 'rb') as lib_fp:
            return tuple(
                self._instantiateObj(lib_fp, objProps)
                for objProps in objsProps
            )


    def _instantiateObj(self, lib_fp:BinaryIO, objProps:ObjProps) -> Object:
        """Helper method for getObj() and getObjs() which instantiates
        the library object located at the offset within the library
        specified in the 'objProps' argument."""
        lib_fp.seek(objProps.offset)
        objRawData = lib_fp.read(objProps.size)

        if len(objRawData) != objProps.size:
            raise FilelibError(
                f"Could not read 0x{objProps.size:X} bytes at offset "
                f"0x{objProps.offset:X} from {self.libPath!r}"
            )
        
        objName = f"Obj from lib '{self.libPath}', offset 0x{objProps.offset:X}"
        # Use TextIOWrapper since Object.readFromFile reads files in
        # text mode, and we opened the library in binary mode
        with io.TextIOWrapper(
            io.BytesIO(objRawData),
            encoding='utf-8'
        ) as objAsText: 
            return Object.readFromFile(objAsText, objName)


    @staticmethod
    def _read_hex(
        value:str,
        fieldName:str
    ) -> int:
        try:
            int_value = int(value, 16)
        except ValueError:
            raise FilelibError(
                f"Value '{value}' for field '{fieldName}' "
                "isn't a valid hex value"
            ) from ValueError

        return int_value