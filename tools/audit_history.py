"""Screen Git cat-file --batch on stdin. Never echo matched values or filenames."""
import collections
import re
import sys


PATTERNS = {
    "credential": rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://[^/\s:@]+:[^/\s@]+@)",
    "literal-secret": rb"""(?i)\b(?:password|secret|api[_-]?key|access[_-]?token)\s*[:=]\s*["']?[^\s"']{8,}""",
    "private-path": rb"(?i)(?:\b[a-z]:[\\/](?!/)|/(?:home|Users|data/projects)/|wxid_[a-z0-9]+)",
    "email": rb"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}",
    "device-id": rb"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b",
}
BLOCKED = re.compile(rb"(?i)^(?:\.(?:local|tmp|cache|env(?:\..*)?)|.*\.(?:gba|gbc?|sav|srm|state|bin|elf|hex|rom|wav|pcm|mp3|rgb565|raw|log|zip|tar|tgz|7z|bundle|key|pem|p12|pfx))$")


def relay(address):
    user, sep, domain = address.lower().partition(b"@")
    return bool(sep and user and (domain == b"users.noreply.github.com" or
                                  (domain == b"github.com" and user == b"noreply")))


def scan(stream):
    counts = collections.Counter()
    flags = collections.defaultdict(set)
    addresses = set()
    roles = collections.Counter()
    exposed = set()
    seen = set()
    for line in stream:
        oid, typ, size = line.split()
        if not re.fullmatch(rb"[0-9a-f]{40}(?:[0-9a-f]{24})?", oid) or oid in seen:
            raise ValueError("invalid or duplicate object")
        seen.add(oid)
        step = len(oid) // 2
        if not size.isdigit() or int(size) > 32 * 1024 * 1024:
            raise ValueError("invalid or oversized object, review separately")
        body = stream.read(int(size))
        if len(body) != int(size) or stream.read(1) != b"\n":
            raise ValueError("truncated batch")
        kind = typ.decode("ascii")
        counts[kind] += 1
        label = oid[:12].decode()
        if kind == "tree":
            pos = 0
            while pos < len(body):
                end = body.index(b"\0", pos)
                mode, name = body[pos:end].split(b" ", 1)
                if BLOCKED.match(name) or mode in (b"120000", b"160000"):
                    flags["private-file-or-link"].add(label)
                for title, pattern in PATTERNS.items():
                    if re.search(pattern, name):
                        flags["name-" + title].add(label)
                pos = end + 1 + step
            if pos != len(body):
                raise ValueError("malformed tree")
            continue
        if kind not in ("blob", "commit", "tag"):
            raise ValueError("unexpected object type")
        if kind != "blob":
            header, sep, body = body.partition(b"\n\n")
            if not sep:
                raise ValueError("malformed metadata")
            for role, fullname, address in re.findall(
                    rb"(?m)^(author|committer|tagger) (.*?)<([^>]*)>", header):
                if not relay(address):
                    addresses.add(address.lower())
                    exposed.add(label)
                    roles[role.decode()] += 1
                for title, pattern in PATTERNS.items():
                    if re.search(pattern, fullname):
                        flags["identity-" + title].add(label)
        if b"\0" in body:
            flags["binary"].add(label)
        for title, pattern in PATTERNS.items():
            if re.search(pattern, body):
                flags[title].add(label)
    if not all(counts[t] for t in ("commit", "tree", "blob")):
        raise ValueError("missing history, check upstream commands")
    print("objects", len(seen), dict(counts))
    print("identity addresses requiring review:", len(addresses))
    print("affected objects:", len(exposed), "roles:", dict(roles))
    for title, hits in sorted(flags.items()):
        print(title, len(hits), *sorted(hits)[:10])
    return bool(flags or addresses)


if __name__ == "__main__":
    sys.exit(scan(sys.stdin.buffer))
