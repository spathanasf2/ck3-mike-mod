"""Check the disposable CK3 Parliament probe without assuming a fixed random vote."""
import re


def check(year: int, debug: str) -> list[str]:
    if year not in (1901, 1929):
        raise ValueError("Expected a 1901 or 1929 start")
    lines = re.findall(r"W20C_PARLIAMENT ([^\r\n]+)", debug)
    required = ["BEGIN", "tie rejected", "both passed", "repeat blocked", "expanded repeat blocked", "END"]
    required.extend(["proposer Salisbury", "lords veto"] if year == 1901 else
                    ["proposer Baldwin", "lords override"])
    required.extend(["challenge opened", "peers excluded", "ministry retained", "ministry changed once",
                     "ministry persisted", "ministry handoff",
                     "replacement Balfour" if year == 1901 else "replacement Chamberlain"])
    issues = [f"Parliament expected one {label}" for label in required if lines.count(label) != 1]
    silk = [s for s in lines if s.startswith("silk ")]
    if silk not in (["silk on"], ["silk off"]) or lines.count("preparation active") != silk.count("silk on"):
        issues.append("Parliament DLC and assembly preparation mismatch")
    eligible = [s for s in lines if s.startswith("eligible ")]
    # The isolated English profiles always open on 1 January. CK3 1.21.2
    # inserts a comma before the year when formatting a date for the log.
    if len(eligible) != 1 or not re.fullmatch(rf"eligible 1 January,? {year + 1}", eligible[0]):
        issues.append(f"Expected next supply vote on 1 January {year + 1}, found {eligible}")
    issues.extend(s for s in lines if s.startswith("ERROR "))
    for grant, prefix in ((25, ""), (75, "expanded ")):
        observations = [s.removeprefix(prefix) for s in lines if s.startswith(prefix) and s not in required]
        issues.extend(f"{grant} gold: {issue}" for issue in _division(year, grant, observations))
    return issues


def _division(year, grant, lines):
    issues = []

    def tally(label, size):
        rows = [s.split()[1:] for s in lines if s.startswith(label + " ")]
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
    # The controlled change between rounds places a Unionist MP in office
    # instead of Lord Salisbury. Both Conservative premiers sit in the Commons.
    premier_is_peer = year == 1901 and grant == 25
    if (not premier_is_peer and not votes[0]) or (premier_is_peer and ayes > 16 and not contents):
        issues.append("Missing minister's vote")
    success = ayes > 16 and (contents >= 4 or year == 1929)
    result = "result granted" if success else "result refused"
    if [s for s in lines if s.startswith("result ")] != [result]:
        issues.append("Supply outcome disagrees with divisions")
    expected = f"balances {grant} 0" if success else "balances 0 -25"
    if [s for s in lines if s.startswith("balances ")] != [expected]:
        issues.append("Changes to gold or prestige disagree with divisions")
    return issues
