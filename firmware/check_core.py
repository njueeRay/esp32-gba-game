"""Compare a patched mGBA tree with the exact touched paths from the board build."""
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "upstream"
for row in Path(__file__).with_name("modified.sha256").read_text().splitlines():
    expected, name = row.split("  ", 1)
    content = (root / name).read_bytes()
    if name == "CMakeLists.txt":
        content = content.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(name)
print("Patched source matches the av50 snapshot (CMake line endings normalized)")
