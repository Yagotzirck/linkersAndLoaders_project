from dataclasses import dataclass, field
from .aligner import Aligner
from .linker_exceptions import LinkerError

from ..object.segment import Segment


@dataclass(slots=True)
class SegNameGroup:
    """Acts as a container for all segments sharing the same name
    (.text, .data, .bss, etc)."""

    name: str
    newSegId: int = 0
    segs: list[Segment] = field(default_factory=list)
    total_length: int = 0
    # The base offset of this segment group inside the final object
    base_offset: int = 0    
    data: bytearray = field(default_factory=bytearray)

    def append(
        self,
        seg:Segment,
        aligner:Aligner,
        ) -> None:
        """Append a segment to the group, updating length, padding,
        data, and segment ID."""
        old_len = self.total_length
        raw_len = old_len + seg.length
        new_len = aligner.word_align(raw_len)

        # if 'segs' list isn't empty, check that the new segment has
        # the same properties as the previously inserted segments
        # with the same name
        if(
            self.segs and
            not seg.same_properties(self.segs[0])
            ):
                raise LinkerError(
                    f"Current segment named '{seg.name}' from object "
                    f"'{seg.objFileName}' doesn't have the same "
                    " properties as the previous segments "
                    "with the same name"
                )

        # Store the segment, saving its offset inside the group in the
        # global address field.
        # The real global address will be obtained later by calling
        # the method apply_offset(), which sums the base offset calculated
        # for the segment group.
        seg.globalAddr = old_len
        self.segs.append(seg)

        self.total_length = new_len


    def mergeSegsData(self, aligner:Aligner):
         """Merge the segments' data together, applying padding
         between segments to word-align each segment."""

         # Don't do anything if the segments in this group are not present
         if not self.segs[0].is_present():
              return

         for seg in self.segs:
            paddingLen = aligner.word_align(seg.length) - seg.length

            self.data.extend(seg.data)
            self.data.extend(b'\x00' * paddingLen)
              

    def apply_offset(self, base_offset: int):
        """Apply the final offset to all segments in the group."""
        self.base_offset = base_offset
        for seg in self.segs:
            seg.globalAddr += base_offset


    def to_segment(self) -> Segment:
        """Convert the group into a final output Segment."""
        segGroupProps = self.segs[0].properties
        return Segment(
            self.newSegId,
            self.name,
            self.base_offset,
            self.total_length,
            segGroupProps,
            self.data,
            self.base_offset
        )