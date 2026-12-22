import sys

from linklib.object.object import Object
from linklib.object.obj_exceptions import ObjectError

# Keep in mind that our working directory is
# the "src/" base dir
in_file = 'ch03_objectFiles/testObj.lk'
out_file = 'ch03_objectFiles/outTestObj.lk'

try:
    of = Object.readFromFilename(in_file)
except ObjectError as exc:
    print(exc, file=sys.stderr)
else:
    print(of)
    # save to another file
    of.save_file(out_file)

    print(3 * '\n')
    print(80 * '=')
    print("Reading the saved file for testing purposes")
    print(80 * '=')
    try:
        of2 = Object.readFromFilename(out_file)
    except ObjectError as exc:
        print(exc, file=sys.stderr)
    else:
        print(of2)