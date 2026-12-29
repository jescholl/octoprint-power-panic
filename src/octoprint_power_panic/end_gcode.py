"""Tell whether what is left of a G-code file still does anything to the print.

A printer can get stuck in a file's end G-code, e.g. on a filament unload that failed. The host
still sees a running print, although the part is done. Only commands known to be harmless count
as "nothing left": a move, a tool change, a wait or anything unknown (a macro, for example) means
the print is still going.
"""

import re

COMMAND = re.compile(r"([A-Z]\d+(?:\.\d+)?)(?![\d.])(.*)")

HARMLESS = frozenset(
    # units, positioning modes, setting the position
    "G21 G90 G91 G92 "
    # steppers off, progress, extruder modes
    "M18 M84 M73 M82 M83 "
    # heater targets (without waiting) and fans
    "M104 M140 M141 M106 M107 "
    # reports, messages, sounds
    "M105 M114 M115 M117 M118 M155 M300 "
    # limits, flow, linear advance, motor current
    "M200 M201 M203 M204 M205 M220 M221 M900 M907 "
    # wait for moves to finish, object labels, filament unload
    "M400 M486 M702".split()
)


def is_harmless(line):
    """True for a blank line, a comment, or a command that neither moves, prints nor waits."""
    command = line.split(";", 1)[0].strip().upper()
    if not command:
        return True
    match = COMMAND.fullmatch(command)
    if not match:
        return False
    code, parameters = match.groups()
    if code == "G4":
        # Without a time it only waits for the moves already sent.
        return re.search("[1-9]", parameters) is None
    return code in HARMLESS


def nothing_left(path, pos):
    """True if the file has only harmless commands from byte ``pos`` on. Stops at the first other."""
    with open(path, "rb") as f:
        f.seek(pos)
        return all(is_harmless(line.decode("utf-8", "replace")) for line in f)
