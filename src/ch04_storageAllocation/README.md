# Chapter 4 & 5 Project - Storage Allocation & Symbol Management
I decided to consider the specifications from chapters 4 and 5 as a single
unit, since chapter 5 mainly expands upon the infrastructure and concepts
introduced in chapter 4.

The requirements from both chapters can be summarized as follows:

- Merge segments with the same name together, with a word alignment of 4 bytes
between each segment; also, make sure that segments are grouped together by
type and allocated/placed in the linked executable with the following
type order:
    - `RP` (`.text`): Readable, Present, starts at `0x1000`;
    - `RWP` (`.data`): Readable, Writable, Present, starts at a page boundary
    of `0x1000` bytes after the `RP` segment group;
    - `RW` (`.bss`): Readable, Writable, Not Present, starts at a word boundary
    of `0x4` bytes after the `RWP` segment group.

- Allocate common block symbols by creating a common .bss allocation area large
enough to contain all of them, and append it at the end of the existing
`.bss` segments, or by putting it as the last segment in the `RW` group if the
objects don't define any `.bss` segments.

- Perform symbol resolution; that is, make sure that no symbols are left
undefined in the final linked executable, and raise an exception if there is
an undefined symbol that isn't defined in any of the specified input objects,
leaving the symbol unresolved.
Defined symbols must also be resolved to their final relocated values.
In other words, if a symbol refers to an allocated segment, its value must
reflect the segment's relocated address. Absolute symbols are already resolved
and therefore require no adjustment.

# Linker verification
We'll now check that the linker satisfies all the requirements by linking the
.lk object files in this folder, with the segments' sizes from each object
summarized by the following table (it's the same as the book example at
page 98):

| Name    | .text | .data | .bss |
|---------|-------|-------|------|
| main    | 1017  | 320   | 50   |
| calif   | 920   | 217   | 100  |
| mass    | 615   | 300   | 840  |
| newyork | 1390  | 1213  | 1400 |

Remember that the linker first lays out the `.text`, then the `.data`, and
then the `.bss` segments.

The following table shows the relocated address ranges for each segment (which
is the same as the one in the book's website in the errata section, since the
values printed in the book are incorrect):

| Name    | .text        | .data        | .bss         |
|---------|--------------|--------------|--------------|
| main    | 1000 - 2016  | 5000 - 531F  | 6A4C - 6A9B  |
| calif   | 2018 - 2937  | 5320 - 5537  | 6A9C - 6B9B  |
| mass    | 2938 - 2F4C  | 5538 - 5837  | 6B9C - 73DB  |
| newyork | 2F50 - 42DF  | 5838 - 6A4A  | 73DC - 87DB  |

Note that `.data` starts on a page boundary at `0x5000`, but `.bss` starts
immediately after `.data` with a word alignment of `0x4`, since at runtime,
`.data` and `.bss` are logically one segment.

Additionally, we included two common block symbols:
- **wiggleroom**, defined in several objects but with its greatest size defined
in `ch4mass.lk`, equal to `0x200` bytes;
- **hottub**, from `ch4calif.lk`, with a size of `0x42` bytes.

We therefore expect the `.bss` segment to be expanded with an additional
common block of `0x200 + 0x42 = 0x242` bytes, starting at offset `0x87DC`
(which is already aligned to a word of 4 bytes, so we don't have to apply
padding from the previous `.bss` segment's end address).

Therefore, we expect the final merged .bss segment to have a size of:
```text
endAddress - startAddress =
(0x87DC + 0x242) - 0x6A4C =
0x8A1E - 0x6A4C =
0x1FD2
```
Since the resulting size (`0x1FD2`) is not word-aligned, it must be rounded up
to the next multiple of four bytes, yielding a final size of `0x1FD4`.

## Running the linker
Position yourself in the project's root dir `src/` and run:
```bash
python -m ch04_storageAllocation.ch04_main > ch04_storageAllocation/ch04_output.txt
```

Printed output is quite lengthy, which is why the output is redirected to file
`ch04_output.txt`.

If we open the output file, we can see that all the chapters' requirements are
verified.

For instance, the `.bss` segment's size in the final linked
executable is `0x1FD4`, as expected.
The verification of the remaining requirements is left as an exercise for the
reader: the linker's diagnostic output contains all the information necessary
to confirm that they are satisfied.