# Chapter 6 project - Libraries

Open a terminal positioned in this project's `src/` folder.

## Creating static libraries — examples

### Directory (IBM-like) library

Create library `dirlib` from the object files inside `lib_objs/`:

```bash
python -m linklib.staticlib.lib_build.dirlib_create ./ch06_libraries/dirlib ./ch06_libraries/lib_objs
```

Add object file `prg_objs/program.lk` to `dirlib`:

```bash
python -m linklib.staticlib.lib_build.dirlib_add ch06_libraries/dirlib ./ch06_libraries/prg_objs/program.lk
```

Replace object `dirlib/main` (corresponding to `prg_objs/program.lk`) with `prg_objs/util.lk`:

```bash
python -m linklib.staticlib.lib_build.dirlib_replace ch06_libraries/dirlib main ./ch06_libraries/prg_objs/util.lk
```

Delete object `dirlib/helper` (corresponding to `prg_objs/util.lk`):

```bash
python -m linklib.staticlib.lib_build.dirlib_delete ch06_libraries/dirlib helper
```

### File (a.out-like) library

Create library `filelib` from the object files inside `lib_objs/`:

```bash
python -m linklib.staticlib.lib_build.filelib_create ch06_libraries/filelib ./ch06_libraries/lib_objs/
```

Add object file `prg_objs/program.lk` to `filelib`:

```bash
python -m linklib.staticlib.lib_build.filelib_add ch06_libraries/filelib ./ch06_libraries/prg_objs/program.lk
```
Replace filelib object `#8` (corresponding to `prg_objs/program.lk`) with `prg_objs/util.lk`:

```bash
python -m linklib.staticlib.lib_build.filelib_replace ch06_libraries/filelib 8 ./ch06_libraries/prg_objs/util.lk
```

Delete filelib object `#8` (corresponding to `prg_objs/util.lk`):

```bash
python -m linklib.staticlib.lib_build.filelib_delete ch06_libraries/filelib 8
```

## Linking with static libraries — examples

In the following examples we'll show how to link with static libraries,
using the two libraries we created above.

Note that we are just using a single library in our examples, but the linker
supports multiple libraries as well.

### Linking with directory libraries

```bash
python ./link.py -byteorder little -out ./ch06_libraries/outObjDirlib.lk -objs ./ch06_libraries/prg_objs/program.lk ./ch06_libraries/prg_objs/io_test.lk ./ch06_libraries/prg_objs/compute.lk ./ch06_libraries/prg_objs/time_test.lk ./ch06_libraries/prg_objs/util.lk -slibs ./ch06_libraries/dirlib
```

### Linking with file libraries

```bash
python ./link.py -byteorder little -out ./ch06_libraries/outObjFilelib.lk -objs ./ch06_libraries/prg_objs/program.lk ./ch06_libraries/prg_objs/io_test.lk ./ch06_libraries/prg_objs/compute.lk ./ch06_libraries/prg_objs/time_test.lk ./ch06_libraries/prg_objs/util.lk -slibs ./ch06_libraries/filelib
```