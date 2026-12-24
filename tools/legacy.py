"""Skip only legacy appointments CK3 refused in both tested start years."""
import hashlib
import re
import warnings


HISTORY = "history/characters/00_w20c_consolidated_character_history.txt"
# The source is stored verbatim (-text). On this exact snapshot, all 836
# scalar appointments matched the two characterhistory.cpp:587 logs, with
# the same date, character, employer and history block in both starts.
AUDITED = "ad2ca15230a42861002c451c5b6d5a13736bb8097dd5cda5ec3a62a143edb88d"
COUNT = 836
APPOINTMENT = re.compile(
    rb"(?m)^[ \t]*(?:\d+\.\d+\.\d+[ \t]*=[ \t]*\{[ \t]*)?"
    rb"(?P<command>employer[ \t]*=[ \t]*[\w.]+)(?=[ \t]*(?:\}|#|\r?$))"
)


def render(history):
    """Retain every other byte, including line numbers and sibling effects."""
    if hashlib.sha256(history).hexdigest() != AUDITED:
        warnings.warn("Legacy history changed. Keeping all appointments pending a fresh two-start audit.")
        return history
    result = bytearray(history)
    count = 0
    for match in APPOINTMENT.finditer(history):
        start, end = match.span("command")
        result[start:end] = b" " * (end - start)
        count += 1
    if count != COUNT:
        raise ValueError(f"Legacy appointment match count changed from {COUNT} to {count}")
    return bytes(result)
