"""Check current distribution boundaries, not ownership or legal clearance."""
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TEXTS = {
    "Apache-2.0": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    "CC-BY-4.0": "9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411",
    "CC0-1.0": "a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499",
}
EXACT = {
    "repository": {".gitignore", ".gitattributes", "firmware/partitions.csv",
                   "firmware/config.av50", "firmware/sdkconfig.defaults",
                   "firmware/CMakeLists.txt", "firmware/main/CMakeLists.txt", "firmware/check_core.py"},
    "inventory": {"firmware/SHA256SUMS", "firmware/modified.sha256", "docs/upstream.csv"},
    "per-target": {"firmware/mgba.patch", "docs/blip-notice.patch"},
    "terms": {"LICENSE.md", "firmware/LICENSE.mGBA", "firmware/LICENSE.inih",
              "firmware/LICENSE.blip_buf"} | {f"LICENSES/{key}.txt" for key in TEXTS},
}


def classify(path):
    for category, names in EXACT.items():
        if path in names:
            return category
    if path.endswith(".md"):
        return "documentation"
    if path.startswith("data/") and path.endswith(".csv"):
        return "measurements"
    if path.startswith("experiments/") and path.endswith(".patch"):
        return "per-target"
    if (path.startswith(("tools/", "experiments/")) and path.endswith(".py")
            or path.startswith(("experiments/", "firmware/main/")) and path.endswith((".h", ".c"))):
        return "code"
    raise ValueError("unclassified path, review license scope")


def check(paths=None):
    policy = (ROOT / "LICENSE.md").read_text(encoding="utf8")
    for key, digest in TEXTS.items():
        name = f"LICENSES/{key}.txt"
        if name not in policy or sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    if paths is not None:
        from collections import Counter
        paths = set(paths)
        if not set.union(*EXACT.values()) <= paths:
            raise ValueError("missing tracked inventory or terms")
        print("scope", len(paths), dict(Counter(map(classify, sorted(paths)))))
    print("license texts verified")


if __name__ == "__main__":
    raw = sys.stdin.buffer.read()
    if not raw.endswith(b"\0"):
        raise ValueError("expected git ls-files -z")
    check(raw[:-1].decode("utf8").split("\0"))
