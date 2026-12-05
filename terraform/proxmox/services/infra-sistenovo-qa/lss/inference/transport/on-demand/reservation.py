"""Shared on-disk reservation and supervisor journal primitives."""

import fcntl
import json
import os
import tempfile
from contextlib import contextmanager

PROFILE = "ct630/lss-qa/gemma-4-26b"
MIN_AVAILABLE_KIB = 22_020_096
LEASE_SECONDS = 420


class Busy(Exception):
    """The cooperating admission lock is already owned."""


@contextmanager
def locked(path):
    with path.open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Busy from None
        yield stream.fileno()


def read_state(path):
    try:
        with path.open() as stream:
            return json.load(stream)
    except FileNotFoundError:
        return None


def write_state(path, state):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".state-")
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(state, stream, separators=(",", ":"), allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)
