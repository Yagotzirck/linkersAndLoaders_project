from linklib.linker.linker import Linker
from linklib.object.object import Object

# Keep in mind that our working directory is
# the "src/" base dir
in_files = (
    'ch04_storageAllocation/ch4main.lk',
    'ch04_storageAllocation/ch4calif.lk',
    'ch04_storageAllocation/ch4mass.lk',
    'ch04_storageAllocation/ch4newyork.lk'
)

out_file = 'ch04_storageAllocation/linkerOutObj.lk'

linker = Linker(in_files, out_file)
print(linker)

print("\n\nSaving the output object")
linker.link(saveToFile=True)

print("Reading the output object for testing purposes")
out_obj_read = Object.readFromFilename(out_file)
print(out_obj_read)