from pathlib import Path

from .dslibsdir import DSLIBSDIR, EXT_DSLIB
from .dynamiclib_exceptions import DynamiclibContainerError

from ..object.object import Object, ObjType
from ..linker.aligner import Aligner

class DynamiclibContainer:
    """Load all the shared libraries on which a given executable depends,
    as well as their transitive dependencies."""

    __slots__ = (
        'libs',
        'exeAddrRange'
    )
    libs:           list[Object]
    exeAddrRange:   tuple[int, int]

    def __init__(self, exe: Object):
        if exe.objType != ObjType.DefaultObj:
            raise DynamiclibContainerError(
                f"The specified object {exe.objFileName} isn't a "
                "default executable"
            )

        self.exeAddrRange = exe.getLogicalAddrRange()
        libsByName:dict[str, Object] = dict()
        pending = list(exe.dynLibDependencies)

        if not pending:
            raise DynamiclibContainerError(
                f"The executable {exe.objFileName} doesn't contain any "
                "dynamic shared library dependencies"
            )

        while pending:
            name = Path(pending.pop()).stem

            if name in libsByName:
                continue
            libPath = str(DSLIBSDIR / f"{name}{EXT_DSLIB}")
            lib = Object.readFromFilename(libPath)

            if lib.objType != ObjType.DynSharedLib:
                raise DynamiclibContainerError(
                    f"Object '{lib.objFileName}' isn't a "
                    "dynamic shared library"
                )

            libsByName[name] = lib

            # Add dependencies; already-seen names will be skipped when popped.
            pending.extend(lib.dynLibDependencies)

        # Sort libraries by their logical start address
        self.libs = sorted(
            libsByName.values(),
            key=lambda lib:lib.getLogicalStartAddr()
        )


    def relocateSegs(self, pageAlignment:int) -> None:
        """Assign global addresses to the segments from each library object
        in such a way that they don't overlap with each other."""
        aligner = Aligner(pageAlignment, 4) # word alignment isn't used
        addrSpaces:list[tuple[int, int]] = [self.exeAddrRange]

        highestFreeAddr = aligner.page_align(self.exeAddrRange[1])

        for lib in self.libs:
            relocate = False
            newAddrSpace = lib.getLogicalAddrRange()

            for currAddrSpace in addrSpaces:
                if self._overlap(newAddrSpace, currAddrSpace):
                    relocate = True
                    break

            if relocate:
                lib.relocate(highestFreeAddr)
                newAddrSpace = lib.getGlobalAddrRange()

            else:
                # Technically not a relocation: we're just setting
                # seg.globalAddr = seg.startAddr for each segment
                lib.relocate(newAddrSpace[0])

                # Remove ER4 relocations if the object doesn't need
                # to be relocated
                filteredRelocs = [
                    reloc
                    for reloc in lib.rels
                    if not reloc.is_ER4()
                ]
                lib.rels = filteredRelocs

            addrSpaces.append(newAddrSpace)
            if newAddrSpace[1] > highestFreeAddr:
                highestFreeAddr = aligner.page_align(newAddrSpace[1])


    def __iter__(self):
        return iter(self.libs)


    @staticmethod
    def _overlap(range1:tuple[int, int], range2:tuple[int, int]) -> bool:
        """Returns True if range1 overlaps with range2, False otherwise.
        
        Note that both intervals are half-open, i.e. [a1, a2) and [b1, b2)."""
        return range1[0] < range2[1] and range2[0] < range1[1]