import glob, sys
from pathlib import Path
from dataclasses import dataclass

from linklib.object.object import Object
from linklib.object.symbol import Symbol
from .staticlibwriter_exceptions import FilelibWriterError

@dataclass(slots=True)
class ObjEntry:
    """A dataclass representing an object's data and properties
    relative to the library file containing it."""
    offset: int
    size: int
    data: bytes
    symbols: str

class FilelibWriter:
    """Support class to create / modify file-format libraries."""

    # In order to make the byte length of the library header constant,
    # we'll use a fixed length for the fields:
    #   "LIBRARY": 7 bytes / chars
    #   <numObjs>: 4 bytes / chars, pad with zeros if there are < 0x1000 objs
    #   <symTblOffset>: 6 bytes, pad with zeros if lib size < 0x100,000 bytes
    # Therefore, the lib header is always
    # 7 + ' ' + 4 + ' ' + 6 + '\n' = 20 bytes long.
    # In the unlikely case that the written header doesn't match that,
    # an exception will be raised.
    LIBHDR_LEN = 20

    MAGICID = 'LIBRARY'
    OBJ_SEP = b'\n\n'   # Separator chars between objects inside the lib file

    __slots__ = (
        'libFilePath',
        'objEntries',
        'defSymsObjs',
        'nextOffset'
    )
    libFilePath: str
    objEntries: list[ObjEntry]
    defSymsObjs: dict[str, str]
    nextOffset: int


    def __init__(self, libFilePath:str, mode:str):
        """
        Creates a FilelibWriter instance.

        Parameters
            ----------
            libFilePath : str
                The path of the library file to create or modify.
            mode : str
                A single-character string specifying the operating mode:
            - ``'n'``: Meant for the creation of a new library file;
            - ``'e'``: Meant for editing (add/delete obj files) an already
                existing library file.
        """
        
        self.libFilePath = libFilePath
        if mode not in ("n", "e"):
            raise FilelibWriterError(
                f"invalid mode: {mode!r}; expected 'n' or 'e'"
            )

        libPathObj = Path(libFilePath)
        if libPathObj.exists():
            if mode == 'n':
                raise FilelibWriterError(
                    f"The library '{libFilePath}' already exists"
                )
            # mode = 'e'
            self._loadFile()
        else:   # libPath file doesn't exist; only 'n' mode is valid
            if mode == 'e':
                raise FilelibWriterError(
                    f"The library '{libFilePath}' doesn't exist")
            # mode = 'n'
            self._init_newFile()


    
    def addObjsInDir(self, srcObjsPath:str) -> None:
        """Adds the object files contained in the folder
        'srcObjsPaths' to the library."""
        srcObjsPaths = glob.glob(f"{srcObjsPath}/*.lk")
        if not srcObjsPaths:
            raise FilelibWriterError(
                f"The specified src folder {srcObjsPath} does not contain "
                "any .lk object files"
            )
        self.addObjs(srcObjsPaths)


    def addObjs(self, srcObjsPaths:list[str]) -> None:
        """Adds the object files whose paths are contained
        in the list 'srcObjsPaths' to the library."""
        for objPath in srcObjsPaths:
            self.addObj(objPath)


    def addObj(self, objPath:str) -> None:
        """Adds the object file whose path is specified
        by the parameter 'objPath' to the library."""
        ############# Get the obj and its symbols #############
        # Note that we're also inserting only objects containing defined
        # symbols, since an object without def. symbols wouldn't make sense
        # inside a library (it wouldn't resolve any undefined symbol
        # contained in the program where the library is being imported, or
        # in any other object imported from the library itself).
        defSyms = Object.readFromFilename(objPath).getDefSyms()

        if defSyms:
            self._checkForDuplicatedSyms(defSyms, objPath)
            with open(objPath, 'rb') as obj_fp:
                # Replace Windows newlines with UNIX ones for consistency
                objRawData = obj_fp.read().replace(b'\r\n', b'\n')

            self.objEntries.append(
                ObjEntry(
                    self.nextOffset,
                    len(objRawData),
                    objRawData,
                    ' '.join(sym.name for sym in defSyms)
                )
            )
            self.nextOffset += len(objRawData) + len(self.OBJ_SEP)
        else:
            print(
                (
                    f"{objPath} doesn't contain any defined symbols "
                    "and therefore it won't be included in the library"
                ),
                file=sys.stderr
            )


    def deleteObj(self, idx:int) -> None:
        """Deletes the object specified by the parameter index 'idx',
        where 1 <= idx <= numObjs.
        
        'idx' basically specifies the index of the
        object in the symbol table."""
        numObjs = len(self.objEntries)
        if not (1 <= idx <= numObjs):
            raise FilelibWriterError(
                f"idx ({idx}) is outside the range [1, {numObjs}]"
            )

        idx -= 1    # convert to range [0, numObjs-1] for indexing
        offsetAdjustment = self.objEntries[idx].size + len(self.OBJ_SEP)

        # Remove symbols defined by the object to delete
        symsToRemove = self.objEntries[idx].symbols.split()
        for sym in symsToRemove:
            del self.defSymsObjs[sym]

        # Delete the object entry
        del self.objEntries[idx]

        # Adjust offsets of all the objects following the deleted one,
        # as well as the 'nextOffset' member var
        for objEntry in self.objEntries[idx:]:
            objEntry.offset -= offsetAdjustment
        self.nextOffset -= offsetAdjustment


    def saveToFile(self) -> None:
        """Saves the created/updated library in the file
        path specified by the member var 'libFilePath'."""
        symTblOffset = self.nextOffset

        ############# Build the library header ############# 
        libHdr = (
            f"{self.MAGICID} "
            f"{len(self.objEntries):04X} "
            f"{symTblOffset:06X}\n"
        ).encode()
        if len(libHdr) != self.LIBHDR_LEN:
            raise FilelibWriterError(
                f"Library header is {len(libHdr)} bytes "
                f"instead of {self.LIBHDR_LEN}:\n"
                f"{libHdr.decode()}"
            )

        ############# Write the library file ############# 
        with open(self.libFilePath, 'wb') as lib_fp:
            lib_fp.write(libHdr)    # Write the header

            # Write the objects' raw data
            for objEntry in self.objEntries:
                lib_fp.write(objEntry.data)
                lib_fp.write(self.OBJ_SEP)

            # Write the symbol table
            for objEntry in self.objEntries:
                symTblLine = (
                    f"{objEntry.offset:06X} "
                    f"{objEntry.size:06X} "
                    f"{objEntry.symbols}\n"
                ).encode()
                lib_fp.write(symTblLine)
    

    def _checkForDuplicatedSyms(
        self,
        currSyms:list[Symbol],
        currObjFileName: str,
    ) -> None:
        """Helper method that makes sure none of the symbols in the
        'currSyms' list from the currently examined object 'currObjFileName'
        have been previously encountered."""
        for sym in currSyms:
            olderSymDefinerObjName = self.defSymsObjs.get(sym.name)
            if olderSymDefinerObjName is not None:
                raise FilelibWriterError(
                    f"The symbol '{sym.name}' is defined more than once\n"
                    f"\tFirst object: {olderSymDefinerObjName}\n"
                    f"\tSecond object: {currObjFileName}\n"
                )
            else:   # Insert the symbol in the dict
                self.defSymsObjs[sym.name] = currObjFileName


    def _init_newFile(self) -> None:
        """Helper method for __init__, used to initialize the
        object's members for the subsequent creation of a new lib file
        when mode = 'n' (new)."""
        self.objEntries = list()
        self.defSymsObjs = dict()
        self.nextOffset = self.LIBHDR_LEN
    
    def _loadFile(self) -> None:
        """Helper method for __init__, used to load an
        existing file when mode = 'e' (edit)."""
        with open(self.libFilePath, 'rb') as lib_fp:
            hdrFields = lib_fp.readline().decode().split()
            if len(hdrFields) != 3:
                raise FilelibWriterError(
                    "The library's 1st line must have 3 fields, "
                    f"got {len(hdrFields)}"
                )

            if hdrFields[0] != self.MAGICID:
                raise FilelibWriterError(
                    "The library's 1st line must start with the "
                    f"magic id '{self.MAGICID}', got '{hdrFields[0]}'"
                )

            numObjs = self._read_hex(hdrFields[1], 'numObjs')
            symTblOffset = self._read_hex(hdrFields[2], 'symTblOffset')

            # Read symbol table.
            # NOTE: to keep the code compact, we go under the assumption
            # that an already created lib doesn't contain any defined symbols
            # being present more than once (which should be the case, if the
            # lib is created/edited with the scripts in this folder).
            self.defSymsObjs = dict()
            self.objEntries = list()

            lib_fp.seek(symTblOffset)
            for i in range(1, numObjs + 1):
                objOff, rawObjSize, *objDefSyms = \
                    lib_fp.readline().decode().split()

                # convert objOff and rawObjSize from str to int
                objOff = self._read_hex(objOff, f'objOff (obj #{i})')
                rawObjSize = self._read_hex(
                    rawObjSize, f'rawObjSize (obj #{i})'
                )
                # Read the current object's defined symbols
                for sym in objDefSyms:
                    self.defSymsObjs[sym] = f"Lib obj #{i} (offset 0x{objOff:X})"

                # Read the current object's raw data
                nextSymLineOffset = lib_fp.tell()
                lib_fp.seek(objOff)
                self.objEntries.append(
                    ObjEntry(
                        objOff,
                        rawObjSize,
                        lib_fp.read(rawObjSize),
                        ' '.join(sym for sym in objDefSyms))
                )
                lib_fp.seek(nextSymLineOffset)

            self.nextOffset = \
                self.objEntries[-1].offset + \
                self.objEntries[-1].size + \
                len(self.OBJ_SEP)
            

    @staticmethod
    def _read_hex(
        value:str,
        fieldName:str
    ) -> int:
        try:
            int_value = int(value, 16)
        except ValueError:
            raise FilelibWriterError(
                f"Value '{value}' for field '{fieldName}' "
                "isn't a valid hex value"
            ) from ValueError

        return int_value