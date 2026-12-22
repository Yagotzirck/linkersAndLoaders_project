# Chapter 11 Project - Advanced Techniques (Garbage Collection)

The goal of this chapter's project is to add a garbage collector to the linker;
that is, a functionality that excludes from the final linked executable any
segments that cannot be reached, directly or indirectly, from the segment
containing the program's entry point.

To test this functionality, I created 3 object files in the subdirectory
`prg_objs/` that contain a set of segments resembling the following
dependency graph:

![GC Dependency Graph](./ch11_dependencyGraph.svg)

Starting from `.text1` (the segment containing the entry point), the
segments `.bss1`, `.text5`, `.text6` and `.text9` cannot be reached,
either directly or indirectly, and therefore must be discarded.

The garbage collector determines segment dependencies by examining relocation
entries, which may point directly to another segment or to a symbol that,
in turn, points to another segment.

As usual, we'll leave the implementation details to the source code,
focusing instead on demonstrating the functionality. Those interested
can examine `linklib/garbagecollector/garbagecollector.py`.

Let's proceed by linking the example object files into the output file
`outGC.lk` (notice the option `-gcentryseg .text1` that specifies
the segment containing the program's entry point):

```bash
python ./link.py -out ./ch11_advancedTechniques/outGC.lk -gcentryseg .text1 -objs ./ch11_advancedTechniques/prg_objs/obj1.lk ./ch11_advancedTechniques/prg_objs/obj2.lk ./ch11_advancedTechniques/prg_objs/obj3.lk
```

If we explore the output:
```bash
python ./objinfo.py ./ch11_advancedTechniques/outGC.lk  
```

We can see that the segments we mentioned above have indeed been removed
from the linked executable, as expected.