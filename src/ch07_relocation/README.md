# Chapter 7 Project - Relocation
 
We will continue working on the same object files already used in Chapter 6.
Implementation details are described in the source file `relocation.py`,
so they won't be repeated here. Instead, this README focuses on practical
examples of all relocation types introduced in Chapter 7's project
requirements.
 
## Creating the necessary files
 
Assuming you already created the file library `filelib` in Chapter 6,
open a terminal positioned in this project's `src/` folder and enter the
following commands:
 
```bash
python ./link.py -byteorder little -out ./ch07_relocation/linkedObject.lk -objs ./ch06_libraries/prg_objs/program.lk ./ch06_libraries/prg_objs/io_test.lk ./ch06_libraries/prg_objs/compute.lk ./ch06_libraries/prg_objs/time_test.lk ./ch06_libraries/prg_objs/util.lk -slibs ./ch06_libraries/filelib
```
 
```bash
python ./objinfo.py ./ch06_libraries/prg_objs/program.lk > ./ch07_relocation/programInfo.txt
python ./objinfo.py ./ch06_libraries/lib_objs/stdio.lk > ./ch07_relocation/stdioInfo.txt
python ./objinfo.py ./ch06_libraries/prg_objs/util.lk > ./ch07_relocation/utilInfo.txt 
python ./objinfo.py ./ch06_libraries/prg_objs/time_test.lk > ./ch07_relocation/timetestInfo.txt
python ./objinfo.py ./ch07_relocation/linkedObject.lk > ./ch07_relocation/linkedObjectInfo.txt
```

Notice how the bytes in the `.text` segments, at the beginning of each
function's starting offset, represent the ASCII characters of the function's
name (or some abbreviation thereof), making it easier to identify individual
functions and their offsets in the object's hexadecimal view.

## A4: Absolute reference, segment based

If we open `programInfo.txt`, we will find a relocation entry of this type
that patches offset `0x28` within segment `.text` (`segNum = 1`), using
segment `.data` (`ref = 2`) as the referenced segment whose base address
will be used for relocation.

If we inspect the item at offset `0x28` within the `.text` segment
(address `0x7028` in the object file), we can see that it contains the
value `04 00 00 00`, which corresponds to the addend `0x4` in little-endian
format.

Meanwhile, if we inspect segment `.data`, we find the value
`EF BE AD DE`, which corresponds to `0xDEADBEEF` in little-endian
representation.

What this relocation type says is:

> Take `.data`'s resolved base address, add the stored addend (`4`),
> and write the result at offset `0x28` of the target `.text` segment.

As a side note, `.data + 4` refers to the global integer `MAGIC`,
whose value (`0xDEADBEEF`) is stored at that location. Although this
relocation refers to the target through its containing segment rather
than by symbol name, the resulting address is still `&MAGIC`.

Sure enough, if we open `linkedObjectInfo.txt`, we can see that the
target `.text` segment has been relocated to address `0x1000`
(notice the `"main"` characters in the text portion of the hexadecimal
view), while the `.data` segment has been relocated to address `0x2000`.

Since the relocation site originally contained the addend `0x4`, the
relocated value becomes:

```text
0x2000 + 0x4 = 0x2004
```

Indeed, the item at offset `0x1028` now contains the bytes
`04 20 00 00`, corresponding to the value `0x2004` in little-endian
format.

The address `0x2004` points exactly to the location containing
`0xDEADBEEF`, confirming that the relocation was applied correctly.


## R4: Relative reference, segment based
[a4]: #a4-absolute-reference-segment-based

This relocation works similarly to [A4: Absolute reference, segment based][a4],
except that it stores a **relative displacement** rather than an absolute
address. The displacement is calculated from the address immediately following
the relocation site, as in x86 instruction-pointer-relative addressing.

In `programInfo.txt`, there's a relocation entry of this type that patches the
4 bytes at offset `0x32` in the `.text` segment. The referenced item is located
at `.data + 0x8`; the addend `0x8` is stored at the relocation site in
little-endian format. This location contains the global integer `COUNT`, which
has been assigned the value `0x5`.

In `linkedObjectInfo.txt`, the relocation site is at address `0x1032` and
contains `0xFD2`. The `.data` segment begins at `0x2000`, so `COUNT` is located
at `0x2008`.

The relocated value is calculated as:

```text
target address - address following relocation site
= (0x2000 + 0x8) - (0x1032 + 0x4)
= 0x2008 - 0x1036
= 0xFD2
```

Therefore, the relocation is correct. Adding the stored displacement to the
address following the relocation site gives the target address:

```text
(0x1032 + 0x4) + 0xFD2 = 0x2008
```

The value `0x2008` points to `COUNT`, whose stored value is `0x5`.


## AS4: Absolute reference, symbol based

This relocation type is present in many of the function references in the
sample files. In `programInfo.txt`, consider the relocation at offset `0x6`
in the `.text` segment (containing `0` as addend, as is typical for this
relocation type). It refers to symbol `#4` (`puts`),
defined in `stdio.lk`. In `stdioInfo.txt`, we see that `puts`
has the value `0x18`, and the start of the `.text` segment is marked by the
ASCII string `printf`, the first function defined in the segment.

Once all segments have been relocated and all symbols have been resolved, this
relocation type performs:

```text
globalSymValue =
    relocated address of the segment referred to by the defined symbol
    + original symbol value (segment-relative offset)

relocationSite =
    globalSymValue + <addend stored at relocation site (often 0)>
```

In `linkedObjectInfo.txt`, the `.text` segment containing `puts` has been
relocated to address `0x10F0`. We can find this address by searching for the
string `printf` in the ASCII section. Since the symbol `puts` originally had
the value `0x18`, we expect it to be located at:

```text
(globalSymValue) + addend =
(0x10F0 + 0x18) + 0 = 0x1108
```

Indeed, the relocation site has been moved to address `0x1006`, where it
contains the value `0x1108`, as expected.


## RS4: Relative reference, symbol based

[as4]: #as4-absolute-reference-symbol-based

This is similar to [AS4: Absolute reference, symbol based][as4], but the
value written to the relocation site is a relative displacement:

```text
target address - address following relocation site
= (globalSymValue + addend) - (relocSiteAddr + 0x4)
```

In `utilInfo.txt`, we see that `util.lk`'s `.text` segment starts with the
ASCII string `helper`. We also see an `RS4` relocation at offset `0x10` in
`.text`, referring to the symbol `MAGIC` (defined in `program.lk`). As
established earlier, `MAGIC` has the relocated address `0x2004`.

In `linkedObjectInfo.txt`, `util.lk`'s `.text` segment has been relocated to
`0x10CC`. Therefore, the relocation site has been relocated to:

```text
0x10CC + 0x10 = 0x10DC
```

We expect the relocation site to contain:

```text
(0x2004 + 0x0) - (0x10DC + 0x4) = 0xF24
```

The little-endian value at `0x10D4` is `24 0F 00 00`, which corresponds to
`0xF24`. Therefore, the relocation was applied correctly.


## U2: Upper 16 bits of a symbol value

This relocation type takes the upper 16 bits of a symbol value and writes them
as a 2-byte value at the relocation site. No addend is considered; the value
already present at the relocation site is simply overwritten.

This relocation is used in `time_test.lk` and shown in `timetestInfo.txt`.
There is a `U2` relocation targeting the `.text` segment at offset `0x26`.
It refers to the symbol `COUNT`, defined in `program.lk`. As established
earlier, `COUNT` has the relocated address `0x2008`.

The value written at the relocation site is simply:

```text
globalSymValue >> 16
```

In `linkedObjectInfo.txt`, `time_test.lk`'s `.text` segment has been
relocated to `0x109C`. Therefore, the relocation site is located at:

```text
0x109C + 0x26 = 0x10C2
```

Since the upper 16 bits of `COUNT`'s address are zero, the 2-byte value written
at `0x10BA` is:

```text
0x2008 >> 16 = 0x0000
```

This value can be seen at the relocation site in `linkedObjectInfo.txt`.


## L2: Lower 16 bits of a symbol value

This relocation works similarly to `U2`, but the value written at the
relocation site is:

```text
globalSymValue & 0xFFFF
```

Using the same files as in the `U2` example, we have an `L2` relocation
targeting the `.text` segment at offset `0x2A`. It still refers to the symbol
`COUNT`.

In `linkedObjectInfo.txt`, the `.text` segment has been relocated to `0x109C`.
Therefore, the relocation site is located at:

```text
0x109C + 0x2A = 0x10C6
```

Since `COUNT`'s address fits in 16 bits, the value at the relocation site is:

```text
0x2008 & 0xFFFF = 0x2008
```

At address `0x10C6`, the two bytes are `08 20`, which represents `0x2008` in
little-endian format. Therefore, the relocation was applied correctly.


# Project 7.2: Opposite endianness

Simply change the `-byteorder` parameter to `big`, and replace `program.lk`
with `program_bigEndian.lk`:

```bash
python ./link.py -byteorder big -out ./ch07_relocation/linkedObject.lk -objs ./ch06_libraries/prg_objs/program_bigEndian.lk ./ch06_libraries/prg_objs/io_test.lk ./ch06_libraries/prg_objs/compute.lk ./ch06_libraries/prg_objs/time_test.lk ./ch06_libraries/prg_objs/util.lk -slibs ./ch06_libraries/filelib
```

The non-zero addends in `program.lk`'s `.text` segment were intentionally
encoded using little-endian byte order. When testing the linker in big-endian
mode, these byte sequences must be rewritten so that they still represent the
same numeric values (which is why we replaced `program.lk` with
`program_bigEndian.lk`).
 
For example:
 
```text
04000000 -> 00000004
08000000 -> 00000008
```

For consistency, the byte sequences in the `.data` segment(s) could also be
converted to big-endian format (and I did, in `program_bigEndian.lk`):

```text
EFBEADDE -> DEADBEEF
05000000 -> 00000005
...
```

However, these values do not affect the relocation process, so this conversion
is not strictly necessary.