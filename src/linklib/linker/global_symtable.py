from collections import defaultdict
from dataclasses import dataclass, field

from .aligner import Aligner
from .linker_exceptions import LinkerError

from ..dynamicsharedlib.sym_mapper import DynlibSymMapper

from ..object.object import Object
from ..object.symbol import Symbol
from ..object.segment import Segment
from ..object.libseg import LibSeg


@dataclass(slots=True)
class GlobalSymTable:
    definedSyms: dict[str, Symbol] = field(default_factory=dict)

    undefinedSyms: dict[str, list[Symbol]] = field(
        default_factory=lambda:defaultdict(list)
    )

    # Keep track of the largest size for each common block name
    cmnBlkSizes: defaultdict[str, int] = field(
        default_factory=lambda:defaultdict(int)
    )


    def collect_symbols(self, obj:Object) -> None:
        for sym in obj.syms:
            if sym.is_defined():
                prevSym = self.definedSyms.get(sym.name)
                if prevSym is not None:
                    raise LinkerError(
                        f"Symbol {sym.name} has two definitions with the\n"
                        "'Defined' property, but only one 'Defined' symbol\n"
                        "for each symbol name is allowed.\n"
                        f"\t1st definition in {prevSym.objFileName}\n"
                        f"\t2nd definition in {sym.objFileName}"
                    )
                self.definedSyms[sym.name] = sym

            elif sym.is_cmnBlk():
                if sym.value > self.cmnBlkSizes[sym.name]:
                    self.cmnBlkSizes[sym.name] = sym.value

            elif sym.is_undefined():
                self.undefinedSyms[sym.name].append(sym)


    def resolve_symbols(self, dsLibs:DynlibSymMapper | None = None) -> None:
        def raiseUnresolvedSymsExc(undefSyms:dict[str, list[Symbol]]) -> None:
            lines = [
                "The following symbols are left undefined:"
            ]
                
            for symName, symbols in undefSyms.items():
                lines.append(f"Symbol: '{symName}'")
                lines.append("Objects containing it:")
                lines.extend(f"\t{sym.objFileName}" for sym in symbols)

            raise LinkerError('\n'.join(lines))

        # Remove resolved symbols from the undefined group
        for defSymName in self.definedSyms.keys() & self.undefinedSyms.keys():
            del self.undefinedSyms[defSymName]

        # Common block symbols must be discarded,
        # if a defined symbol with the same name has been found
        for defSymName in self.definedSyms.keys() & self.cmnBlkSizes.keys():
            del self.cmnBlkSizes[defSymName]

        # Remove common block symbols from the undefined group
        for cmnBlkSym in self.cmnBlkSizes.keys() & self.undefinedSyms.keys():
            del self.undefinedSyms[cmnBlkSym]

        # We only support final linking in this project, therefore
        # all symbols must be resolved
        if self.undefinedSyms:
            if dsLibs is None:
                raiseUnresolvedSymsExc(self.undefinedSyms)
            else:
                # Check if the symbols left undefined are resolved by the
                # dynamic libs' exported symbols; if not, raise
                # an exception
                undefSymsUnresolvedByDynlibs = self.undefinedSyms.copy()
                for undefSym in self.undefinedSyms.keys():
                    if dsLibs.isSymDefined(undefSym):
                        del undefSymsUnresolvedByDynlibs[undefSym]
                
                if undefSymsUnresolvedByDynlibs:
                    raiseUnresolvedSymsExc(undefSymsUnresolvedByDynlibs)


    def assignCmnBlkSymLocs(
        self,
        cmnBlkSeg:Segment,
        aligner:Aligner
    ) -> None:
        currSymRelAddr = 0
        for cmnBlkName, cmnBlkSize in self.cmnBlkSizes.items():
            self.definedSyms[cmnBlkName] = Symbol(
                666,
                cmnBlkName,
                currSymRelAddr,
                666,
                cmnBlkSeg,
                'D'
            )

            currSymRelAddr = aligner.word_align(currSymRelAddr + cmnBlkSize)
                    

    def getCmnBlkSize(self, aligner:Aligner) -> int:
        return sum(
            aligner.word_align(currCmnBlkSize)
            for currCmnBlkSize in self.cmnBlkSizes.values()
        )


    def getDefinedSyms(self) -> list[Symbol]:
        return [
            symEntry
            for symEntry in self.definedSyms.values()
        ]


    def createSymForLibSeg(self, libSeg: LibSeg) -> None:
        """Inserts a defined symbol in the table referencing the .lib segment,
        so that the startup routine in the linked exe (if any) can load the
        referenced static shared libraries (part of Project 9.2)."""
        self.definedSyms[LibSeg.REFERENCING_SYM_NAME] = Symbol(
            num=667,
            name=LibSeg.REFERENCING_SYM_NAME,
            value=0,
            segNum=libSeg.num,
            segRef=libSeg,
            type='D'
        )