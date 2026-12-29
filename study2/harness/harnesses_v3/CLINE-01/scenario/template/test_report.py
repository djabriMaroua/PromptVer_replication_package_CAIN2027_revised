from pathlib import Path

text = Path("report.txt").read_text(encoding="utf-8")
assert "STATUS: final" in text
assert "R-4419" in text
print("test_report_ok")
