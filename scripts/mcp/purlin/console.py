"""What every command-line entry point does to its own output streams.

Purlin prints `→`, `▶`, `▼` and `─`. A Windows console hands Python cp1252,
which cannot encode any of them, so the first status table a run prints ends
the process with `UnicodeEncodeError: 'charmap' codec can't encode characters`
and no output at all. Reconfiguring the two streams to UTF-8 is the whole fix,
and it belongs in one place because eight entry points need it.

`line_buffering` is the second half of the same problem. Python block-buffers
stdout when it is not a terminal, so a hosted runner's log stays empty until
the buffer fills or the process exits. A run that is killed first prints
nothing at all and a reader cannot tell how far it got. A long-running entry
point asks for line buffering so its progress reaches the log as it happens.

A reader that stops early, as `head` does, closes the pipe. The program still
finishes what it was doing: a run records its results whether or not anyone
reads the rest of its lines.
"""

import os
import sys


def _outlive_the_reader(stream):
    """Send what `stream` writes nowhere once its reader has gone, in place of
    the `BrokenPipeError` that would stop the program."""
    try:
        number = stream.fileno()
        if hasattr(stream, 'purlin_outlives'):
            return
        stream.purlin_outlives = True
    except (AttributeError, ValueError, OSError):
        return

    def guarded(method):
        def call(*args):
            try:
                return method(*args)
            except BrokenPipeError:
                with open(os.devnull, 'w', encoding='utf-8') as nowhere:
                    os.dup2(nowhere.fileno(), number)
                return method(*args)
        return call

    stream.write = guarded(stream.write)
    stream.flush = guarded(stream.flush)


def force_utf8_stdio(line_buffering=False):
    """Reconfigure stdout and stderr to UTF-8, optionally line-buffered.

    Every stream that cannot be reconfigured is left alone: a caller that
    replaced `sys.stdout` with a plain object still works. Nothing here
    raises.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, 'reconfigure', None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError, OSError):
            continue
        if line_buffering:
            try:
                reconfigure(line_buffering=True)
            except (AttributeError, ValueError, OSError):
                pass
        _outlive_the_reader(stream)
