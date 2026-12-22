from typing import Iterable

from linklib.object.relocation import Relocation, RelocationType
from linklib.object.segment import Segment
from linklib.object.symbol import Symbol

from linklib.linker.segnamegroup import SegNameGroup

from .garbagecollector_exceptions import GarbageCollectorError


class GarbageCollector:
    __slots__ = (
        "entrySeg",
        "outRefs",
        "aliveSegs"
    )
    # The name of the segment containing the program's entry point
    entrySeg:   str

    # `outRefs` tracks the segs referenced by each seg.
    # Note that each seg's value is a set to take care of duplicate references,
    # since a segment might reference another segment more than once (e.g. a
    # function inside segment B being called N times inside segment A results
    # in N relocations targeting segment A, all referring to segment B).
    outRefs:    dict[str, set[str]] 

    # `aliveSegs` tracks the set of segments reachable from entrySeg
    # (including entrySeg).
    aliveSegs:  set[str]


    def __init__(
        self,
        entrySeg:           str,
        segNames:           Iterable[str],
        relocs:             Iterable[Relocation],
        definedSymsTable:   dict[str, Symbol]
    ):
        relocsToIgnore = {RelocationType.GotAddr4, RelocationType.ExeRel4}

        self.entrySeg = entrySeg

        self.outRefs = {
            segName: set()
            for segName in segNames
        }
        if entrySeg not in self.outRefs:
            raise GarbageCollectorError(
                f"The specified segment's name '{entrySeg}' that is supposed "
                "to contain the program's entry point doesn't exist"
            )

        for reloc in relocs:
            if reloc.type in relocsToIgnore:
                continue

            inRef = reloc.segObj.name
            refName = reloc.getRefName()

            # If reloc refers to a segment, outRef = refName;
            # if it refers to a symbol, we must get the referred
            # segment's name from the symbol 'refName' in the
            # defined symbols table
            if isinstance(reloc.objRef, Segment):
                outRef = refName
            else:   # objRef is a Symbol
                defSym = definedSymsTable.get(refName)
                if defSym is None:
                    # If the symbol is undefined (i.e. it's resolved
                    # at runtime by a dynamic shared library), skip
                    # this relocation item
                    continue
                if defSym.is_absolute():
                    # Can't infer outRef from an absolute symbol, so we
                    # simply skip this relocation item
                    continue
                outRef = defSym.getSegRefName()

            # Keep track of segments' cross-references only;
            # segments' self-references will be ignored.
            if inRef != outRef:
                self.outRefs[inRef].add(outRef)


    def trackAliveSegments(self) -> None:
        """Identifies segments reachable from the entry segment."""
        self.aliveSegs = set()

        # Perform a DFS traversal on the dependency graph, starting from the
        # entry segment.
        pending = [self.entrySeg]
        while pending:
            seg = pending.pop()
            if seg in self.aliveSegs:
                continue

            self.aliveSegs.add(seg)
            pending.extend(self.outRefs[seg])


    def removeDeadSegments(self, sameNameSegs:dict[str, SegNameGroup]) -> None:
        """Remove from `sameNameSegs` any segments unreachable from
        the entry segment.
        
        Also, remove relocations targeting dead segments."""
        deadSegNames = sameNameSegs.keys() - self.aliveSegs
        for deadSegName in deadSegNames:
            del sameNameSegs[deadSegName]


    def removeDeadRelocs(
        self,
        relocs: Iterable[Relocation]
    ) -> list[Relocation]:
        """Remove relocations targeting dead segments."""
        return [
            reloc
            for reloc in relocs
            if reloc.segObj.name in self.aliveSegs
        ]