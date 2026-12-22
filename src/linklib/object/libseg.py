from typing import Iterable

from .segment import Segment

class LibSeg(Segment):
    """Class representation of the .lib segment that holds the names
    of the referenced static shared libraries (part of Project 9.2)."""

    REFERENCING_SYM_NAME = "_SHARED_LIBRARIES"

    def __init__(self, sslibs: Iterable[str]):
        """Create the .lib data segment once we established the names
        of the static shared libraries being referenced by the exe."""
        segData = bytearray(
            '\0'.join(libName for libName in sslibs).encode("utf-8")
        )
        if len(segData) > 0:
            segData.extend(b"\0\0")

        super().__init__(
            666,
            ".lib",
            0x0,
            len(segData),
            frozenset("RP"),
            segData
        )


    def hasData(self) -> bool:
        return self.length > 0