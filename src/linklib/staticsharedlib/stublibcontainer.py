from typing import Iterable

from .stublib import Stublib
from ..object.object import Object

class StublibContainer:
    """Store requested stub libraries and their transitive dependencies."""
    __slots__ = (
        'stubs',
        'usedStubs'
    )
    stubs:      tuple[Stublib, ...]
    usedStubs:  set[str]

    def __init__(self, stubNames: Iterable[str]):
        stubsByName = dict()
        pending = list(stubNames)

        while pending:
            name = pending.pop()

            if name in stubsByName:
                continue

            stub = Stublib(name)
            stubsByName[name] = stub

            # Add dependencies; already-seen names will be skipped when popped.
            pending.extend(stub.libDependencies)

        self.stubs = tuple(stubsByName.values())
        self.usedStubs = set()


    def getObj(self, symName: str) -> Object | None:
        """Return the first object defining `symName` in the stored stub
        order, and record the defining stub library name in `usedStubs`.

        Return None if no stub defines the symbol.
        """
        for stub in self.stubs:
            objDefiningSymName = stub.getObj(symName)
            if objDefiningSymName is not None:
                self.usedStubs.add(stub.libName)
                return objDefiningSymName

        return None