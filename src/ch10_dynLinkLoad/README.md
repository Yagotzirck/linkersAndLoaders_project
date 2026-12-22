# Chapter 10 Project - Dynamic Linking and Loading

The goal of this chapter's project is to:
- Create dynamic shared libraries and executables that
depend on them (Project 10.1);
- Write a runtime binder that loads an executable depending on dynamic
shared libraries, loading all the library dependencies as well as the
transitive dependencies (i.e., libraries depending on other libraries),
resolving the imported symbols and applying the associated relocations in
the process (Project 10.2).

## Project organization

We'll use the readapted object files we employed in chapter 9, with the following
dependency chain:
```text
dsExe -> graphics -> libc
```

The main difference is that references to imported symbols within the
libraries have been converted to `GP4` relocations, allowing the `.text`
segments to remain read-only.

As for `dsExe`, we left `AS4` and `RS4` relocations since in our model,
executables are assumed to remain at their link-time address (and also to test
`AS4` and `RS4` relocations at load time, as written in the project's
specifications): this doesn't entirely reflect how UNIX dynamic addresses are
resolved (even executables have their own GOT and PLT tables rather than
directly relocating the `.text` segment), but they could be replaced with `GP4`
in a later moment anyway if a more "realistic" scenario is desired.

Moreover, in order to make dynamic shared libraries look more "realistic",
there should be a `GA4` relocation entry at a location that comes before
`GP4` and `GR4` relocations in each routine, since the GOT base address must be
known before any GOT-relative access can be performed; however, for the sake of
simplicity, `GA4` has not been placed in the vast majority of the shared library
routines (only one has been placed in `libc/io.lk` for the routine `open`).

# Project 10.1 - Creating the executable and dynamic shared libraries

Let's start creating the libraries and executable in the reverse order from the
one shown in the dependency chain above, so that the linker can verify that the
dependency libraries export the symbols that may be required at load time by the
library or executable being built, while still leaving the actual symbol binding
to the runtime binder, rather than leaving them undefined and trusting that the
specified libs will solve them.

In a similar fashion to chapter 9's static shared libraries, dynamic shared
libraries are saved in the default directory `ch10_dynLinkLoad/dslibs`, to
facilitate their search and retrieval by the linker and runtime binder.

Also:
- The executable `dsExe.lk` is assigned the default load address `0x1000`;

- As for the dynamic shared libraries, `graphics.lk` is assigned the load
address `0x7000`, whereas `libc.lk` is assigned the load address `0x8000`:
this is done on purpose to test that the runtime binder correctly relocates
overlapping libraries to the next nearest multiple of the page size
(default `0x1000`).

Without further ado, let's create the libraries and the executable:

Create library `libc`:
```bash
python ./link.py -type dslib -out libc -startaddr 8000 -objs ./ch10_dynLinkLoad/lib_objs/libc/errno.lk ./ch10_dynLinkLoad/lib_objs/libc/io.lk ./ch10_dynLinkLoad/lib_objs/libc/math.lk ./ch10_dynLinkLoad/lib_objs/libc/stdio.lk ./ch10_dynLinkLoad/lib_objs/libc/stdlib.lk ./ch10_dynLinkLoad/lib_objs/libc/string.lk ./ch10_dynLinkLoad/lib_objs/libc/time.lk
```

Create library `graphics`:
```bash
python ./link.py -type dslib -out graphics -startaddr 7000 -dslibs libc -objs ./ch10_dynLinkLoad/lib_objs/graphics/graphics.lk ./ch10_dynLinkLoad/lib_objs/graphics/image.lk ./ch10_dynLinkLoad/lib_objs/graphics/resource.lk
```

Create executable `dsExe`:
```bash
python ./link.py -type exe -out ./ch10_dynLinkLoad/dsExe.lk -dslibs graphics -objs ./ch10_dynLinkLoad/prg_objs/program.lk ./ch10_dynLinkLoad/prg_objs/viewer.lk
```

If we examine the output files with `objinfo.py`, we can see that:

- In `dsExe.lk`, the imported symbols (i.e. symbols not internally resolved
by the provided input objects) as well as the relocations associated to each
imported symbol are preserved, leaving them to be applied at load time.
Of course, the offsets and segment references for each symbol and relocation
are readjusted to reflect the addressed location in the new linked object;

- In the shared libraries `graphics.lk` and `libc.lk`, what has been said about
`dsExe.lk` still applies; moreover, the exported (i.e., defined) symbols are
also preserved to allow the runtime binder to import them in the executable
and/or libraries importing them.
As for the `GP4` relocations associated to imported symbols, they are first
resolved so that the `.text` segment addresses the GOT slot associated to a
given symbol, and each `GP4` relocation is subsequently converted to an `AS4`
relocation addressing the assigned GOT slot so that the runtime binder can
place the resolved symbol's address in there at load time;

- `libc.lk` contains `ER4` relocations, whereas `graphics.lk` does not.
This is because `libc.lk` has no external dependencies: all the symbols
referenced by its GOT entries are resolved during linking, so the resulting
absolute addresses stored in the GOT must be adjusted if the library is
loaded at an address different from its nominal base address.
By contrast, the GOT entries in `graphics.lk` correspond to symbols imported
from `libc.lk`, with no entry corresponding to any internal symbol resolved
during linking. Since their addresses are not known until load time, the
linker does not emit `ER4` relocations for them. Instead, they are left as
runtime `AS4` relocations targeting the corresponding GOT slots, allowing
the runtime binder to resolve them once all dependent libraries have been
loaded.

# Project 10.2 - Implementing and testing the runtime binder
We are now left with testing the executable and libraries we created in
Project 10.1 with our runtime binder. We have implemented it so that:

- The executable is always loaded first at its nominal start address, with no
relocation applied to it whatsoever;

- Each library is loaded such that if its logical address space doesn't
overlap with any previously loaded objects (the executable or other libraries)
then it is loaded at its logical start address; otherwise, it's loaded
after the biggest address occupied by any of the previously loaded objects,
page-aligned (we are using the default page size `0x1000`).

Without further ado, let's examine the runtime binder's output:

```bash
python ./rtbinder.py ./ch10_dynLinkLoad/dsExe.lk
```

We can see how the executable `dsExe.lk` is loaded at its nominal start address
`0x1000` (notice that for each segment, `logicalAddr == relocatedAddr`); the
same applies for the library `graphics.lk`, loaded at its nominal start address
`0x7000`.

However, `libc.lk`'s nominal address space overlaps with `graphics.lk`'s already
assigned address space, therefore it must be relocated; the first free address
coming after the biggest occupied address in the executable's global address
space is right after `graphics.lk`' .data segment, i.e. 
```text
dataSegAddr + dataSegSize =
0x8018 + 0x8 =
0x8020
```

As we said above, objects are always loaded at a page-aligned boundary, and we
used the default page size value `0x1000`; since the nearest multiple of
`0x1000` coming after `0x8020` is `0x9000`, `libc.lk` is relocated there,
as the runtime binder's output testifies.

The rest of the output just shows how the defined symbols' values (and this
can especially be observed from the absolute values) are correctly adjusted
to match the objects' relocated addresses, and how relocations are correctly
applied; since we already showed in previous chapters how to examine the
segments' data to confirm it, repeating it once again would be redundant.