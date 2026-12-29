import pytest

from octoprint_power_panic.end_gcode import is_harmless, nothing_left


@pytest.mark.parametrize(
    "line",
    ["", "  ", "; G1 X1", "G4", "G4 S0", "M84 ; G1 X1", "m104 s0", "M73 P100 R0", "M702 C"],
)
def test_harmless_lines(line):
    assert is_harmless(line)


@pytest.mark.parametrize(
    "line",
    ["G1 X1", "G28", "T0", "G4 S30", "M109 S200", "M600", "END_PRINT", "@pause", "M7020", "G1X5"],
)
def test_anything_else_is_not(line):
    assert not is_harmless(line)


def test_nothing_left_starts_at_the_position(tmp_path):
    path = tmp_path / "part.gcode"
    path.write_bytes(b"G1 X1\r\nM702 C\r\nG4 ; wait\r\nM84\r\n; caf\xe9\r\n")
    assert nothing_left(path, 7)
    assert not nothing_left(path, 0)
