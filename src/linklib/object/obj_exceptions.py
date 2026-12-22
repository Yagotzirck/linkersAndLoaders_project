class ObjectError(Exception):
    __slots__ = (
        'objFileName',
        'lineNum',
        'errMsg'
    )
    objFileName:    str
    lineNum:        int
    errMsg:         str

    def __init__(
        self,
        objFileName:str,
        lineNum:int,
        errMsg:str = "Undefined error"
    ):
        self.objFileName = objFileName
        self.lineNum = lineNum
        self.errMsg = errMsg

        super().__init__(errMsg)

    def __str__(self) -> str:
        return (
            f"An error has occurred in file {self.objFileName}, line {self.lineNum}:\n"
            f"{self.errMsg}"
        )


class SegmentError(ObjectError):
    def __init__(self, objFileName:str, lineNum:int, errMsg:str):
        super().__init__(
            objFileName,
            lineNum,
            f"Segment error: {errMsg}"
        )


class SymbolError(ObjectError):
    def __init__(self, objFileName:str, lineNum:int, errMsg:str):
        super().__init__(
            objFileName,
            lineNum,
            f"Symbol error: {errMsg}"
        )
    

class RelocationError(ObjectError):
    def __init__(self, objFileName:str, lineNum:int, errMsg:str):
        super().__init__(
            objFileName,
            lineNum,
            f"Relocation error: {errMsg}"
        )
            