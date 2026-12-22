from __future__ import annotations

from dataclasses import dataclass, field
from typing import Self, Literal
from enum import Enum

from .segment import Segment
from .gotseg import GotSeg
from .symbol import Symbol

from .obj_exceptions import RelocationError
from ..linker.linker_exceptions import LinkerError


class RelocationType(Enum):
    """
    Target-specific relocation type.

    Segment-based relocations:
        - 'A4':  Absolute reference; writes 4 bytes.
        - 'R4':  Relative reference; writes 4 bytes.

    Symbol-based relocations:
        - 'AS4': Absolute reference; writes 4 bytes.
        - 'RS4': Relative reference; writes 4 bytes.
        - 'U2':  Upper 16 bits of a symbol value; writes 2 bytes.
        - 'L2':  Lower 16 bits of a symbol value; writes 2 bytes.
    
    GOT-based relocations (for position-independent code):
        - 'GA4': At location loc, store the distance to the GOT.
          The ref field is meaningless;
        - 'GP4': Put a pointer to symbol ref in the GOT; at location loc, store
          the GOT-relative offset of that pointer;
        - 'GR4': Location loc (the addend) contains an offset relative to the
          start of segment ref; replace loc with the GOT-relative offset of the
          address (refSegAddr - gotAddr + addend);
        - 'ER4': Location loc contains an address relative to the beginning
          of the executable (start address of the first segment).
          The ref field is ignored.

    U2 and L2 use only the value resolved from the symbol and ignore
    any addend already present at the relocation site. The addend is
    therefore treated as zero.
    Supporting addends would require a PAIR relocation following
    the corresponding U2 relocation, as described in Linkers and
    Loaders, chapter 7, page 158. However, that relocation type is not
    part of chapter 7's project specifications, so addends are
    not supported.
    """
    AbsSeg4  = 'A4'
    RelSeg4  = 'R4'
    AbsSym4  = 'AS4'
    RelSym4  = 'RS4'
    Upper16  = 'U2'
    Lower16  = 'L2'
    GotAddr4 = 'GA4'
    GotPtr4  = 'GP4'
    GotRel4  = 'GR4'
    ExeRel4  = 'ER4'


@dataclass(slots=True)
class Relocation:
    loc:            int         # The item offset within segNum to relocate

    # The ID of the segment containing the item to relocate
    segNum:         int

    # The segment containing the item to relocate
    segObj:         Segment

    # The ID of the referenced symbol/segment containing the value
    # to use for relocation in the address specified by segNum:loc
    ref:            int

    # The referenced object, which can be either a segment or a symbol
    objRef:         Segment | Symbol

    # The relocation type; for more info,
    # see RelocationType's class description.
    type:           RelocationType

    # All the fields beyond the 4th (if any) go here
    extra_fields:   list[str] = field(default_factory=list) 


    @classmethod
    def from_line(
        cls,
        line:str,
        objFileName:str,
        lineNum:int,
        segs: list[Segment],
        syms: list[Symbol]
        ) -> Self:
        """Returns a Relocation instance from a line
        read from an object file."""
        NUM_FIELDS_PER_LINE = 4

        fields = line.split()
        if len(fields) < NUM_FIELDS_PER_LINE:
            raise RelocationError(
                objFileName,
                lineNum,
                f"There are less than {NUM_FIELDS_PER_LINE} fields in the line {line}"
            )

        loc = cls._read_hex(
            fields[0], "loc", objFileName, lineNum
        )

        segNum = cls._read_hex(
            fields[1], "segNum", objFileName, lineNum
        )

        ref = cls._read_hex(
            fields[2], "ref", objFileName, lineNum
        )

        try:
            type = RelocationType(fields[3])
        except ValueError as exc:
            raise RelocationError(
                objFileName,
                lineNum,
                f"'{fields[3]}' isn't a supported relocation type"
            ) from exc

        extra_fields = fields[4:]

        if not 1 <= segNum <= len(segs):
            raise RelocationError(
                objFileName,
                lineNum,
                (
                    f"segNum field ({segNum}) "
                    "must be between 1 and the number of segments "
                    f"in the module ({len(segs)})"
                )
            )
        segObj = segs[segNum-1]

        if not segObj.is_present():
            raise RelocationError(
                objFileName,
                lineNum,
                (
                    f"Can't apply relocations to segment {segObj.name} "
                    "since it's not present (i.e. it has no defined data)"
                )
            )

        if type == RelocationType.ExeRel4:
            # See Chapter 8's README.md for details
            objStartAddr = min(seg.startAddr for seg in segs)
            locStartOffset = objStartAddr + loc - segObj.startAddr
        else:
            locStartOffset = loc

        locEndOffset = (
            locStartOffset + 2 if type in {
                RelocationType.Upper16,
                RelocationType.Lower16
            }
            else locStartOffset + 4
        )

        if type != RelocationType.GotAddr4 and locEndOffset > segObj.length:
            raise RelocationError(
                objFileName,
                lineNum,
                (
                    f"Relocation '{type.value}' for segment {segObj.name} "
                    "is out of bounds:\n"
                    f"\tStart:        0x{locStartOffset:08X}\n"
                    f"\tEnd:          0x{locEndOffset:08X}\n"
                    f"\tSegment size: 0x{segObj.length:08X}"
                )
            )

        objRef = cls._refToObj(
            ref,
            type,
            segs,
            syms,
            objFileName,
            lineNum
        )

        return cls(loc, segNum, segObj, ref, objRef, type, extra_fields)


    def is_GP4(self) -> bool:
        return self.type == RelocationType.GotPtr4

    def is_ER4(self) -> bool:
        return self.type == RelocationType.ExeRel4

    def is_PIC(self) -> bool:
        return self.type in {
            RelocationType.GotAddr4,
            RelocationType.GotPtr4,
            RelocationType.GotRel4
        }

    def is_importedReloc(self) -> bool:
        """Returns True if the relocation references an undefined symbol 
        that must be imported from a dynamic shared library (chapter 10), 
        False otherwise."""
        return (
            isinstance(self.objRef, Symbol) and
            self.objRef.is_undefined()
        )


    def getRefName(self) -> str:
        """Returns the name of the referred segment or symbol."""
        return self.objRef.name


    def apply(
        self,
        definedSymsTable:   dict[str, Symbol],
        got:                GotSeg,
        exeRelocs:          set[Relocation],
        objStartAddr:       int,
        byteorder:          Literal['big', 'little'],
        is_PIC:             bool,
        objLogicalAddr:     int|None = None # Used for ER4 by RT binder (ch. 10)
        
    ) -> None:
        """Apply the relocation described by this instance."""

        def addExeRelocEntry(globalAddr: int, tgtSeg: Segment) -> None:
            """Helper method for apply(), used to create ER4 relocations for
            A4, AS4 and GP4 relocation types."""
            # Note that the fields 'ref' and 'objRef' are just placeholders;
            # though, it's best to set 'ref' = 1, so that
            # when the Object is loaded from file, there are no complaints
            # about the reference segment not being present.
            exeRelocs.add(
                Relocation(
                    globalAddr - objStartAddr,
                    tgtSeg.num, # updated by Linker._adjust_er4Relocs()
                    tgtSeg,
                    1,
                    self.objRef,
                    RelocationType.ExeRel4
                )
            )

        # Stuff related to the item to patch/relocate
        relocSegData    = self.segObj.data
        relocOffset    = (
            objStartAddr + self.loc - self.segObj.globalAddr
            if self.type == RelocationType.ExeRel4
            else self.loc
        )
        relocGlobalAddr = self.segObj.globalAddr + relocOffset

        if self.type in {RelocationType.Upper16, RelocationType.Lower16}:
            if is_PIC:
                raise LinkerError(
                    "16-bit relocations aren't supported in PIC mode"
                )

            relocSize = 2
            relocBytesRange = slice(relocOffset, relocOffset + relocSize)

            # As we said in RelocationType's description, there is
            # no addend for Upper16 (U2) and Lower16 (L2)
            addend = 0
        else:
            relocSize = 4
            relocBytesRange = slice(relocOffset, relocOffset + relocSize)

            # Ignore addend for GA4 and GP4 entries as well
            addend = (
                0 if self.type in {
                    RelocationType.GotAddr4,
                    RelocationType.GotPtr4
                }
                else
                    int.from_bytes(
                    relocSegData[relocBytesRange],
                    byteorder,
                    signed=True
                    )
            )

        # ER4 doesn't contain any ref. Symbol nor Segment, so it must
        # be treated separately
        if self.type == RelocationType.ExeRel4:
            isRelocValid = True
            # Pointless initializations to make Pylance happy
            segRef = self.segObj
            refSymName = "dummy"
            refType = "dummy"
            refGlobalAddr = 0

        elif isinstance(self.objRef, Symbol):
            symRef = definedSymsTable.get(self.getRefName())

            if symRef is None:
                # The symbol is undefined and must be resolved by
                # a dynamic shared library at load time (chapter 10).
                refSymName = self.objRef.name
                match self.type:
                    case RelocationType.GotPtr4:
                        # GP4 relocations must still be applied, since the
                        # generated code must know how to access the GOT entry.
                        # In other words, the .text segment is fully resolved at
                        # link time, while the GOT entry associated with the
                        # imported routine or data item will be resolved later
                        # by the runtime binder.
                        #
                        # To achieve this, the linker converts the applied GP4
                        # entry to an AS4 relocation entry that refers to the
                        # imported symbol and associates it to the corresponding
                        # GOT slot, left to be applied by the runtime binder
                        # (see Linker._adjust_importRelocs()).
                        relocValue = got.getSymEntryOffset(refSymName)
                        # Relocate the entry
                        relocSegData[relocBytesRange] = relocValue.to_bytes(
                            relocSize,
                            byteorder,
                            signed=False
                        )

                    # List of relocations unsupported at load time
                    case (
                        RelocationType.AbsSeg4  |
                        RelocationType.RelSeg4  |
                        RelocationType.GotAddr4 |
                        RelocationType.GotRel4  |
                        RelocationType.Upper16  |
                        RelocationType.Lower16
                    ):
                        raise LinkerError(
                            f"Relocation '{self.type.value}' is associated to "
                            f"the undefined symbol '{refSymName}', and its "
                            "application isn't supported at load time "
                        )

                    # AS4 and RS4 relocations can be left as they are; they
                    # will be adjusted in Linker._adjust_importRelocs().
                return

            segRef = symRef.getSegRef()
            refType = "symbol"
            refSymName = symRef.name
            refGlobalAddr = symRef.getAbsoluteAddr()
            isRelocValid = symRef.validateAddr(refGlobalAddr + addend)
        else:   # objRef is a Segment instance
            segRef = self.objRef
            refType = "segment"
            refSymName = "None (segment-based relocation)"

            refGlobalAddr = segRef.globalAddr
            isRelocValid = segRef.validateAddr(refGlobalAddr + addend)

        if not isRelocValid:
            tgtSegName = f"{self.segObj.objFileName} :: {self.segObj.name}"
            refSegName = (
                f"{segRef.objFileName} :: {segRef.name}"
                if segRef is not None
                else "None (absolute symbol)" # Useless, but makes Pylance happy
            )

            raise LinkerError(
                f"Relocation applied to segment:\n{tgtSegName}\n"
                f"and referring to segment:\n{refSegName}\n"
                "is not valid / out of bounds:\n"
                f"\tReferred symbol: {refSymName}\n"
                f"\tOffset of relocation's target: {relocOffset:#X}\n"
                f"\tGlobal address of ref. {refType}: {refGlobalAddr:#X}\n"
                f"\tAddend: {addend:#X}\n"
            )

        match self.type:
            # Absolute reference
            case (
                RelocationType.AbsSeg4 |
                RelocationType.AbsSym4
            ):
                relocValue = refGlobalAddr
                isSigned = False

                if is_PIC:
                    assert(segRef is not None) # To make Pylance happy
                    addExeRelocEntry(relocGlobalAddr, segRef)

            # Relative reference
            case (
                RelocationType.RelSeg4 |
                RelocationType.RelSym4
            ):
                relocValue = refGlobalAddr - (relocGlobalAddr + relocSize)
                isSigned = True

            case RelocationType.Upper16:
                relocValue = refGlobalAddr >> 16
                isSigned = False

            case RelocationType.Lower16:
                relocValue = refGlobalAddr & 0xFFFF
                isSigned = False

            case RelocationType.GotAddr4:
                relocValue = got.globalAddr - (relocGlobalAddr + relocSize)
                isSigned = True

            case RelocationType.GotPtr4:
                relocValue = got.getSymEntryOffset(refSymName)
                addExeRelocEntry(got.getSymEntryGlobalAddr(refSymName), got)
                isSigned = False

            case RelocationType.GotRel4:
                relocValue = refGlobalAddr - got.globalAddr
                isSigned = True

            case RelocationType.ExeRel4:
                if objLogicalAddr is None:
                    raise LinkerError(
                        f"Object '{self.segObj.objFileName}' contains an "
                        "ER4 relocation, which can only be applied by the "
                        "runtime binder"
                    )
                # See Chapter 8's README.md for details
                relocValue = objStartAddr - objLogicalAddr
                isSigned = False

        relocValue += addend

        # Relocate the entry
        relocSegData[relocBytesRange] = relocValue.to_bytes(
            relocSize,
            byteorder,
            signed=isSigned
        )


    def segrefToSymWrapperRef(
        self,
        symInternalAddr:int,
        wrapperSym: Symbol,
        byteorder:Literal['big', 'little']
    ) -> None:
        """Part of Project 8.1 (routine wrapping, -w switch).
        
        If the relocation refers to a segment, check if the
        internal address matches with the address of the symbol
        representing the routine to wrap; if it does, make the relocation
        refer to the routine wrapper."""
        if not isinstance(self.objRef, Segment):
            # Nothing to do if the relocation doesn't refer to a segment
            return  

        # Segment data containing the relocation field, as well as
        # the relocation field's range within the data
        relocSegData    = self.segObj.data
        relocOffset     = self.loc 
        relocSize       = 4
        relocBytesRange = slice(relocOffset, relocOffset + relocSize)

        # Extract the addend and calculate the internal address
        # targeted by the relocation
        addend = int.from_bytes(
            relocSegData[relocBytesRange],
            byteorder,
            signed=True
        )
        internalAddr = self.objRef.startAddr + addend

        if internalAddr == symInternalAddr:
            # Set the addend to 0
            relocSegData[relocBytesRange] = bytes(relocSize)
            # Convert the relocation from segment-based to symbol-based
            if self.type == RelocationType.AbsSeg4:
                self.type = RelocationType.AbsSym4
            else: # Relocation type is RelSeg4, convert to RelSym4
                self.type = RelocationType.RelSym4
            # Make the relocation refer to the wrapper function
            self.ref = wrapperSym.num
            self.objRef = wrapperSym


    def __str__(self) -> str:
        extras_str = ' '.join(s for s in self.extra_fields)
        
        return (
            f"{self.loc:>8X} {self.segNum:>8X} {self.ref:>8X} "
            f"{self.type.value:>5} {extras_str:>10}"
        )

    def __eq__(self, other:object) -> bool:
        if not isinstance(other, Relocation):
            raise NotImplemented
        return \
            (self.loc, self.segNum, self.ref, self.type) == \
            (other.loc, other.segNum, other.ref, other.type)

    def __hash__(self) -> int:
        return hash((self.loc, self.segNum, self.ref, self.type))


    @staticmethod
    def get_relDefs_hdr() -> str:
        return (
            f"{'loc':>8} {'segNum':>8} {'ref':>8} "
            f"{'type':>5} {'extras':>10}"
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
        except ValueError as exc:
            raise RelocationError(
                objFileName,
                lineNum,
                f"{fieldName}: '{value}' isn't a valid hex value"
            ) from exc

        return int_value


    @staticmethod
    def _refToObj(
        ref:        int,
        type:       RelocationType,
        segs:       list[Segment],
        syms:       list[Symbol],
        objFileName:str,
        lineNum:    int
    ) -> Segment | Symbol:
        """Helper method that uses the 'ref' field to obtain the
        corresponding Segment or Symbol instance, depending on the
        relocation type.
        """
        match type:
            case (
                RelocationType.AbsSeg4 |
                RelocationType.RelSeg4 |
                RelocationType.GotRel4 |
                # No segment is actually referred to by GotAddr4 nor ExeReloc4,
                # but since we must associate them with something we'll give
                # them the first segment defined in the object file by putting
                # a '1' in their 'ref' field.
                RelocationType.GotAddr4 |
                RelocationType.ExeRel4
            ):
                if not 1 <= ref <= len(segs):
                    raise RelocationError(
                        objFileName,
                        lineNum,
                        (
                            f"'ref' field ({ref}) must be between 1 and the number "
                            f"of segments in the module ({len(segs)})"
                        )
                    )
                objRef = segs[ref-1]

            case (
                RelocationType.AbsSym4 |
                RelocationType.RelSym4 |
                RelocationType.Upper16 |
                RelocationType.Lower16 |
                RelocationType.GotPtr4
            ):
                if not 1 <= ref <= len(syms):
                    raise RelocationError(
                        objFileName,
                        lineNum,
                        (
                            f"'ref' field ({ref}) must be between 1 and the number "
                            f"of symbols in the module ({len(syms)})"
                        )
                    )
                objRef = syms[ref-1]

        return objRef