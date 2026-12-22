from typing import Self
from dataclasses import dataclass, field

from .obj_exceptions import SegmentError
from ..linker.linker_exceptions import LinkerError

@dataclass(slots=True)
class Segment:
    num:            int       # Segment ID number, starting from 1
    name:           str       # Segment name
    startAddr:      int       # Logical start address of segment
    length:         int       # Length in bytes
    properties:     frozenset[str]   # R: readable, W: writable, P: present, etc
    data:           bytearray = field(default_factory=bytearray) # Segment data
    globalAddr:     int = 0   # Global start address (will be set by the linker)
    objFileName:    str = "No object"
    # All the file-declared fields beyond the 4th (if any) go here
    extra_fields:   list[str] = field(default_factory=list)


    @classmethod
    def from_line(
        cls,
        line:str,
        segNum:int,
        objFileName:str,
        lineNum:int
    ) -> Self:
        """Creates a Segment instance from a line read from an object file."""
        MIN_FIELDS_PER_LINE = 4

        fields = line.split()
        if len(fields) < MIN_FIELDS_PER_LINE:
            raise SegmentError(
                objFileName,
                lineNum,
                f"There less than {MIN_FIELDS_PER_LINE} fields in the line {line}"
            )

        num = segNum
        name = fields[0]

        startAddr = cls._read_hex(
            fields[1], "startAddr", objFileName, lineNum
        )

        length = cls._read_hex(
            fields[2], "length", objFileName, lineNum
        )

        properties = frozenset(fields[3])

        extra_fields = fields[4:]

        return cls(
            num, name, startAddr, length, properties,
            bytearray(), 0, objFileName, extra_fields
        )


    def same_properties(self, other:Self) -> bool:
        return self.properties == other.properties

    def is_present(self) -> bool:
        return 'P' in self.properties

    def is_RP(self) -> bool:
        """Returns True if the segment is
        Readable and Present, but not Writable
        (i.e. .text), False otherwise."""
        return (
            {'R', 'P'} <= self.properties and
            'W' not in self.properties
        )

    def is_RWP(self) -> bool:
        """Returns True if the segment is
        Readable, Writable and Present
        (i.e. .data), False otherwise."""
        return {'R', 'W', 'P'} <= self.properties

    def is_RW(self) -> bool:
        """Returns True if the segment is
        Readable and Writable, but not Present
        (i.e. .bss), False otherwise."""
        return (
            {'R', 'W'} <= self.properties and
            'P' not in self.properties
        )


    def validateAddr(self, addr:int) -> bool:
        """Makes sure that the provided address is within the bounds of
        the relocated segment.
        
        Raises LinkerError if the segment hasn't been relocated yet."""

        if self.globalAddr == 0:
            raise LinkerError(
                f"Segment '{self.name}' from object '{self.objFileName}' "
                "has not been relocated (globalAddr == 0)"
            )

        segStartAddr = self.globalAddr
        segEndAddr = segStartAddr + self.length
        return segStartAddr <= addr < segEndAddr


    def read_data(self, data_line:str, objFileName:str, lineNum:int) -> None:
        if len(data_line) != self.length * 2:    # 2 hex chars for each byte
            raise SegmentError(
                objFileName,
                lineNum,
                (
                    f"Data for segment {self.name} should be {self.length} "
                    f"bytes long, but the associated data line contains "
                    f"{len(data_line)} characters instead of {self.length * 2}"
                )
            )

        try:
            self.data = bytearray.fromhex(data_line)
        except ValueError as exc:
            raise SegmentError(
                objFileName,
                lineNum,
                str(exc)
            ) from exc

    def __str__(self) -> str:
        str_props = ''.join(
            prop
            for prop in self.properties
        )
        extras_str = ' '.join(s for s in self.extra_fields)

        return (
            f"{self.name:<20} {self.startAddr:>12X} {self.globalAddr:>14X} "
            f"{self.length:>14X} {str_props:>14} {extras_str:>10}"
        )


    def get_obj_line(self) -> str:
        """Return the segment entry line to be saved in the .lk object file."""
        str_props = ''.join(
            prop
            for prop in self.properties
        )
        extras_str = ' '.join(s for s in self.extra_fields)

        return (
            f"{self.name:<20} {self.startAddr:>8X} {self.length:>8X} "
            f"{str_props:>5} {extras_str:>10}"
        )



    def get_data_str(self) -> str:
        return ''.join(f"{b:02X}" for b in self.data)

    def get_data_hexView(self) -> str:
        if not self.is_present():
            return f"Data not present for the segment {self.name}"

        title = f"Segment {self.name} data:"

        colAddrHdr = ' '.join((
            8 * ' ',
            '|',
            ' '.join(f"{i:02X}" for i in range(16)),
            '|',
            ''.join(f"{i:X}" for i in range(16)),
            '|'
        ))

        hdr_sep = 80 * '-'

        data_lines = []
        data = self.data

        # Use the logical address if the segment hasn't been relocated;
        # otherwise, use the relocated address
        addr = self.startAddr if self.globalAddr == 0 else self.globalAddr

        # If the segment's start address isn't a multiple of 16, pad
        # the beginning of hex and ascii sections with spaces
        # (we want each line's offset to start at a multiple of 16
        # for better readability)
        numPadding = addr & 0x0F
        if numPadding != 0:
            currLineAddr = addr - numPadding
            fstLineNumBytes = min(16 - numPadding, len(data))
            hex_part = ["  "] * numPadding
            ascii_part = [' '] * numPadding

            for i in range(fstLineNumBytes):
                x = data[i]
                hex_part.append(f"{x:02X}")
                ascii_part.append(chr(x) if chr(x).isprintable() else '.')

            # Handle the possibility that the segment data doesn't fill
            # the data line (e.g. startAddr & 0x0F = 4 and only 2 bytes
            # of data -> we need to add 16 - (4+2) = 10 bytes of padding)
            hex_part.extend(["  "] * (16 - (numPadding + fstLineNumBytes)))
            ascii_part.extend([' '] * (16 - (numPadding + fstLineNumBytes)))

            hex_part = ' '.join(hex_part)
            ascii_part = ''.join(ascii_part)
            data_lines.append(f"{currLineAddr:08X} | {hex_part} | {ascii_part} |") 
            currLineAddr += 16
            currDataIdx = fstLineNumBytes
        else:
            currLineAddr = addr
            currDataIdx = 0

        # Print the lines holding 16 bytes
        numRemainingBytes = len(data) - currDataIdx 
        numLines16 = numRemainingBytes // 16
        numRemainingBytes %= 16

        for _ in range(numLines16):
            hex_part = ' '.join(
                f"{x:02X}"
                for x in data[currDataIdx: currDataIdx + 16]
            )
            ascii_part = ''.join(
                chr(x) if chr(x).isprintable() else '.'
                for x in data[currDataIdx: currDataIdx + 16]
            )

            data_lines.append(f"{currLineAddr:08X} | {hex_part} | {ascii_part} |")
            currLineAddr += 16
            currDataIdx += 16

        # Handle a possible last line to print that holds less than 16 bytes
        if numRemainingBytes:
            hex_part = []
            ascii_part = []
            for i in range(currDataIdx, currDataIdx + numRemainingBytes):
                x = data[i]
                hex_part.append(f"{x:02X}")
                ascii_part.append(chr(x) if chr(x).isprintable() else '.')

            # Pad the last section of each part with spaces
            hex_part.extend(["  "] * (16 - numRemainingBytes))
            ascii_part.extend([' '] * (16 - numRemainingBytes))

            hex_part = ' '.join(hex_part)
            ascii_part = ''.join(ascii_part)
            data_lines.append(f"{currLineAddr:08X} | {hex_part} | {ascii_part} |")

        # convert data lines to string
        data_lines = '\n'.join(data_lines)

        return '\n'.join((title, colAddrHdr, hdr_sep, data_lines))


    @staticmethod
    def get_segDefs_hdr() -> str:
        return (
            f"{'name':<20} {'logicalAddr':>12} {'relocatedAddr':>14} "
            f"{'length':>14}{'props':>14} {'extras':>10}"
        )


    @staticmethod
    def _read_hex(
        value:str,
        fieldName:str,
        objFileName:str,
        lineNum:int
    ) -> int:
        try:
            int_value = int(value, 16)
        except ValueError as exc:
            raise SegmentError(
                objFileName,
                lineNum,
                f"{fieldName}: '{value}' isn't a valid hex value"
            ) from exc

        return int_value