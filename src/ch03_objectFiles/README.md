# Chapter 3 Project - Object Files

In chapter 3's project exercise, the goal is to build the infrastructure
required to read the `.lk` object-file format described in the book, serialize
it back to disk, and verify that the resulting file is semantically equivalent
to the original.

The input file used for testing is `testObj.lk`; after parsing and
re-serializing it, the resulting file is written to `outTestObj.lk`.

Open a terminal positioned in this project's `src/` folder and enter the
following command:

```bash
python -m ch03_objectFiles.ch03_main
```

By inspecting the console output, or by directly comparing the two `.lk` files,
we can verify that `outTestObj.lk` is semantically equialent to `testObj.lk`,
demonstrating that reading and writing the object format preserves
all information.