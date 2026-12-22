from pathlib import Path

from .sslibsdir import SSLIBSDIR, STUB_EXT
from .staticsharedlib_exceptions import StublibError

from ..staticlib.filelib import Filelib


class Stublib(Filelib):
    __slots__ = (
        'libName',
        'libDependencies'
    )
    libName: str
    libDependencies: tuple[str, ...]

    def __init__(self, libName:str):
        super().__init__(
            str(SSLIBSDIR / f"{Path(libName).stem}{STUB_EXT}")
        )

        try:
            self.libName = self.hdrExtraFields[0]
        except IndexError as exc:
            raise StublibError(
                f"Stub library '{libName}' doesn't specify "
                "its name in the header"
            ) from exc

        self.libDependencies = tuple(self.hdrExtraFields[1:])