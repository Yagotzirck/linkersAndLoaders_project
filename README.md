# linkersAndLoaders_project

A Python implementation of the toy linker project proposed in John R. Levine's
book **Linkers and Loaders** (1999).

This project was developed as a learning exercise to better understand the
internal structure of linkers, object files, relocation, symbol resolution,
libraries, and executable generation.

# Organization
Starting from the `src/` directory, the project is organized as follows:

## Python scripts (callable from the command line)
- **link.py**: A command-line interface exposing the vast majority of the
linker's functionality; call it without any arguments
(e.g. `python ./link.py`) to see a list of available options.

- **objinfo.py**: Shows information about one or more `.lk` object files,
such as segments, symbols, relocations, and a hex view for each segment's data.

- **wrap_routine.py**: This is part of Chapter 8's project specifications, and
the whole context is better explained in the README file inside the folder
`ch08_loading_overlays/`. 

- **rtbinder.py**: Part of Chapter 10's project specifications; the whole
context is better explained in the README file inside the folder
`ch10_dynLinkLoad`.

## `linklib/` folder
Contains the linker's core implementation, including object-file parsing,
segment allocation, symbol resolution, relocation handling,
and library management.

## `ch##_*/` folders
These folders contain a `README.md` file describing how the project's
specifications for that chapter have been satisfied, as well as the supporting
object files used to verify the implementation against that chapter's
requirements.

Note that:
- The first folder starts from Chapter 3, since that's the chapter where the
linker project is introduced in the book;

- The folder for Chapter 5 is missing, since project requirements in that
chapter expand the requirements from Chapter 4; therefore,
`ch04_storageAllocation/` satisfies requirements for both Chapter 4 and Chapter 5.