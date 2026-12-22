class RuntimeBinderError(Exception):
    __slots__ = ('errMsg', )
    errMsg: str

    def __init__(self, errMsg:str):
        super().__init__(errMsg)
        self.errMsg = errMsg

    def __str__(self) -> str:
        return self.errMsg