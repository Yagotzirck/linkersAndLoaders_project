class StaticlibWriterError(Exception):
    errClass = "StaticlibWriter"

    __slots__ = ('errMsg')
    errMsg:str

    def __init__(self, errMsg:str):
        self.errMsg = errMsg
        super().__init__(errMsg)

    def __str__(self) -> str:
        return f"{self.errClass} error: {self.errMsg}"


class DirlibWriterError(StaticlibWriterError):
    errClass = "DirlibWriter"

class FilelibWriterError(StaticlibWriterError):
    errClass = "FilelibWriter"