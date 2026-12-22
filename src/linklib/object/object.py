import copy

from collections import namedtuple
from itertools import islice
from typing import Self, TextIO
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from enum import Enum

from .segment import Segment
from .symbol import Symbol
from .relocation import Relocation

from .obj_exceptions import ObjectError

class ObjType(Enum):
    DefaultObj      = "LINK"
    DynSharedLib    = "LINKLIB" # Dynamic shared library (chapter 10)

@dataclass(slots=True)
class Object:
    segs:  list[Segment]            = field(default_factory=list)
    syms:  list[Symbol]             = field(default_factory=list)
    rels:  list[Relocation]         = field(default_factory=list)
    objFileName: str                = ""
    objType: ObjType                = ObjType("LINK")
    dynLibDependencies: list[str]   = field(default_factory=list)


    @classmethod
    def readFromFilename(cls, objFileName:str) -> Self:
        """Factory method that instantiates an Object from a file path."""
        filePathObj = Path(objFileName)
        if not filePathObj.is_file():
            raise ObjectError(
                objFileName,
                0,
                "The specified file doesn't exist"
            )

        with open(objFileName, "r") as in_fp:
            return cls.readFromFile(in_fp, objFileName)


    @classmethod
    def readFromFile(cls, in_fp:TextIO, objFileName:str) -> Self:
        """Factory method that instantiates an Object from a file object."""

        LineInfo = namedtuple("LineInfo", ["lineNum", "line"])

        # Read all lines from file.
        # Strip leading and trailing whitespace from all lines.
        # Also, remove empty lines, comment lines, and comments
        # appearing at the end of a line
        lines = tuple(
            LineInfo(
                linenum,
                line_stripped.partition('#')[0].rstrip()
            )
            for linenum, line in enumerate(in_fp, start=1)
            if (line_stripped := line.strip()) and
            not line_stripped.startswith("#")
        )

        if not lines:
            raise ObjectError(
                objFileName,
                0,
                (
                    f"Object file '{objFileName}' is empty "
                    "(after discarding blank lines and comments)"
                )
            )

        firstLineFields = lines[0].line.split()
        try:
            objType = ObjType(firstLineFields[0])
        except ValueError as exc:
            raise ObjectError(
                objFileName,
                lines[0].lineNum,
                "Wrong magic ID (expected 'LINK' or 'LINKLIB, "
                f"got '{firstLineFields[0]}')"
            ) from exc

        dynLibDeps = firstLineFields[1:]

        try:
            nsegs_str, nsyms_str, nrels_str = lines[1].line.split()
        except ValueError as exc:
            raise ObjectError(
                objFileName,
                lines[1].lineNum,
                (
                    f"Error in reading the number of segments, "
                    f"symbols and relocations:\n{exc}"
                )
            ) from exc
        except IndexError as exc:
            raise ObjectError(
                objFileName,
                lines[-1].lineNum,
                "The file has only the magic ID line and nothing else"
            ) from exc
        nsegs = cls._read_hex(
            nsegs_str, 'nsegs', objFileName, lines[1].lineNum
        )
        nsyms = cls._read_hex(
            nsyms_str, 'nsyms', objFileName, lines[1].lineNum
        )
        nrels = cls._read_hex(
            nrels_str, 'nrels', objFileName, lines[1].lineNum
        )

        it = iter(lines[2:])
        # Convert all iterators to tuples since we must retrieve
        # the file's line number of the last line in case
        # there's any mismatch between the number of elements
        # reported in the header and the number of elements
        # actually read
        seg_lines =  tuple(islice(it, nsegs))
        sym_lines =  tuple(islice(it, nsyms))
        rel_lines =  tuple(islice(it, nrels))
        data_lines = tuple(it)  # remaining elements until the end

        if len(seg_lines) != nsegs:
            # Prevent a crash in case len(seg_lines) == 0, resulting in
            # 'seg_lines[-1].lineNum' raising IndexError)
            lineNum = (
                seg_lines[-1].lineNum if seg_lines
                else lines[-1].lineNum  # len(seg_lines) == 0 -> reached EOF
            )
            raise ObjectError(
                objFileName,
                lineNum,
                (
                    "Mismatch in number of segments "
                    f"(reported: {nsegs}, read: {len(seg_lines)})"
                )
            )

        if len(sym_lines) != nsyms:
            # Prevent a crash in case len(sym_lines) == 0, resulting in
            # 'sym_lines[-1].lineNum' raising IndexError)
            lineNum = (
                sym_lines[-1].lineNum if sym_lines
                else lines[-1].lineNum  # len(sym_lines) == 0 -> reached EOF
            )
            raise ObjectError(
                objFileName,
                lineNum,
                (
                    "Mismatch in number of symbols "
                    f"(reported: {nsyms}, read: {len(sym_lines)})"
                )
            )

        if len(rel_lines) != nrels:
            # Prevent a crash in case len(rel_lines) == 0, resulting in
            # 'rel_lines[-1].lineNum' raising IndexError)
            lineNum = (
                rel_lines[-1].lineNum if rel_lines
                else lines[-1].lineNum  # len(rel_lines) == 0 -> reached EOF
            )
            raise ObjectError(
                objFileName,
                lineNum,
                (
                    "Mismatch in number of relocations "
                    f"(reported: {nrels}, read: {len(rel_lines)})"
                )
            )


        segs = [
            Segment.from_line(
                line.line, segNum,
                objFileName, line.lineNum
            )
            for segNum, line in enumerate(seg_lines, start=1)
        ]

        syms = [
            Symbol.from_line(
                line.line, symNum, objFileName,
                line.lineNum, segs
            )
            for symNum, line in enumerate(sym_lines, start=1)
        ]

        rels = [
            Relocation.from_line(
                line.line, objFileName,
                line.lineNum, segs, syms
            )
            for line in rel_lines
        ]

        # Read segment data.
        # Exclude segments with no data associated (i.e., .bss)
        #
        # Convert both iterators to tuples since we must make sure
        # that they both contain the same number of items
        # (can't use len() on iterators)
        present_segs = tuple(seg for seg in segs if seg.is_present())
        # data_lines = tuple(data_lines)    # already done above
        if len(present_segs) != len(data_lines):
            raise ObjectError(
                objFileName,
                lines[-1].lineNum,
                (
                    "The number of data lines doesn't match the number "
                    "of present segments"
                )
            )
        for seg, data_line in zip(present_segs, data_lines):
            seg.read_data(data_line.line, objFileName, data_line.lineNum)

        return cls(segs, syms, rels, objFileName, objType, dynLibDeps)


    def __str__(self) -> str:
        title = '\n'.join((
            80 * '=',
            f"Info for object file '{self.objFileName}':",
            80 * '-',
            '\n'
        ))

        objType = f"Object type: {self.objType.name}"
        dynLibDeps = ' '.join((
            "Dependency shared libraries:",
            *self.dynLibDependencies
        ))

        numSegs = f"Number of segments: {len(self.segs)}"
        numSyms = f"Number of symbols: {len(self.syms)}"
        numRels = f"Number of relocations: {len(self.rels)}"

        seg_title = '\n'.join((
            '\n',
            80 * '-',
            'Segment headers'
        ))
        segs_str = '\n'.join(str(seg) for seg in self.segs)

        sym_title = '\n'.join((
            '\n',
            80 * '-',
            'Symbols'
        ))
        syms_str = '\n'.join(str(sym) for sym in self.syms)

        rel_title = '\n'.join((
            '\n',
            80 * '-',
            'Relocations'
        ))
        rels_str = '\n'.join(str(rel) for rel in self.rels)


        data_title = '\n'.join((
            '\n',
            80 * '-',
            "Segments' data"
        ))
        data_sep = ''.join(('\n\n', 80 * '-', '\n\n'))

        data_str = data_sep.join(seg.get_data_hexView() for seg in self.segs)

        return '\n'.join((
            title,

            objType,
            dynLibDeps,

            numSegs,
            numSyms,
            numRels,

            seg_title,
            Segment.get_segDefs_hdr(),
            segs_str,

            sym_title,
            Symbol.get_symDefs_hdr(),
            syms_str,

            rel_title,
            Relocation.get_relDefs_hdr(),
            rels_str,

            data_title,
            data_str
        ))
    def getDefSyms(self) -> list[Symbol]:
        """Returns a list of the defined symbols."""
        return [sym for sym in self.syms if sym.is_defined()]

    def getLogicalStartAddr(self) -> int:
        """Return the object's logical start address."""
        return min(seg.startAddr for seg in self.segs)

    def getGlobalStartAddr(self) -> int:
        """Return the object's global start address."""
        return min(seg.globalAddr for seg in self.segs)

    def getLogicalAddrRange(self) -> tuple[int, int]:
        """Return the segments' bounding half-open logical
        address range as [start, end).

        The start address is included; the end address is excluded.
        Gaps between segments (e.g. padding) are included in this
        bounding range.
        """
        startAddr = self.getLogicalStartAddr()
        endAddr = max(seg.startAddr + seg.length for seg in self.segs)
        return (startAddr, endAddr)


    def getGlobalAddrRange(self) -> tuple[int, int]:
        """Return the segments' bounding half-open global
        address range as [start, end).

        The start address is included; the end address is excluded.
        Gaps between segments (e.g. padding) are included in this
        bounding range.
        """
        startAddr = self.getGlobalStartAddr()
        endAddr = max(seg.globalAddr + seg.length for seg in self.segs)
        return (startAddr, endAddr)


    def getSegContainingAddr(self, addr:int) -> Segment | None:
        """Returns the segment containing the specified address in its
        global address range.
        
        Returns None if no such segment is found."""
        for seg in self.segs:
            segStartAddr = seg.globalAddr
            segEndAddr = segStartAddr + seg.length
            if segStartAddr <= addr < segEndAddr:
                return seg
        return None


    def writeToFile(self, out_fp:TextIO) -> None:
        print("# Magic ID and dependency shared libraries", file=out_fp)
        print(
            ' '.join((
                self.objType.value,
                *self.dynLibDependencies
            )),
            file=out_fp,
            end="\n\n"
        )

        print("# nsegs, nsyms, nrels", file=out_fp)
        print(
            f"{len(self.segs):X} "
            f"{len(self.syms):X} "
            f"{len(self.rels):X}\n",
            file=out_fp
        )

        print(
            "# Segment definitions\n"
            "# (Format: name startAddr name flags)",
            file=out_fp
        )
        for seg in self.segs:
            print(seg.get_obj_line(), file=out_fp)

        print(
            "\n# Symbols\n"
            "# (Format: name value segNum type)",
            file=out_fp
        )
        for sym in self.syms:
            print(
                sym.get_obj_line(),
                file=out_fp)

        print(
            "\n# Relocations\n"
            "# (Format: loc segNum ref type)",
            file=out_fp
        )
        for rel in self.rels:
            print(rel, file=out_fp)

        # print data lines to file
        for seg in self.segs:
            if seg.is_present():
                print(f"\n# Data for segment {seg.name}", file=out_fp)
                print(seg.get_data_str(), file=out_fp)
            else:
                print(f"\n# No data for segment {seg.name}", file=out_fp)


    def save_file(self, dest_fileName:str) -> None:
        with open(dest_fileName, 'w', encoding='utf-8', newline='\n') as out_fp:
            self.writeToFile(out_fp)


    def relocate(self, newAddr:int) -> None:
        """Relocate the object's segments to start at the specified address.
        
        Part of Project 10.2 (runtime binder)."""

        addrDiff = newAddr - self.getLogicalStartAddr()

        for seg in self.segs:
            seg.globalAddr = seg.startAddr + addrDiff

        # Adjust absolute symbols' values
        # (This is a bit tricky since absolute symbols do not necessarily
        # refer to segments from this object, and absolute symbols aren't even
        # used for the Project 10.2 .lk example files anyway, so I'm commenting
        # it out all things considered)
        #
        #for sym in self.syms:
        #    if sym.is_absolute():
        #        sym.value += addrDiff


    def wrap_routine(
        self,
        symNamesToWrap:set[str],
        byteorder:Literal['big', 'little']
    ) -> Self:
        """Part of Project 8.1 (routine wrapping, -w switch).
        
        If the object contains a defined symbol with a name contained in
        'symNamesToWrap', the existing symbol is changed to
        an undefined symbol named f'wrap_{symName}' (so that any internal
        relocations referencing it now refer to the wrapper routine) and a copy
        of the defined symbol renamed as f'real_{symName}' is added
        (so that the wrapper f'wrap_{symName}' can reference it).

        Also (if the object contains a defined symbol), any segment-based
        relocations referring to 'symName' are converted to symbol-based
        relocations referring to f'wrap_{symName}'.
        
        Any undefined symbol named 'symName' is simply renamed to
        f'wrap_{symName}'."""

        defSymsList = []

        for sym in self.syms:
            if sym.name in symNamesToWrap:
                if sym.is_defined():
                    defSymCopy = copy.copy(sym)
                    defSymCopy.name = f"real_{defSymCopy.name}"
                    defSymCopy.num = len(self.syms) + 1
                    defSymsList.append(defSymCopy)

                    sym.name = f"wrap_{sym.name}"
                    sym.make_undefined()

                    symInternalAddr = defSymCopy.getInternalAddr()
                    for reloc in self.rels:
                        # If a segment-based relocation targets the routine's
                        # address, make it refer to the wrapper instead.
                        reloc.segrefToSymWrapperRef(
                            symInternalAddr,
                            sym,
                            byteorder
                        )
                else:
                    # Symbol is undefined / common block
                    sym.name = f"wrap_{sym.name}"

        # Add the list of defined symbols renamed to f'real_{symName}' (if any)
        self.syms.extend(defSymsList)

        # This allows the method to be called inside list comprehensions
        return self
            
            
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
            raise ObjectError(
                objFileName,
                lineNum,
                f"{fieldName}: '{value}' isn't a valid hex value"
            ) from exc

        return int_value