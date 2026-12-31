"""Paths to the package's directories.

Each function returns a directory, or the path of ``filename`` inside it when
one is given, as a ``pathlib.Path``.
"""

from pathlib import Path


def qualifyname(directoryname, filename=None):
    """Join ``filename`` to ``directoryname``, or return the directory if None."""
    directory = Path(directoryname)
    if filename is None:
        return directory
    return directory / filename


def code(filename=None):
    """The ``art_graph`` package directory, or a file in it."""
    return qualifyname(Path(__file__).parent.resolve(), filename)


def base(filename=None):
    """The repository root, or a file in it."""
    return qualifyname(code().parent, filename)


def data(filename=None):
    """The repository's ``data`` directory, or a file in it."""
    return qualifyname(base("data"), filename)


def tests(filename=None):
    """The tests directory, or a file in it."""
    return qualifyname(code("tests"), filename)


def test_data(filename=None):
    """The tests' ``test_data`` directory, or a file in it."""
    return qualifyname(tests("test_data"), filename)
