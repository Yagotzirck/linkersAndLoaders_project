from io import StringIO
from pathlib import Path
from dataclasses import dataclass

from linklib.object.object import Object
from .sslibsdir import SSLIBSDIR, STUB_EXT
from .staticsharedlib_exceptions import StublibWriterError

@dataclass(slots=True)
class SymTblEntry:
    """A dataclass representing a symbol table entry for one object
    inside the stub library."""
    offset: str
    size: str
    defSyms: str

    def __init__(self, offset:int, size:int, obj:Object):
        self.offset =   f"{offset:06x}"
        self.size =     f"{size:06x}" 

        self.defSyms = ' '.join(
            sym.name
            for sym in obj.getDefSyms()
        )

    def __str__(self) -> str:
        return f"{self.offset} {self.size} {self.defSyms}\n"

class StublibWriter:
    """Support class to create stub libraries."""

    # In order to make the byte length of the library header predictable,
    # we'll use a fixed length for the fields:
    #   "LIBRARY": 7 bytes / chars
    #   <numObjs>: 4 bytes / chars, pad with zeros if there are < 0x1000 objs
    #   <symTblOffset>: 6 bytes, pad with zeros if lib size < 0x100000 bytes
    # Unlike in the class FilelibWriter, the header line isn't truly fixed
    # since it also contains the library name and the names of the libraries
    # the current library depends on.
    # Therefore, the lib header's length can be separated in two parts:
    #
    # - 1st part (constant, given by the 3 fields mentioned above):
    #   7 + ' ' + 4 + ' ' + 6 + ' ' = 20 bytes long.
    #
    # - 2nd part (variable, given by the name of the library
    #   and its dependencies), must be calculated at runtime.
    #
    # In the unlikely case that the written header doesn't match the
    # expected length, an exception will be raised.
    LIBHDR_1STPART_LEN = 20

    MAGICID = 'LIBRARY'
    OBJ_SEP = b'\n\n'   # Separator chars between objects inside the lib file

    __slots__ = (
        'libhdr_2ndPart',
        'libhdr_len',
        'libName',
        'objs'
    )
    libhdr_2ndPart: str
    libhdr_len: int
    libName: str
    objs: tuple[Object, ...]


    def __init__(
        self,
        objs:tuple[Object, ...],
        libName:str, 
        dependencyLibs: tuple[str, ...]
    ):
        """Create a StublibWriter instance.

        Parameters
        ----------
        objs : tuple[Object, ...]
            Objects used to create the stub library.
        libName : str
            Name of the static shared-library stub to create.
        dependencyLibs : tuple[str, ...]
            Names of static shared libraries that the stub library depends on.
        """
        
        # Use Path.stem to remove any possible path and file extension parts
        # from the name args
        self.libName = str(Path(libName).stem)
        dependencyLibs = tuple(
            str(Path(depLib).stem)
            for depLib in dependencyLibs
        )

        # Create the 2nd part of the library header, consisting of the
        # library name and the names of the libraries on which it depends.
        # Also, put a newline char at the end of the built string.
        self.libhdr_2ndPart = ' '.join((
            self.libName,
            *dependencyLibs,
            '\n'
        ))

        self.libhdr_len = self.LIBHDR_1STPART_LEN + len(self.libhdr_2ndPart)

        self._getObjs(objs)


    def _getObjs(self, objs:tuple[Object, ...]) -> None:
        """Adds the objects in 'objs' to the stub library, containing only
        the objects' symbols."""
        # NOTE: since the objects are coming from a static library, we can
        # omit the checks for duplicated symbols and for objects not having
        # defined symbols, since both checks have been handled when creating
        # the static library from where the objects come from.
        self.objs = tuple(
            Object(
                syms=obj.syms,
                objFileName=obj.objFileName
            )
            for obj in objs
        )
    

    def _convertDefSymsToAbsolute(self) -> None:
        """Convert the defined symbols contained in each object to absolute."""
        # NOTE: The symbols refer to the same segments updated by the linker,
        # so we can modify them in-place without requiring the global symbol
        # table as an argument.
        for obj in self.objs:
            for sym in obj.getDefSyms():
                sym.convertToAbsoluteAddr()


    def saveToFile(self) -> None:
        """Saves the created stub library as f"{self.libName}.stub", in the
        directory specified by 'SSLIBDIR'."""
        self._convertDefSymsToAbsolute()

        objsRawData = tuple(
            self._getObjRawData(obj)
            for obj in self.objs
        )

        symTblOffset = self.libhdr_len + sum(
            len(obj) + len(self.OBJ_SEP)
            for obj in objsRawData
        )

        ############# Build the library header ############# 
        libHdr_1stPart = (
            f"{self.MAGICID} "
            f"{len(self.objs):04X} "
            f"{symTblOffset:06X} "
        )

        libHdr = (libHdr_1stPart + self.libhdr_2ndPart).encode()
        if len(libHdr) != self.libhdr_len:
            raise StublibWriterError(
                f"Library header is {len(libHdr)} bytes "
                f"instead of {self.libhdr_len}:\n"
                f"{libHdr.decode()}"
            )

        ############# Write the library file ############# 
        libFilePath = SSLIBSDIR / Path(self.libName).with_suffix(STUB_EXT)
        with open(libFilePath, 'wb') as lib_fp:
            lib_fp.write(libHdr)    # Write the header

            currOffset = len(libHdr)
            symTbl:list[SymTblEntry] = []

            # Write the objects' raw data
            for obj in self.objs:
                objRawData = self._getObjRawData(obj)
                objSize = len(objRawData)
                lib_fp.write(objRawData)
                lib_fp.write(self.OBJ_SEP)

                # Create a symbol table entry for the current object
                symTbl.append(SymTblEntry(
                    currOffset,
                    objSize,
                    obj
                ))
                currOffset += objSize + len(self.OBJ_SEP)

            # Write the symbol table
            for symTblEntry in symTbl:
                lib_fp.write(str(symTblEntry).encode())


    @staticmethod
    def _getObjRawData(obj:Object) -> bytes:
        """Obtain the raw bytes for a given object as if we're reading from
        a .lk file, in order to embed it inside the stub library."""
        text_buffer = StringIO(newline='\n')
        obj.writeToFile(text_buffer)
        return text_buffer.getvalue().encode("utf-8")