"""Check every path component before following a local file or creating its parent."""
import os
from pathlib import Path
import stat


def lokal(pfad):
    pfad = Path(pfad)
    if not pfad.is_absolute() or ".." in pfad.parts:
        raise ValueError("local")
    if os.name == "nt":
        import ctypes
        if (len(pfad.drive) != 2 or pfad.drive[1] != ":" or
                any(":" in part or part.endswith((" ", ".")) or Path(part).is_reserved()
                    for part in pfad.parts[1:]) or
                ctypes.windll.kernel32.GetDriveTypeW(pfad.anchor) not in (2, 3)):
            raise ValueError("local")
    for part in (*reversed(pfad.parents), pfad):
        try:
            info = part.lstat()
        except FileNotFoundError:
            break
        if (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or
                (not stat.S_ISDIR(info.st_mode) and
                 (part != pfad or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))):
            raise ValueError("link")
    return pfad
