"""Paths to the package's directories.

Each function returns a directory, or the path of ``filename`` inside it when
one is given.
"""

import os


def qualifyname(directoryname, filename=None):
    """Join ``filename`` to ``directoryname``, or return the directory if None."""
    if filename is None:
        return directoryname
    return os.path.join(directoryname, filename)


def code(filename=None):
    """The ``art_graph`` package directory, or a file in it."""
    codepath = os.path.dirname(__file__)
    return qualifyname(codepath, filename)


def base(filename=None):
    """The repository root, or a file in it."""
    basepath = os.path.abspath(code(".."))
    return qualifyname(basepath, filename)


def data(filename=None):
    """The repository's ``data`` directory, or a file in it."""
    return qualifyname(base("data"), filename)


def tests(filename=None):
    """The tests directory, or a file in it."""
    return qualifyname(code("tests"), filename)


def test_data(filename=None):
    """The tests' ``test_data`` directory, or a file in it."""
    return qualifyname(tests("test_data"), filename)
