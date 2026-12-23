"""Check the royal tour diagnostic in a disposable English CK3 profile."""
import re


def check(year: int, debug: str) -> list[str]:
    if year not in (1901, 1929):
        raise ValueError("Expected a 1901 or 1929 start")
    labels = re.findall(r"W20C_TOUR ([^\r\n]+)", debug)
    expected = ["BEGIN", "insufficient funds blocked", "north paid three", "repeat blocked",
                "west paid three", "balance restored", "END"]
    issues = [f"Royal tour expected one {label}" for label in expected if labels.count(label) != 1]
    dates = [s for s in labels if s.startswith("eligible ")]
    if len(dates) != 1 or not re.fullmatch(rf"eligible 1 January,? {year + 3}", dates[0]):
        issues.append(f"Expected next royal tour on 1 January {year + 3}, found {dates}")
    return issues
