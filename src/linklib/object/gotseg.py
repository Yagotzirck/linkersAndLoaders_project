from __future__ import annotations

from typing import Literal, TYPE_CHECKING

from .segment import Segment
from .symbol import Symbol

from ..linker.linker_exceptions import LinkerError

if TYPE_CHECKING:
    from .relocation import Relocation

class GotSeg(Segment):
    """Class representation of the GOT (Global Offset Table) segment."""
    __slots__ = ('symsOffsets', 'isAllocated')
    symsOffsets:    dict[str, int]
    isAllocated: bool

    GOT_ENTRY_SIZE = 4

    def __init__(self):
        super().__init__(
            667,
            ".got",
            0x0,
            0,
            frozenset("RWP")
        )

        self.symsOffsets = dict()
        self.isAllocated = False


    def manageReloc(self, reloc: Relocation) -> None:
        """If reloc has type GotPtr4, and the referenced symbol has not
        been encountered yet, make room for a pointer
        to the referenced symbol in the GOT and track its assigned offset
        inside the GOT."""
        if reloc.is_GP4() and reloc.getRefName() not in self.symsOffsets:
            self.symsOffsets[reloc.getRefName()] = self.length
            self.length += self.GOT_ENTRY_SIZE

    def allocSegData(self) -> None:
        """Allocate the GOT data segment once all the GotPtr4 relocations
        and their referenced symbols have been scanned."""
        if self.isAllocated:
            raise LinkerError("GOT segment data can be allocated only once")

        self.data = bytearray(self.length)
        self.isAllocated = True

    def setGlobalSymPtrs(
        self,
        definedSymsTable: dict[str, Symbol],
        byteorder:Literal['big', 'little']
    ) -> None:
        """Populate the GOT entries with the global addresses of 
        the symbols referred to by GP4 entries."""
        for symName, symOffset in self.symsOffsets.items():
            # Skip undefined symbols: their associated GOT entries
            # will be set by the runtime binder at load time (chapter 10)
            if symName not in definedSymsTable:
                continue
            symAddr = definedSymsTable[symName].getAbsoluteAddr()

            self.data[symOffset: symOffset + self.GOT_ENTRY_SIZE] = (
                symAddr.to_bytes(
                    self.GOT_ENTRY_SIZE,
                    byteorder
                )
            )


    def getSymEntryOffset(self, symName:str) -> int:
        """Returns the symbol's offset inside the GOT."""
        return self.symsOffsets[symName]

    def getSymEntryGlobalAddr(self, symName:str) -> int:
        """Returns the GOT symbol's global address."""
        return self.globalAddr + self.symsOffsets[symName]

    def hasData(self) -> bool:
        return self.length > 0