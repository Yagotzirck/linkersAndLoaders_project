from typing import Self
from dataclasses import dataclass, field

from .segment import Segment
from .obj_exceptions import SymbolError
from ..linker.linker_exceptions import LinkerError

@dataclass(slots=True)
class Symbol:
    num:            int         # Symbol ID number, starting from 1
    name:           str         # Symbol name
    value:          int     = 0 # Symbol's value (address or cmnBlk size)

    # The segment ID, relative to which the symbol is defined
    # (0 if the symbol is absolute or undefined)
    segNum:         int     = 0

    # The segment referenced by the symbol
    # (None if the symbol is absolute or undefined)
    segRef:         Segment | None  = None

    # type is a string of letters that includes:
    # 'D': defined
    # 'U': undefined
    type:           str     = 'U'

    # All the fields beyond the 4th (if any) go here
    extra_fields:   list[str] = field(default_factory=list)

    # The object file from which the symbol was read
    objFileName:    str = "No object"


    @classmethod
    def from_line(
        cls,
        line:str,
        symNum:int,
        objFileName:str,
        lineNum:int,
        segs:list[Segment]
    ) -> Self:
        """Returns a Symbol instance from a line read from an object file."""
        NUM_FIELDS_PER_LINE = 4

        fields = line.split()
        if len(fields) < NUM_FIELDS_PER_LINE:
            raise SymbolError(
                objFileName,
                lineNum,
                f"There are less than {NUM_FIELDS_PER_LINE} fields in the line {line}"
            )

        num = symNum
        name = fields[0]

        value = cls._read_hex(
            fields[1], "value", objFileName, lineNum
        )

        segNum = cls._read_hex(
            fields[2], "segNum", objFileName, lineNum
        )
        if not 0 <= segNum <= len(segs):
            raise SymbolError(
                objFileName,
                lineNum,
                (
                    f"Symbol '{name}' 's segment number ({segNum}) "
                    "must be between 0 and the number of segments "
                    f"in the module ({len(segs)})"
                )
            )
        segRef = segs[segNum-1] if segNum != 0 else None

        type = fields[3]
        if not any(c in type for c in 'DU'):
            raise SymbolError(
                objFileName,
                lineNum,
                f"Symbol '{name}' must be either defined (D) or undefined (U)"
            )

        if 'D' in type and 'U' in type:
            raise SymbolError(
                objFileName,
                lineNum,
                f"Symbol '{name}' is both defined (D) and undefined (U)"
            )

        extra_fields = fields[4:]

        retObj = cls(
            num, name, value, segNum, segRef,
            type, extra_fields, objFileName
        )

        # If the symbol is defined and segment-relative, make sure its value
        # (offset) is within the bounds of the referred segment
        if retObj.segRef is not None:
            if not (0 <= retObj.value < retObj.segRef.length):
                raise SymbolError(
                    objFileName,
                    lineNum,
                    f"Value for symbol '{name}' in segment "
                    f"'{retObj.segRef.name}' is out of bounds\n"
                    f"\tSymbol value: 0x{retObj.value:08X}\n"
                    f"\tSegment size: 0x{retObj.segRef.length:08X}"
                )
        return retObj



    def get_obj_line(self) -> str:
        """Return the symbol entry line to be saved in the .lk object file."""
        return (
            f"{self.name:<20} {self.value:>8X} "
            f"{self.segNum:>8X} {self.type:>5}"
        )


    def getAbsoluteAddr(self) -> int:
        """Returns the symbol's absolute address, obtained once
        the referred segment has been relocated by the linker.

        If the segment hasn't been relocated yet (i.e. `globalAddr == 0`),
        the segment's nominal/logical address is used as a base instead."""
        if self.is_absolute():
            return self.value

        if self.segRef is None:
            raise LinkerError(
                f"segRef for symbol '{self.name}' "
                f"in object '{self.objFileName}' is None"
            )

        segBaseAddr = (
            self.segRef.globalAddr if self.segRef.globalAddr
            else self.segRef.startAddr
        )

        return segBaseAddr + self.value


    def convertToAbsoluteAddr(self) -> None:
        """Converts the symbol's value from a segment-relative offset
        to an absolute address."""
        self.value = self.getAbsoluteAddr()
        self.segRef = None
        self.segNum = 0


    def validateAddr(self, addr:int) -> bool:
        """Makes sure that the provided address is within the bounds of
        the relocated segment referred by the symbol."""

        # There's no practical way to validate an absolute symbol, so just
        # consider it valid regardless; the employment of absolute symbols
        # is risky for this reason, but also the only way to support
        # references to routines and data in static shared libraries
        # (chapter 9).
        if self.is_absolute():
            return True

        if self.segRef is None:
            raise LinkerError(
                f"segRef for symbol '{self.name}' "
                f"in object {self.objFileName} is None"
            )

        return self.segRef.validateAddr(addr)


    def getSegRef(self) -> Segment | None:
        """Returns the segment referenced by the symbol, or None if the
        symbol is absolute."""
        if self.segRef is None:
            if self.is_absolute():
                return None
            raise LinkerError(
                f"segRef for symbol '{self.name}' "
                f"in object {self.objFileName} is None"
            )
        return self.segRef


    def getSegRefName(self) -> str:
        """Returns the name of the segment referenced by the symbol.

        Raises LinkerError if segRef is None."""
        if self.segRef is None:
            raise LinkerError(
                f"segRef for symbol '{self.name}' "
                f"in object {self.objFileName} is None"
            )
        return self.segRef.name


    def getInternalAddr(self) -> int:
        """Returns the symbol's original address (i.e. using the segment's
        original start address, as specified in the object file it
        comes from)."""
        if self.segRef is None:
            raise LinkerError(
                f"segRef for symbol '{self.name}' "
                f"in object {self.objFileName} is None"
            )
        return self.segRef.startAddr + self.value


    def __str__(self) -> str:
        extras_str = ' '.join(s for s in self.extra_fields)

        try:
            absVal = self.getAbsoluteAddr()
        except LinkerError:
            absVal = 0
        
        return (
            f"{self.name:<20} {self.value:>8X} {absVal:>8X} "
            f"{self.segNum:>8X} {self.type:>5} {extras_str:>10}"
        )

    def make_undefined(self) -> None:
        self.type = self.type.replace('D', 'U')
        self.value = 0

    def is_defined(self) -> bool:
        return 'D' in self.type

    def is_undefined(self) -> bool:
        return 'U' in self.type and self.value == 0

    def is_cmnBlk(self) -> bool:
        """Returns True if the symbol defines a common block variable
        (i.e. 'Undefined' flag and nonzero value indicating the size),
        False otherwise."""
        return 'U' in self.type and self.value != 0

    def is_absolute(self) -> bool:
        """Returns True if the symbol defines an absolute address,
        False otherwise."""
        return (
            self.is_defined() and
            self.segNum == 0
        )


    @staticmethod
    def get_symDefs_hdr() -> str:
        return (
            f"{'name':<20} {'value':>8} {'absVal':>8} "
            f"{'segNum':>8} {'type':>5} {'extras':>10}"
        )


    @staticmethod
    def _read_hex(
        value:str,
        fieldName:str,
        objFileName:str,
        lineNum:int
    ) -> int:
        try:
            int_value = int(value, 16)
        except ValueError:
            raise SymbolError(
                objFileName,
                lineNum,
                f"{fieldName}: '{value}' isn't a valid hex value"
            )

        return int_value