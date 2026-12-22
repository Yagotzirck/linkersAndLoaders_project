# Chapter 8 Project - Loading and Overlays

Open a command prompt in the `src/` folder to follow along with the
commands described in the following subsections.

# Project 8.1 - Routine wrapping within the linker

If you haven't done so already, build the static library from Chapter 6:

```bash
python -m linklib.staticlib.lib_build.filelib_create ch06_libraries/filelib ./ch06_libraries/lib_objs/
```

We will test the routine wrapping functionality with the object files in the
`wrapObjs/` folder, with the goal of wrapping the function `foo`.

The program to link consists of the following object files:

- `program.lk`: Contains the `main` function and calls `foo` from the
  function `usage`;
- `util.lk`: Contains the definition of `foo` and calls it from the other
  defined function `helper` through a relative address. Although relative
  calls within the same module are typically resolved directly by the compiler
  without generating relocation items, we can assume that the compiler uses a
  dedicated switch to generate a relocation item anyway, specifically to
  support transformations such as routine wrapping;
- `compute.lk`: Calls `foo` from the function `compute`;
- `wrap_foo.lk`: Contains the definition of the wrapper `wrap_foo` and calls
  `real_foo` from the wrapper itself.

The idea is to rename the symbol corresponding to the original implementation
from `foo` to `real_foo` (so that the wrapper can still invoke it), while
redirecting all existing symbol-based and segment-based relocations targeting
`foo` to `wrap_foo`. As a result, every call that originally reached `foo`
will now reach the wrapper instead.

We achieve this by adding the switch:

```text
-w foo
```

to the linker command line.

The command to use is:

```bash
python ./link.py -byteorder little -out ./ch08_loading_overlays/outWrapObj.lk -objs ./ch08_loading_overlays/wrapObjs/program.lk ./ch08_loading_overlays/wrapObjs/util.lk ./ch08_loading_overlays/wrapObjs/compute.lk ./ch08_loading_overlays/wrapObjs/wrap_foo.lk -slibs ./ch06_libraries/filelib -w foo
```

To inspect the generated executable:

```bash
python ./objinfo.py ./ch08_loading_overlays/outWrapObj.lk
```

## Verifying the result

To verify that the wrapping process succeeded, inspect the linked object
by using the previous commands.

Every call site that originally referred to `foo` should now contain the
address of `wrap_foo`. This includes both symbol-based relocations and the
segment-based relocation generated for the call performed by `helper` inside
`util.lk`.

The latter is particularly important: if the linker only rewrote
symbol-based references, the call inside `helper` would continue to invoke
the original implementation directly, bypassing the wrapper entirely.
Inspecting the linked output confirms that this relocation has also been
redirected to `wrap_foo`.

The wrapper routine itself still contains a call to the original
implementation, now renamed internally by the linker, so that execution
follows the path:

```text
caller -> wrap_foo -> real_foo
```

rather than:

```text
caller -> foo
```

This is precisely the behavior expected from a routine wrapping mechanism.


# Project 8.2 - Routine wrapping with an external tool

This time we will proceed as we did for Project 8.1, but we apply
the wrapping during a preliminary phase that is separate from the
linking process. This simulates the scenario in which we do not have
access to the linker's source code and a third-party tool must be
developed to perform the transformation.

Unlike the `-w` functionality, we intentionally keep the logic simple:
the tool operates on a single routine and a single object file at a
time, rather than supporting multiple objects and multiple symbols
simultaneously. Since the tool modifies object files in place, we first
create copies of the original files in the `wrappedObjs/` directory and
perform the transformation on those copies.

Execute the following commands:

```bash
cp -r ./ch08_loading_overlays/wrapObjs/ ./ch08_loading_overlays/wrappedObjs/

python ./wrap_routine.py foo ./ch08_loading_overlays/wrappedObjs/program.lk little
python ./wrap_routine.py foo ./ch08_loading_overlays/wrappedObjs/compute.lk little
python ./wrap_routine.py foo ./ch08_loading_overlays/wrappedObjs/util.lk little
```

We can then proceed to linking the transformed object files, this time
without using the `-w` switch:

```bash
python ./link.py -byteorder little -out ./ch08_loading_overlays/outWrapObj2.lk -objs ./ch08_loading_overlays/wrappedObjs/program.lk ./ch08_loading_overlays/wrappedObjs/util.lk ./ch08_loading_overlays/wrappedObjs/compute.lk ./ch08_loading_overlays/wrappedObjs/wrap_foo.lk -slibs ./ch06_libraries/filelib
```

## Verifying the result

Inspect the generated executable with:

```bash
python ./objinfo.py ./ch08_loading_overlays/outWrapObj2.lk
```

If we compare `outWrapObj2.lk` with the linked object
`outWrapObj.lk` produced in Project 8.1, we can see that the result
is identical. This demonstrates that routine wrapping can be
implemented either within the linker itself or as a preprocessing step
that operates directly on object files before the linking phase.

# Project 8.3 - PIC (Position Independent Code) support

Just like we did on Chapter 7's README, we will describe practical examples,
leaving the implementation details to be described by source code files
and the comments included within it.

Also, we will focus on the new relocation types associated with PIC code,
ignoring the other ones which we already described in Chapter 7.

Also, notice that there aren't any absolute (`A4` and `AS4`) relocations:
although they can still be used, they would defeat the purpose of PIC code,
since `ER4` relocation entries would have to be generated for them in
the linked executable, making the code sections relocatable as well and
therefore non-sharable (more on that later).


First off, link the PIC executable that we will use as an example and
print its information:

```bash
python ./link.py -byteorder little -out ./ch08_loading_overlays/outPIC.lk -objs ./ch08_loading_overlays/picObjs/program.lk ./ch08_loading_overlays/picObjs/compute.lk ./ch08_loading_overlays/picObjs/util.lk

python ./objinfo.py ./ch08_loading_overlays/outPIC.lk
```

## Global Address Table (GOT)

The `.got` segment is relocated at global address `0x2000`, and contains the
following 3 entries:

| Symbol    | Offset  | Address | Value   |
|-----------|---------|---------|---------|
| fname     | 0       | 0x2000  | 0x2034  |
| count     | 4       | 0x2004  | 0x2010  |
| buf       | 8       | 0x2008  | 0x2014  |


## Objects and symbols global addresses
As for the objects and their defined symbols, their relocated addresses are
as follows (note that each object's relocation address corresponds to the
one of the first symbol it defines):

### program.lk

| Symbol    | Address | Segment |
|-----------|---------|---------|
| main      | 0x1000  | .text   |
| usage     | 0x1010  | .text   |
| buf       | 0x2014  | .bss    |

### compute.lk

| Symbol    | Address | Segment |
|-----------|---------|---------|
| compute   | 0x1040  | .text   |

### util.lk

| Symbol    | Address | Segment               |
|-----------|---------|-----------------------|
| helper    | 0x1078  | .text                 |
| foo       | 0x109C  | .text                 |
| num_files | 0x200C  | .data                 |
| count     | 0x2010  | .data                 |
| fname     | 0x2034  | .bss (common block)   |


## PIC Relocations

We'll now describe how PIC relocations operate, providing an example
for each relocation type.

### GA4 (GOT Address)
This is an EIP/PC-relative relocation that stores the distance between the GOT
and the next instruction to execute. By adding the address of that instruction
at runtime, we can recover the GOT's global address.

Let's consider the `GA4` relocation in object `util.lk` at offset `0x10`:
we have that

```text
  GOTglobalAddr = 0x2000

  relocationSiteAddr =
  textSegGlobalAddr + relocSiteOffset =
  0x1078 + 0x10 =
  0x1088

  relocatedValue =
  GOTglobalAddr - (relocationSiteAddr + 0x4) =
  0x2000 - (0x1088 + 0x4) = 
  0x2000 - 0x108C = 
  0xF74
```

If we examine the `objinfo.py` output at offset `0x1088`, we can see the
value `0xF74` in a 4-bytes little-endian representation, as expected.


### GP4 (Pointer to GOT Entry)
This is used to access a symbol defined in another module, by retrieving
the symbol's offset inside the GOT and use it as a displacement with the
GOT address that was retrieved by a previous `GA4 + nextInstrAddr`
instruction sequence.

Once the GOT entry's global address has been obtained, it can be dereferenced
to obtain the pointer to the desired variable/symbol, which can be further
dereferenced to access its value.

Its C pseudocode could be (assuming `GOT` is declared as `unsigned char[]`,
since offsets are byte-based):
```C
int *countPtr = *(int**)&GOT[count_GP4_offset]
int countValue = *countPtr
```

Or, more concisely:
```C
int countValue = **(int**)&GOT[count_GP4_offset]
```

As an example, let's consider the `GP4` relocation in object `compute.lk`
at offset `0x24`, that retrieves the pointer to the symbol `count` defined
in `util.lk`; we have that

```text
relocationSiteAddr = 0x1040 + 0x24 = 0x1064

countGOToffset = 0x4
```
If we examine the `objinfo.py` output at offset `0x1064`, we can read the
value `0x4` in a 4-bytes little-endian representation, as expected.


## GR4 (GOT-relative addressing)

This relocation scheme is employed to access a variable defined in a segment
contained within the same object as the relocation item itself (which does
not entirely reflect how GOT-relative addressing is typically implemented in
real systems, but is the approach proposed by Levine's project specifications).
The idea is that, instead of double-dereferencing a symbol through a GOT entry
via a `GP4` relocation, we can refer to the variable through a displacement from
the GOT address, reducing the operation to a single dereference.

Its C pseudocode could be (still assuming `GOT` is declared as
`unsigned char[]`):
```C
int countValue = *(int*)&GOT[count_GR4_offset]
```

In our toy project, this relocation type is segment-based (and also the only
PIC relocation type that makes use of the addend defined at the relocation
site before linking).

As an example, consider the `GR4` relocation in `util.lk`, offset `0x2F` that
references the  variable `count` (this can be inferred by examining
`util.lk` with `objinfo.py` and seeing that the relocation site contains the
addend `0x4` in a 4-bytes little-endian representation, which is the offset
of `count` within `util.lk`'s `.data` segment).

We have that

```text
relocationSiteAddr = 0x1078 + 0x2F = 0x10A7
GOTglobalAddr = 0x2000
count_globalOffset = 0x2010
```
So we expect the 4 bytes at offset relocationSiteAddr to contain
the value `0x2010 - 0x2000 = 0x10`:

```text
util_dataSegGlobalOffset = 0x200C
addend = 0x4

relocatedValue =
(util_dataSegGlobalOffset - GOTglobalAddr ) + addend =
(0x200C - 0x2000) + 0x4 =
0x10
```

As expected.


### ER4 (Executable Relocation)

An ER4 entry identifies a 4-byte absolute address that must be adjusted
when a position-independent executable is loaded at a different base
address. This linker creates ER4 entries for A4 and AS4 relocations, and
for GOT entries written through GP4 relocations. Relative relocations do
not require ER4 entries because their values remain valid when the
relevant locations move together.

We omitted A4 and AS4 relocations from the example `.lk` objects to
simulate a PIC scenario in which code sections do not need to be
relocated.

Their purpose is to store the offsets from the start address of the executable
to allow the loader to adjust the indicated values from the nominal start
address to the real load address where the exe has been loaded; this is done
by simply adding to each `ER4`'s `loc` value the real load address, and adding the
difference between the real load address and the nominal start address:

```C
void* adjustment = loadAddr - startAddr
void** relocSitePtr = loadAddr + locER4
*relocSitePtr = *relocSitePtr + adjustment
```

If we examine the executable `outPIC.lk`, we can see that there are 3 `ER4`
entries (each pointing to an entry in the GOT) which allow the loader to
relocate the GOT table.

To make things clearer, `outPIC.lk` has the nominal start address `0x1000`.
Suppose the loader decides to load it at the real address `0x3000` instead;
the loader computes
```text
adjustment =
loadAddr - startAddr =
0x3000 - 0x1000 =
0x2000
```
Then, it reads the `ER4` entries, adds to each entry the real address
to obtain the address of the entry to relocate (e.g. for the 2nd `ER4` entry,
`addr = 0x1004 + 0x3000 = 0x4004`) and modifies the GOT table as follows:

| Symbol    | Offset  | Initial Value  | New Value  
|-----------|---------|----------------|--------------------------
| fname     | 0       |  0x2034        | 0x2034 + 0x2000 = 0x4034
| count     | 4       |  0x2010        | 0x2010 + 0x2000 = 0x4010
| buf       | 8       |  0x2014        | 0x2014 + 0x2000 = 0x4014


### What about U2 and L2?

Theoretically, the 16 bit relocation entries `U2` and `L2` should have to be
relocated as well if they're encountered inside a PIC context, perhaps by
introducing a `ER2` relocation entry; however, since chapter 8's project
specifications don't mention them at all (and also to not overcomplicate
the project), we'll just raise an exception if either of them is encountered
when linking a PIC executable and move on.