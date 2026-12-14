# -*- coding: utf-8 -*-
"""Minimal ``pathlib.Path`` compatible object for Python 2.

Only the subset used by GN Import/Export is implemented:
    Path("C:/temp"), path / name, as_posix(), is_file(), is_dir(),
    iterdir(), unlink(), rmdir(), mkdir(parents=True, exist_ok=True),
    name, stem, suffix, parent, str(path).

The class subclasses unicode on Python 2 (str on Python 3), so instances can be
passed directly to maya.cmds, shutil and os.path just like plain paths.
"""

import os
import errno

try:
    _STR_BASE = unicode
except NameError:
    _STR_BASE = str


def _to_text(value):
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return value


class Path(_STR_BASE):
    """A tiny pathlib.Path stand-in that is also a real string."""

    def __new__(cls, *parts):
        if not parts:
            value = u""
        else:
            value = os.path.join(*[_to_text(part) for part in parts])
        return super(Path, cls).__new__(cls, os.path.normpath(value))

    def __str__(self):
        # Python 2: Maya's cmds expect byte strings.
        if _STR_BASE is not str:
            return self.encode("utf-8")
        # Slicing a str subclass returns a plain str (avoid __str__ recursion).
        return self[:]

    def __unicode__(self):
        return self[:]

    def __repr__(self):
        return "Path({})".format(repr(self[:]))

    def __fspath__(self):
        return str(self)

    def as_posix(self):
        return self.replace("\\", "/")

    def __div__(self, other):
        return Path(self, other)

    __truediv__ = __div__

    @property
    def name(self):
        return os.path.basename(self)

    @property
    def suffix(self):
        return os.path.splitext(self.name)[1]

    @property
    def stem(self):
        name = self.name
        suffix = self.suffix
        return name[:-len(suffix)] if suffix and name.endswith(suffix) else name

    @property
    def parent(self):
        return Path(os.path.dirname(self))

    def exists(self):
        return os.path.exists(self)

    def is_file(self):
        return os.path.isfile(self)

    def is_dir(self):
        return os.path.isdir(self)

    def iterdir(self):
        for name in os.listdir(self):
            yield Path(os.path.join(self, name))

    def unlink(self):
        os.unlink(self)

    def rmdir(self):
        os.rmdir(self)

    def mkdir(self, parents=False, exist_ok=False):
        try:
            if parents:
                os.makedirs(self)
            else:
                os.mkdir(self)
        except OSError as exc:
            if not (exist_ok and exc.errno == errno.EEXIST and os.path.isdir(self)):
                raise
