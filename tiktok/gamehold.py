"""Hold heavy work while the Game mode widget is holding work.

Rendering, encoding, speech, transcription, Blender, layout sweeps and test
runs fill every core for minutes. That can make a game on the same PC freeze
for seconds at a time. The PC's owner decides when work has to give way, with
the Game mode widget, so each of those steps first calls wait_while_held(),
which waits while the widget is holding work and returns once it lets go. An
open game alone never holds a step, because the widget may be off on purpose.
The check never interrupts a step that has already started. Buffer posting, stats
and reports never call it, so scheduled posts go out on time.

The widget keeps a record of the programs and jobs it is holding, and empties
it when it lets them go. The check only reads that record. A PC without the
widget has no record, so nothing waits there.

Set TIKTOK_GAME_HOLD=off to run without the check.
"""
import json
import os
import sys
import time
from pathlib import Path

POLL_SECONDS = 15.0


def record_path():
    """Where the widget writes what it is holding."""
    data = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    return data / "infinitary" / "game-mode" / "journal.json"


def widget_holds():
    """Whether the widget's record lists any program or job it is holding. A
    record that is missing or cannot be read counts as no hold: work must
    never wait on a widget that is not there."""
    try:
        record = json.loads(record_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(record, dict) and bool(record.get("procs") or record.get("jobs"))


def enabled():
    return os.environ.get("TIKTOK_GAME_HOLD", "").strip().lower() not in ("off", "0", "no", "false")


def wait_while_held(step, poll=POLL_SECONDS):
    """Wait while the widget is holding work, then return the seconds waited.
    Says once when it starts holding the step and once when it lets it go."""
    if not enabled() or not widget_holds():
        return 0.0
    start = time.monotonic()
    print(f"game check: holding {step} while the Game mode widget is holding work",
          file=sys.stderr, flush=True)
    holding = True
    while holding:
        time.sleep(poll)
        holding = widget_holds()
    waited = time.monotonic() - start
    print(f"game check: the widget let go after {waited / 60:.1f} min, starting {step}",
          file=sys.stderr, flush=True)
    return waited
