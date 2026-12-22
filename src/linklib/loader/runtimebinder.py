from typing import Literal

from ..object.object import Object
from ..object.symbol import Symbol
from ..object.relocation import RelocationType
from ..object.gotseg import GotSeg # Dummy parameter, we don't actually need it

from ..linker.global_symtable import GlobalSymTable

from ..dynamicsharedlib.dynamiclibcontainer import DynamiclibContainer

from .runtimebinder_exceptions import RuntimeBinderError

class RuntimeBinder:
    __slots__ = (
        'exe',
        'libs'
    )
    exe:    Object
    libs:   DynamiclibContainer

    def __init__(
        self,
        exePath:str,
        pageAlignment:int=0x1000,
        byteorder:Literal['big', 'little'] = 'little'
        ):
        self.exe = Object.readFromFilename(exePath)
        self.libs = DynamiclibContainer(self.exe)

        # Set the executable's global start address to the same value as its
        # logical start address: in our context, executables aren't subject
        # to relocation
        self.exe.relocate(self.exe.getLogicalStartAddr())
    
        self.libs.relocateSegs(pageAlignment)

        gloSymTbl = GlobalSymTable()

        # Collect symbols
        gloSymTbl.collect_symbols(self.exe)

        for lib in self.libs:
            gloSymTbl.collect_symbols(lib)

        if gloSymTbl.cmnBlkSizes:
            raise RuntimeBinderError(
                "Common blocks aren't allowed at the loading/binding stage"
            )

        gloSymTbl.resolve_symbols()

        # Apply relocation items
        validRelocTypes = {
            RelocationType.AbsSym4,
            RelocationType.RelSym4,
            RelocationType.ExeRel4
        }
        defSymsTbl = gloSymTbl.definedSyms

        self._apply_relocs(self.exe, validRelocTypes, defSymsTbl, byteorder)
        for lib in self.libs:
            self._apply_relocs(lib, validRelocTypes, defSymsTbl, byteorder)


    def __str__(self) -> str:
        # Initialize with the title
        str_parts:list[str] = [
            '\n'.join((
                80 * '=',
                f"Binding results for the executable {self.exe.objFileName}",
                80 * '='
            ))
        ]
        
        obj_sep = '\n'.join(('\n', 80 * '=', 80 * '=', '\n'))

        str_parts.append(str(self.exe))
        str_parts.append(obj_sep)

        for lib in self.libs:
            str_parts.append(str(lib))
            str_parts.append(obj_sep)

        return '\n'.join(str_parts)

    @staticmethod
    def _apply_relocs(
        obj: Object,
        validRelocTypes: set[RelocationType],
        defSymsTbl: dict[str, Symbol],
        byteorder:Literal['big', 'little'] = 'little'
        ) -> None:
        for reloc in obj.rels:
            if reloc.type not in validRelocTypes:
                raise RuntimeBinderError(
                    f"Relocation type '{reloc.type.value}' "
                    "is not allowed at the loading/binding stage.\n"
                    f"Object containing it: {obj.objFileName}"
                )

            objGlobalAddr = obj.getGlobalStartAddr()

            reloc.apply(
                definedSymsTable =  defSymsTbl,
                got =               GotSeg(),   # Placeholder
                exeRelocs =         set(),      # As above
                objStartAddr =      obj.getGlobalStartAddr(),
                byteorder =         byteorder,
                is_PIC =            False,
                objLogicalAddr =    obj.getLogicalStartAddr()
            )