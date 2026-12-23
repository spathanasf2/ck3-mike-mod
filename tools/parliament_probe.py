"""Check the disposable CK3 Parliament probe without assuming a fixed random vote."""
import re


def check(year: int, debug: str) -> list[str]:
    if year not in (1901, 1929):
        raise ValueError("Expected a 1901 or 1929 start")
    lines = re.findall(r"W20C_PARLIAMENT ([^\r\n]+)", debug)
    required = ["BEGIN", "tie rejected", "both passed", "repeat blocked", "END"]
    required.extend(["proposer Salisbury", "lords veto"] if year == 1901 else
                    ["proposer Baldwin", "lords override"])
    issues = [f"Parliament expected one {label}" for label in required if lines.count(label) != 1]
    silk = [s for s in lines if s.startswith("silk ")]
    if silk not in (["silk on"], ["silk off"]) or lines.count("preparation active") != silk.count("silk on"):
        issues.append("Parliament DLC and assembly preparation mismatch")

    def tally(label, size):
        rows = [s.split()[1:] for s in lines if s.startswith(label + " ") and s not in required]
        if len(rows) == 1 and len(rows[0]) == size and all(n.isdecimal() for n in rows[0]):
            return tuple(map(int, rows[0]))
        issues.append(f"Missing or malformed Parliament tally for {label}")
        return (0,) * size

    ayes, noes = tally("commons", 2)
    contents, opposed = tally("lords", 2)
    votes = tally("benches", 3)
    seats = (19, 9, 4) if year == 1901 else (21, 8, 3)
    if sum(votes) != ayes or any(v > s for v, s in zip(votes, seats)):
        issues.append("Commons bench totals disagree with seats or Ayes")
    if ayes + noes != 32 + int(ayes == 16):
        issues.append("Commons total or Speaker's casting vote incorrect")
    if contents + opposed != (7 if ayes > 16 else 0):
        issues.append("Unexpected number of peers voting")
    if (year == 1929 and not votes[0]) or (year == 1901 and ayes > 16 and not contents):
        issues.append("Missing minister's vote")
    success = ayes > 16 and (contents >= 4 or year == 1929)
    result = "result granted" if success else "result refused"
    if [s for s in lines if s.startswith("result ")] != [result]:
        issues.append("Supply outcome disagrees with divisions")
    return issues
