# Chapter 9 Project - (Static) Shared Libraries

We will now showcase the functionality added to the linker to satisfy the
project's requirements for Chapter 9: supporting **static shared libraries**,
an obsolete library sharing mechanism where a library was shared by:

- Linking the library components/objects into a single object/executable file
format that will always be loaded at a fixed address, without any unresolved
symbols or relocations (if the library refers to components from other
libraries, the stubs of the libraries it depends on must be provided to the
linker to resolve those symbols / relocations);

- Creating a **stub library** that defines the **library name**, the **library
dependencies**, the **original library objects with only the symbols**, and the
**list of defined symbols**; the defined symbols will be converted to absolute,
i.e. they contain the absolute value of the routine / data item of the linked
library, whereas the undefined symbols are kept as they are to allow the linker
to track the effective dependencies.
For instance, suppose `program.lk` depends on `libA.lk`, which in turn depends
on `libB.lk`. By keeping the undefined symbols in the stub objects, the linker
can reconstruct the dependency graph while resolving symbols. If a routine
imported from `libA.lk` depends on another routine provided by `libB.lk`, the
linker will discover this dependency through the undefined symbols recorded in
`libA.stub`, and will therefore record both libraries as required by the
executable. Conversely, if none of the imported routines from `libA.lk`
ultimately require symbols from `libB.lk`, the dependency on `libB.lk` can be
ignored.

# Project organization
We created some example files in `ch09_staticSharedLibs/` to test a scenario
where the executable `ssExe.lk` depends on the static shared library `graphics`,
which in turn depends on the static shared library `libc`; more concisely,
the dependency chain is
```text
ssExe -> graphics -> libc
```

# Project 9.1 - Creating the static shared libraries
Let's start by creating the static shared libraries `libc` and `graphics`.

As usual, open a terminal positioned in this project's `src/` folder before
entering the commands presented in the sections below.


## Creating static libraries
In our toy linker, static shared libraries are created starting from the static
libraries we introduced in Chapter 6, so let's create them first in the folder
`ch09_staticSharedLibs/slibs` starting from the `.lk` object files contained
in the folder `ch09_staticSharedLibs/slibs/lib_objs`:

```bash
python -m linklib.staticlib.lib_build.filelib_create ./ch09_staticSharedLibs/slibs/libc ./ch09_staticSharedLibs/slibs/lib_objs/libc

python -m linklib.staticlib.lib_build.filelib_create ./ch09_staticSharedLibs/slibs/graphics ./ch09_staticSharedLibs/slibs/lib_objs/graphics
```

## Creating static shared libraries
Once we have the static libraries, we can use them to create the static shared
libraries; note that `graphics` depends on `libc`, so `libc` must be created
first so that we can give the linker `libc`'s stub when creating `graphics`.

In the example below, we're linking `libc` at the start address `0x8000`, and
`graphics` at the start address `0x10000`; note that the linker does not
perform any boundary check, so the start addresses must be carefully chosen
to make sure the static shared libraries and the executable depending on them
don't overlap with each other.

Also, when specifying `-type sslib`, the parameter after `-out` must be a
**name** rather than a full path, since the static shared libraries and stubs
are always saved in the folder `ch09_staticSharedLibs/sslibs` to simplify their
retrieval from the linker (and the hypothetical loader that loads executables
depending on static shared libraries); if a full path is specified after
`-out` (as we do when we have `-type exe`), the linker strips it from the path
and the file extension and considers only the file name anyway.

```bash
python ./link.py -type sslib -out libc -slibs ./ch09_staticSharedLibs/slibs/libc -startaddr 8000

python ./link.py -type sslib -out graphics -slibs ./ch09_staticSharedLibs/slibs/graphics -sslibs libc -startaddr 10000
```

As a brief example, let's open with a text editor the file
`ch09_staticSharedLibs/slibs/lib_objs/graphics/image.lk` and consider the
function `decode` as an example: we can see that it contains an absolute
relocation site referring to symbol `malloc`, defined by the library `libc`.

Let's examine the linked library `libc.lk`:
```bash
python ./objinfo.py ./ch09_staticSharedLibs/sslibs/libc.lk
```
We can see that `malloc` has been relocated to offset `0x80A8` (see the
ASCII representation of the `.text` segment's hex view).

Now, let's examine the linked library `graphics.lk`:
```bash
python ./objinfo.py ./ch09_staticSharedLibs/sslibs/graphics.lk
```

`decode`'s relocation site referring to `malloc` has been relocated to
offset `0x10052`, and we can see that it contains the little-endian
4-byte representation of `malloc`'s offset `0x80A8`, as expected.

`graphics`'s dependency on `libc` has been registered on the header
of `graphics`'s stub library, located in
`ch09_staticSharedLibs/sslibs/graphics.stub`.

# Project 9.2 - Linking an executable with static shared libraries

We're now ready to link the executable that depends on the static
shared libraries we previously created:

```bash
python ./link.py -type exe -out ./ch09_staticSharedLibs/ssExe.lk -sslibs graphics -objs ./ch09_staticSharedLibs/prg_objs/program.lk ./ch09_staticSharedLibs/prg_objs/viewer.lk
```

Note how we're only specifying `graphics` after the `-sslibs` parameter: the
linker can infer from `graphics.stub` that `libc` is also needed, and will
specify in `ssExe.lk`'s `.libs` segment that `libc` is also needed.

Also, we haven't specified the parameter `-startaddr`, which means that the
linked executable is linked at the default start address `0x1000`, which is
fine since it doesn't overlap with neither of the two static shared libraries
it depends on.

Let's now examine `ssExe.lk`:

```bash
python ./objinfo.py ./ch09_staticSharedLibs/ssExe.lk
```

We'll omit checking that the relocation sites point to the referred routines
and/or data present in the static shared libraries, since the process is
identical to the one shown in the example for Project 9.1; if the reader
is interested, he's invited to check on his own as an exercise.

Another thing we can observe, though, is that unlike the previous executables
we have linked so far, `ssExe.lk` contains:

- A new segment `.lib`, whose data contains the names of the static shared
libraries it depends on (`libc` and `graphics`), separated by a `\0` byte
and ending with three `\0` bytes. The project specifications require two
terminating null bytes; the extra null byte is a consequence of the linker's
word-alignment of segment sizes.
- A new absolute symbol `_SHARED_LIBRARIES` pointing to `.lib`'s data address;
this allows the loader's startup routine to locate the static shared
libraries the executable depends on, and load them before proceeding with the
executable's normal execution.  Usually, the startup routine is embedded
inside the executable, but to keep our life simple we can hypothesize that in
our case it is implemented inside the loader instead.