"""Functions, exceptions and data types used by the scripts invoked from the
command line in the 'src' directory."""
from typing import Literal, TypeGuard
ByteOrder = Literal['big', 'little']

class ArgError(ValueError):
    """Raised when an error occurred in the argv's parsing phase."""
    pass


def validate_byteorder(byteorder:str) -> TypeGuard[ByteOrder]:
    return byteorder in {'big', 'little'}


def convertArgToInt(strValue:str, argName:str) -> int:
    try:
        intValue = int(strValue, 16)
    except ValueError as exc:
        raise ArgError(
            f"The provided value for {argName} ({strValue}) "
            "isn't a valid hex number"
        ) from exc
    return intValue