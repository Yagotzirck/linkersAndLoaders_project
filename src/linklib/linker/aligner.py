from dataclasses import dataclass

from .linker_exceptions import LinkerError

@dataclass(slots=True)
class Aligner:
    pageSizePred:int
    wordAlignmentPred:int

    def __post_init__(self):
        def isPowOf2(x:int) -> bool:
            return x != 0 and (x & (x-1) == 0)

        if not isPowOf2(self.pageSizePred):
            raise LinkerError("pageSize must be a power of 2")

        if not isPowOf2(self.wordAlignmentPred):
            raise LinkerError("wordAlignment must be a power of 2")

        # Use the predecessors to simplify alignment calculations
        self.pageSizePred -= 1
        self.wordAlignmentPred -= 1


    def page_align(self, x:int) -> int:
        return (x + self.pageSizePred) & ~self.pageSizePred

    def word_align(self, x:int) -> int:
        return (x + self.wordAlignmentPred) & ~self.wordAlignmentPred