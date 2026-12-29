"""When a recovery must NOT be offered."""

import time

import pytest
from conftest import make_gcode


def settle(rig):
    time.sleep(2)
    return rig.status()["state"]


def test_completed_print_leaves_nothing(make_rig):
    rig = make_rig(auto_resume=True)
    rig.wait_operational()
    rig.upload_and_print("small.gcode", make_gcode(40))
    assert rig.wait_for(lambda: rig.job()["state"] == "Operational", 60)
    assert settle(rig) == "idle"
    rig.kill()
    rig.start()
    rig.wait_operational()
    assert settle(rig) == "idle"


@pytest.mark.parametrize("more_to_print", [False, True])
def test_switched_off_while_the_final_unload_is_stuck(make_rig, more_to_print):
    # PSU Control cuts power and disconnects; a pending recovery would block the next print.
    rig = make_rig(printer={"unload_fails": True})
    rig.wait_operational()
    end = b"M702 C\nG4 ; wait\nM104 S0\n"
    if more_to_print:
        end += b"G1 X5 Y5 E1\n"
    rig.upload_and_print("part.gcode", make_gcode(40).replace(b"M84\n", end + b"M84\n"))
    rig.wait_printed(40)
    time.sleep(2)
    assert rig.job()["state"] == "Printing"
    rig.api("POST", "/api/connection", json={"command": "disconnect"})
    assert rig.wait_for(lambda: rig.printer_state() in ("Closed", "Offline"), 30), rig.diagnostics()
    assert settle(rig) == ("waiting_for_printer" if more_to_print else "idle")


def test_cancelled_print_is_not_recovered(make_rig):
    rig = make_rig(auto_resume=True)
    rig.wait_operational()
    rig.upload_and_print("part.gcode", make_gcode(600))
    rig.wait_printed(100)
    rig.api("POST", "/api/job", json={"command": "cancel"})
    assert rig.wait_for(lambda: rig.job()["state"] == "Operational", 30)
    assert settle(rig) == "idle"


def test_printer_fault_is_never_recovered(make_rig):
    # Upstream PowerFailure restarted the print 58 ms after reconnecting from a
    # thermal runaway. This plugin must not.
    rig = make_rig(auto_resume=True, reconnect_interval_seconds=3)
    rig.wait_operational()
    rig.upload_and_print("part.gcode", make_gcode(600))
    rig.wait_printed(100)
    (rig.control / "fault").touch()
    assert rig.wait_for(lambda: rig.printer_state() not in ("Printing", "Operational"), 30)
    done = len(rig.executed_body())
    rig.api("POST", "/api/connection", json={"command": "connect", "port": "FAKEPRINTER"})
    rig.wait_operational()
    assert settle(rig) == "idle"
    time.sleep(3)
    assert len(rig.executed_body()) == done
