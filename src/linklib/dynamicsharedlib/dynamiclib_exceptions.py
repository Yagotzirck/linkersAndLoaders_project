class DynamiclibContainerError(Exception):
    __slots__ = ('errMsg', )
    errMsg: str

    def __init__(self, errMsg: str):
        self.errMsg = errMsg
        super().__init__(errMsg)

    def __str__(self) -> str:
        return self.errMsg

class DynlibSymMapperError(DynamiclibContainerError):
    pass
