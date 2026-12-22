class StublibError(Exception):
    errClass = "Stublib"

    __slots__ = ('errMsg')
    errMsg:str

    def __init__(self, errMsg:str):
        self.errMsg = errMsg
        super().__init__(errMsg)

    def __str__(self) -> str:
        return f"{self.errClass} error: {self.errMsg}"


class StublibWriterError(StublibError):
    errClass = "StublibWriter"