from typing import Iterable, Literal
from pathlib import Path
from copy import copy

from .aligner import Aligner
from .segnamegroup import SegNameGroup
from .global_symtable import GlobalSymTable
from .linker_exceptions import LinkerError

from ..staticlib.staticlibcontainer import StaticlibContainer

from ..staticsharedlib.sslibsdir import SSLIBSDIR
from ..staticsharedlib.stublibcontainer import StublibContainer
from ..staticsharedlib.stublibwriter import StublibWriter

from ..dynamicsharedlib.dslibsdir import DSLIBSDIR, EXT_DSLIB
from ..dynamicsharedlib.sym_mapper import DynlibSymMapper

from ..object.object import Object, ObjType
from ..object.segment import Segment
from ..object.symbol import Symbol
from ..object.relocation import Relocation, RelocationType
from ..object.gotseg import GotSeg
from ..object.libseg import LibSeg

from ..garbagecollector.garbagecollector import GarbageCollector


class Linker:
    __slots__ = (
        'sameNameSegs',
        'gloSymTbl',
        'relocs',
        'staticLibs',
        'libStubs',
        'dynamicLibs',
        'got',
        'libSeg',
        'is_PIC',
        'ER4Relocs',
        'exportSyms',
        'importSyms',
        'importRelocs',
        'in_segsRP',
        'in_segsRWP',
        'in_segsRW',
        'out_startAddr',
        'aligner',
        'byteorder',
        'out_name',
        'out_type',
        'out_stublib'
    )

    sameNameSegs:       dict[str, SegNameGroup]
    relocs:             list[Relocation]
    gloSymTbl:          GlobalSymTable
    staticLibs:         StaticlibContainer
    dynamicLibs:        DynlibSymMapper
    libStubs:           StublibContainer
    got:                GotSeg
    libSeg:             LibSeg
    is_PIC:             bool
    ER4Relocs:          set[Relocation] # Use a set to prevent duplicates

    # Defined symbols to be exported at load time by dynamic shared libs
    # (chapter 10)
    exportSyms:         list[Symbol]

    # Relocations and their referenced symbols imported from dynamic
    # shared libs and applied by the runtime binder (chapter 10)
    importSyms:         dict[str, Symbol]
    importRelocs:       list[Relocation]

    # Readable, Present (.text)
    in_segsRP:  dict[str, SegNameGroup]

    # Readable, Writable, Present (.data)
    in_segsRWP: dict[str, SegNameGroup]

    # Readable, Writable, Not Present (.bss)
    in_segsRW: dict[str, SegNameGroup]
    
    out_startAddr:      int
    aligner:            Aligner
    byteorder:          Literal['big', 'little']
    out_name:           str
    out_type:           Literal['exe', 'sslib', 'dslib']
    out_stublib:        StublibWriter | None

    EXT_LINKEDOBJ = ".lk" # File extension for the output linked object

    def __init__(
        self,
        inObjsPaths: tuple[str, ...]        = tuple(),
        out_name: str                       = "outObj.lk",
        byteorder: str                      = 'little',
        inStaticLibsPaths: tuple[str, ...]  = tuple(),
        ssLibsNames: tuple[str, ...]        = tuple(),
        dsLibsNames: tuple[str, ...]        = tuple(),
        out_type: str                       = "exe",
        symsToWrap: tuple[str, ...]         = tuple(),
        out_startAddr: int                  = 0x1000,
        pageSize: int                       = 0x1000,
        wordAlignment: int                  = 4,
        gcEntrySeg: str                     = ""
    ):
        if byteorder not in ('big', 'little'):
            raise LinkerError(
                "byteorder must be either 'little' or 'big', "
                f"got '{byteorder}'"
            )
        self.byteorder = byteorder

        if out_type not in ('exe', 'sslib', 'dslib'):
            raise LinkerError(
                f"type must be either 'exe', 'sslib' or 'dslib', got {out_type}"
            )
        self.out_type = out_type
        self.out_name = out_name

        self.aligner = Aligner(pageSize, wordAlignment)

        self.out_startAddr = self.aligner.page_align(out_startAddr)
        if self.out_startAddr != out_startAddr:
            raise LinkerError("out_startAddr must be page-aligned")

        if dsLibsNames and (inStaticLibsPaths or ssLibsNames):
            raise LinkerError(
                "Static shared libraries can't be mixed with "
                "dynamic shared libraries"
            )
        self.staticLibs = StaticlibContainer(inStaticLibsPaths)
        self.libStubs = StublibContainer(ssLibsNames)
        self.dynamicLibs = DynlibSymMapper(dsLibsNames)

        self.exportSyms = []
        self.importSyms = dict()
        self.importRelocs = []

        if self.out_type in ('exe', 'dslib'):
            if not inObjsPaths:
                raise LinkerError(
                    "Input objects must be specified when creating an "
                    "executable or dynamic shared library"
                )
            inObjs = self._getObjs(inObjsPaths, symsToWrap, self.byteorder)
            self.out_stublib = None

        else:   # self.out_type == 'sslib'
            if (numStaticLibs := self.staticLibs.getNumLibs()) != 1:
                raise LinkerError(
                    "A single static library must be specified in input when "
                    f"creating a static shared library, got {numStaticLibs}"
                )
            inObjs = self.staticLibs.get1stLibObjs()
            # Flush the static lib container once we've taken the objects
            # from the single library it contains, in order to avoid pulling
            # them again when calling _pull_static_lib_objects()
            self.staticLibs = StaticlibContainer(tuple())

            self.out_stublib = StublibWriter(
                inObjs,
                out_name,
                ssLibsNames
            )

        self.got = GotSeg()
        
        self.ER4Relocs = set()
        # A dynamic shared library is implied to be PIC a priori
        self.is_PIC = True if self.out_type == 'dslib' else False

        # First pass:
        #   1) Group segments by name
        #
        #   2) Collect symbols from each object;
        #   for common block symbols, keep track of the highest value (size)
        #   among the symbols having the same name.
        #
        #   3) Collect relocation items; set the PIC (position independent
        #   code) flag if any GOT-related relocations are found, and trace
        #   the GP4 referred symbols as well as making room for their
        #   pointers in the GOT
        self.sameNameSegs =     dict()
        self.gloSymTbl =        GlobalSymTable()
        self.relocs =           list()

        for inObj in inObjs:
            self._groupSameNameSegs(inObj)
            self.gloSymTbl.collect_symbols(inObj)
            for reloc in inObj.rels:
                self.relocs.append(reloc)
                self.is_PIC |= reloc.is_PIC()
                self.got.manageReloc(reloc)

        # A dynamic shared library with no exported symbols doesn't make
        # any sense
        if self.out_type == 'dslib' and not self.gloSymTbl.definedSyms:
            raise LinkerError(
                "The object files specified to create the dynamic shared "
                f"library '{self.out_name}' do not contain any exported "
                "(defined) symbols"
            )

        # Second pass:
        # 1) Import objects from libraries/stubs that define undefined symbols
        # 2) Resolve symbols (both names and values)
        # 3) Append the common block to .bss segment
        # 4) Assign location offsets to common block symbols
        self._pull_static_lib_objects(self.staticLibs)
        self._pull_static_lib_objects(self.libStubs)

        if self.is_PIC and self.out_type == 'sslib':
            raise LinkerError(
                "A static shared library cannot contain PIC relocations"
            )

        self.got.allocSegData()

        self.libSeg = LibSeg(self.libStubs.usedStubs)
        if self.libSeg.hasData() and self.out_type == 'exe':
            self.gloSymTbl.createSymForLibSeg(self.libSeg)

        self.gloSymTbl.resolve_symbols(self.dynamicLibs)

        cmnBlkSeg = self._allocateCommonBlock()
        if cmnBlkSeg is not None:
            self.gloSymTbl.assignCmnBlkSymLocs(
                cmnBlkSeg,
                self.aligner
            )

        self._garbageCollect(gcEntrySeg)

        # 5) Group all segments by type:
        # RP:  Readable,          Present       (.text)
        # RWP: Readable/Writable, Present       (.data)
        # RW:  Readable/Writable, Not present   (.bss)
        self._groupSegsByType()
        
        # 6)  Update the segments' offsets
        # 7)  Apply relocations and (chapter 10) get imported relocs
        # 8)  Save undefined symbols as imported symbols (chapter 10)
        # 9)  Adjust import and ER4 relocations
        # 10) Save defined symbols as exported symbols
        #     (chapter 10, dynamic shared libs only)
        # 11) Merge the segments' data for each group
        self._update_offsets()
        self._update_segsIDs()
        self._apply_relocations()
        self._getImportedSyms()
        self._adjust_importRelocs()
        self._adjust_er4Relocs()
        self._getExportedSyms()
        self._mergeSegGroupsData()


    def __str__(self) -> str:
        # Helper method
        def getSegTypeInfo(currSegsGroup: dict[str, SegNameGroup]) -> str:
            grpInfo = []
            for segName, group in currSegsGroup.items():
                grpInfo.append(80 * '-')
                grpInfo.append(f"\nInfo for segment {segName}:\n")

                for seg in group.segs:
                    grpInfo.append(f"Object: {seg.objFileName}")
                    grpInfo.append(str(seg))
                    grpInfo.append(f"Global address: {seg.globalAddr:X}\n")

            return '\n'.join(grpInfo)

        title = ''.join((80 *'=', '\n', "Linker info\n", 80 * '=', '\n'))

        titleRP = ''.join(('\n', "RP (.text) segments info\n", 80 * '-', '\n'))
        RPinfo = getSegTypeInfo(self.in_segsRP)

        titleRWP = ''.join(('\n', "RWP (.data) segments info\n", 80 * '-', '\n'))
        RWPinfo = getSegTypeInfo(self.in_segsRWP)

        titleRW = ''.join(('\n', "RW (.bss) segments info\n", 80 * '-', '\n'))
        RWinfo = getSegTypeInfo(self.in_segsRW)


        titleDefSyms = ''.join(('\n', "Defined symbols\n", 80 * '-', '\n'))
        defSymsInfo = '\n'.join(
            str(sym)
            for sym in self.gloSymTbl.getDefinedSyms()
        )

        return '\n'.join((
            title,

            titleRP,
            RPinfo,

            titleRWP,
            RWPinfo,

            titleRW,
            RWinfo,

            titleDefSyms,
            Symbol.get_symDefs_hdr(),
            defSymsInfo
        ))


    def link(self, saveToFile:bool=False) -> Object:
        """Creates a new object with all the input object files
        merged together."""

        if self.is_PIC and not self.got.hasData():
            # No need to save the GOT if it doesn't contain
            # any GP4-related entries.
            # If there were GA4/GR4 relocations, they're related to the
            # the first RWP segment's address rather than the GOT
            # (the GOT has length == 0, so its global address coincides
            # with the RWP segment that comes after it)
            segs = [
                group.to_segment()
                for group in self.sameNameSegs.values()
                if group.name != self.got.name
                ]
        else:
            segs = [group.to_segment() for group in self.sameNameSegs.values()]

        # Prepare the symbols to save

        # Imported symbols to resolve at load time
        syms = list(self.importSyms.values())
        # Exported symbols (present only if we're linking a dynamic
        # shared library)
        syms.extend(self.exportSyms)

        # Place the symbol referencing the .lib segment if the exe depends
        # on static shared libraries (chapter 9)
        libSegRefSym = self.gloSymTbl.definedSyms.get(
            LibSeg.REFERENCING_SYM_NAME
        )
        if libSegRefSym is not None:
            libSegRefSym.convertToAbsoluteAddr()
            syms.append(libSegRefSym)

        # Prepare the relocations to save
        
        # Relocations to be applied at load time
        relocs = self.importRelocs[:]
        
        # ER4 relocations
        if self.is_PIC:
            relocs.extend(
                sorted(self.ER4Relocs, key=lambda x: x.loc)
            )

        match self.out_type:
            case "exe":
                objPath = str(
                    Path(self.out_name).with_suffix(self.EXT_LINKEDOBJ)
                )
                objType = ObjType.DefaultObj

            case "sslib":
                objPath = str(
                    (
                        SSLIBSDIR / Path(self.out_name).name
                    ).with_suffix(self.EXT_LINKEDOBJ)
                )
                objType = ObjType.DefaultObj

                if saveToFile:
                    assert self.out_stublib is not None # to make Pylance happy
                    self.out_stublib.saveToFile()

            case "dslib":
                objPath = str(
                    (
                        DSLIBSDIR / Path(self.out_name).name
                    ).with_suffix(EXT_DSLIB)
                )
                objType = ObjType.DynSharedLib

        outObj = Object(
            segs,
            syms,
            relocs,
            self.out_name,
            objType,
            list(self.dynamicLibs.usedLibs)
        )

        if saveToFile:
            outObj.save_file(objPath)

        return outObj


    def _pull_static_lib_objects(
        self,
        libContainer: StaticlibContainer | StublibContainer
    ) -> None:
        while True:
            # Snapshot to a list to avoid iteration bugs, since
            # collect_symbols() might modify the dict undefinedSyms
            undef_syms = list(self.gloSymTbl.undefinedSyms)
            pulled_any = False

            for symName in undef_syms:
                # Skip if already defined
                if symName in self.gloSymTbl.definedSyms:
                    continue

                obj = libContainer.getObj(symName)
                if obj is None:
                    continue

                # Add the object to the linker state
                self._groupSameNameSegs(obj)
                self.gloSymTbl.collect_symbols(obj)

                for reloc in obj.rels:
                    self.relocs.append(reloc)
                    self.is_PIC |= reloc.is_PIC()
                    self.got.manageReloc(reloc)

                pulled_any = True

            if not pulled_any:
                break


    def _groupSameNameSegs(self, inObj:Object) -> None:
        for seg in inObj.segs:
            if seg.name not in self.sameNameSegs:
                self.sameNameSegs[seg.name] = SegNameGroup(seg.name)

            self.sameNameSegs[seg.name].append(
                seg,
                self.aligner
            )

    def _mergeSegGroupsData(self) -> None:
        for segGroup in self.sameNameSegs.values():
            segGroup.mergeSegsData(self.aligner)


    def _groupSegsByType(self) -> None:
        self.in_segsRP = dict()
        self.in_segsRWP = dict()
        self.in_segsRW = dict()

        if self.is_PIC:
            # Place the GOT segment so that it's the first segment
            # in the RWP group (i.e., before .data et al.)
            self.in_segsRWP[self.got.name] = SegNameGroup(self.got.name)
            self.in_segsRWP[self.got.name].append(self.got, self.aligner)

            # Add to sameNameSegs as well, otherwise it will be missed
            # by the method link()
            self.sameNameSegs[self.got.name] = self.in_segsRWP[self.got.name]


        for segName, group in self.sameNameSegs.items():
            first_seg = group.segs[0]

            if first_seg.is_RP():
                self.in_segsRP[segName] = group
            elif first_seg.is_RWP():
                self.in_segsRWP[segName] = group
            elif first_seg.is_RW():
                self.in_segsRW[segName] = group
            else:
                raise LinkerError(
                    f"The segment '{segName}' has unsupported properties "
                    f"('{first_seg.properties}')"
                )

        if self.libSeg.hasData() and self.out_type == 'exe':
            # Place the .lib segment so that it's the last segment
            # in the RP group (i.e., after .text et al.)
            libSegName = self.libSeg.name
            self.in_segsRP[libSegName] = SegNameGroup(libSegName)
            self.in_segsRP[libSegName].append(self.libSeg, self.aligner)

            # Add to sameNameSegs as well, otherwise it will be missed
            # by the method link()
            self.sameNameSegs[libSegName] = self.in_segsRP[libSegName]


    def _update_offsets(self) -> None:
        """Assign final offsets to all segments, grouped by type."""
        def update_currSegsType(
            currSegsGroup: dict[str, SegNameGroup],
            type_base_addr: int
        ) -> int:
            """Apply offsets to all groups of a given type
            and return total size."""
            segTypeSize = 0

            for segName, group in currSegsGroup.items():
                base = type_base_addr + segTypeSize
                group.apply_offset(base)
                segTypeSize += self.aligner.word_align(group.total_length)

            return segTypeSize

        # --- RP (.text, .init, .fini, etc.)
        type_base_addr = self.out_startAddr
        segTypeSize = update_currSegsType(self.in_segsRP, type_base_addr)

        # Perform page alignment between RP and RWP segments
        type_base_addr = self.aligner.page_align(type_base_addr + segTypeSize)
        
        # --- RWP (.data, .ctors, etc.)
        segTypeSize = update_currSegsType(self.in_segsRWP, type_base_addr)

        # --- RW (.bss, .tbss, etc.)
        type_base_addr = self.aligner.word_align(type_base_addr + segTypeSize)
        segTypeSize = update_currSegsType(self.in_segsRW, type_base_addr)

    def _update_segsIDs(self):
        """Update the merged segments' numeric IDs to reflect their
        order inside the linked object."""

        # Rebuild the sameNameSegs dict, with segment groups sorted
        # in ascending order by their base address
        sortedSegGroups = sorted(
            self.sameNameSegs.values(),
            key=lambda segGroup: segGroup.base_offset
        )
        self.sameNameSegs = {
            segGroup.name: segGroup
            for segGroup in sortedSegGroups
        }

        # Proceed updating the segment groups' IDs
        newID = 1
        for segGroup in self.sameNameSegs.values():
            if segGroup.name == self.got.name and not self.got.hasData():
                # If the GOT has no data, it won't be saved in the linked file
                continue
            segGroup.newSegId = newID
            newID += 1


    def _apply_relocations(self) -> None:
        """Applies all relocations using the final linker-assigned addresses."""
        definedSymsTable = self.gloSymTbl.definedSyms

        if self.is_PIC:
            self.got.setGlobalSymPtrs(definedSymsTable, self.byteorder)
        
        for reloc in self.relocs:
            reloc.apply(
                definedSymsTable,
                self.got,
                self.ER4Relocs,
                self.out_startAddr,
                self.byteorder,
                self.is_PIC
            )

            # Relocations referring to unresolved symbols must be
            # saved (their symbols will be resolved by the runtime binder at
            # load time, chapter 10)
            if (
                reloc.is_importedReloc() and
                reloc.getRefName() not in definedSymsTable
            ):
                self.importRelocs.append(copy(reloc))

    def _getImportedSyms(self) -> None:
        """Copy the undefined symbols to be resolved at load time by the
        runtime binder in their dedicated list."""

        # NOTE: we must keep track of the new symbol numeric ID in the linked
        # object file, because runtime relocations must be updated to their
        # referred symbol's new ID in _adjust_importRelocs()
        for newSymNum, importSymName in enumerate(
            self.gloSymTbl.undefinedSyms,
            start=1
        ):
            self.importSyms[importSymName] = Symbol(
                num=newSymNum,
                name=importSymName,
                type='U'
            )


    def _getExportedSyms(self) -> None:
        """If we're linking a dynamic shared library, copy the defined symbols
        to be exported at load time in their dedicated list.
        
        Just like in _adjust_importRelocs(), the offsets must be adjusted from
        relative to the start of the original referenced segment to relative to
        the start of the linked segment."""
        if self.out_type != 'dslib':
            return
        for exportSym in self.gloSymTbl.definedSyms.values():
            segRef = exportSym.getSegRef()
            assert(segRef is not None)  # To make Pylance happy
            originalSegGlobalAddr = segRef.globalAddr
            segRefName = segRef.name
            linkedSegGlobalAddr = self.sameNameSegs[segRefName].base_offset
            symValueShift = originalSegGlobalAddr - linkedSegGlobalAddr
            self.exportSyms.append(
                Symbol(
                    num=0, # Doesn't matter since it's not saved in the file
                    name=exportSym.name,
                    value = exportSym.value + symValueShift,
                    segNum=self.sameNameSegs[segRefName].newSegId,
                    type='D'
                )
            )


    def _adjust_er4Relocs(self) -> None:
        """Update ER4 relocations so that their reference segment
        numbers refer to the new segment number in the linked object."""
        for reloc in self.ER4Relocs:
            segName = reloc.segObj.name
            reloc.segNum = self.sameNameSegs[segName].newSegId


    def _adjust_importRelocs(self) -> None:
        """Update the relocations so that:
            - If we're dealing with an AS4 or RS4 relocation, the 'loc' offset
              is relative to the start of the linked segment, rather than the
              start of the original referenced segment;
            
            - If we're dealing with a GP4 relocation, modify it to an AS4
              relocation pointing to the GOT slot assigned to the referenced
              symbol.
        
        In this way, the runtime binder can apply each relocation at load time
        (part of chapter 10)."""

        for reloc in self.importRelocs:
            match reloc.type:
                case RelocationType.AbsSym4 | RelocationType.RelSym4:
                    originalSegGlobalAddr = reloc.segObj.globalAddr
                    segName = reloc.segObj.name
                    refSymName = reloc.getRefName()
                    linkedSegGlobalAddr = self.sameNameSegs[segName].base_offset
                    reloc.loc += originalSegGlobalAddr - linkedSegGlobalAddr
                    reloc.segNum = self.sameNameSegs[segName].newSegId
                    reloc.ref = self.importSyms[refSymName].num

                case RelocationType.GotPtr4:
                    reloc.type = RelocationType.AbsSym4
                    reloc.segObj = self.got
                    refSymName = reloc.getRefName()
                    reloc.loc = self.got.getSymEntryOffset(refSymName)
                    reloc.segNum = self.sameNameSegs[self.got.name].newSegId
                    reloc.ref = self.importSyms[refSymName].num

                case _:
                    refSymName = reloc.getRefName()
                    raise LinkerError(
                        f"Relocation type '{reloc.type.value}' referencing "
                        f"symbol '{refSymName}' isn't supported at load time"
                    )

        # Remove any duplicates derived by GP4 relocs from different
        # .lk objects referring to the same symbol
        self.importRelocs = sorted(
            set(self.importRelocs),
            key=lambda x:(x.segNum, x.loc)
        )


    def _allocateCommonBlock(self) -> Segment | None:
        """Allocate space for the common block inside .bss"""

        # Get total size of the common block
        cmnBlkSize = self.gloSymTbl.getCmnBlkSize(self.aligner)

        # No common block -> nothing to do
        if cmnBlkSize == 0:
            return None        

        # Ensure .bss group exists
        bss_exists = ".bss" in self.sameNameSegs
        if not bss_exists:
            self.sameNameSegs[".bss"] = SegNameGroup(".bss")

        bssGroup = self.sameNameSegs[".bss"]

        # Append the common block as a new .bss segment
        cmnSeg = Segment(
            bssGroup.newSegId,
            ".bss",         # name
            0,              # offset
            cmnBlkSize,     # length
            frozenset("RW") # properties
        )

        bssGroup.append(cmnSeg, self.aligner)
        return cmnSeg


    @staticmethod
    def _getObjs(
        inObjsPaths:Iterable[str],
        symsToWrap:tuple[str, ...],
        byteorder:Literal['big', 'little']
    ) -> tuple[Object, ...]:

        if symsToWrap:
            setSymsToWrap = set(symsToWrap)

            return tuple(
                Object
                .readFromFilename(inObjPath)
                .wrap_routine(setSymsToWrap, byteorder)

                for inObjPath in inObjsPaths
            )

        else:
            return tuple(
                Object.readFromFilename(inObjPath)
                for inObjPath in inObjsPaths
            )


    def _garbageCollect(self, gcEntrySeg:str) -> None:
        """Perform garbage collection if the segment containing the
        entry point has been specified from the command line."""
        if not gcEntrySeg:
            return

        if self.out_type != "exe":
            raise LinkerError("Only executables can be garbage collected")

        gc = GarbageCollector(
            gcEntrySeg,
            self.sameNameSegs.keys(),
            self.relocs,
            self.gloSymTbl.definedSyms
        )

        gc.trackAliveSegments()
        gc.removeDeadSegments(self.sameNameSegs)
        self.relocs = gc.removeDeadRelocs(self.relocs)