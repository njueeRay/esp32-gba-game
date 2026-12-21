"""Check opaque 4 bpp coverage and the compact compositing identity offline."""
import random


def quick(data, flags, dst):
    floor = 0xF8000000
    for current in dst:
        floor &= current
    return (not ((data - 0x11111111) & ~data & 0x88888888)
            and floor > (flags | 65535))


def test():
    rng = random.Random(63)
    covered = 0
    for i in range(65536):
        flags = ((i & 15) << 28) | 0x08000000 | ((i & 48) << 21)
        data = rng.getrandbits(32)
        dst = [rng.getrandbits(32) if i & 64 else 0xFC00FFFF for _ in range(8)]
        take = quick(data, flags, dst)
        covered += take
        for j, current in enumerate(dst):
            index = (data >> (4*j)) & 15
            color = flags | rng.getrandbits(16)
            if take:
                assert index and current & 0xFE000000 and color < current
            if flags & 0x01000000:
                continue
            normal = current
            if index and current & 0xFE000000:
                normal = color if color < current else current & 0x05FFFFFF
            compact = color if color < current else current & 0x05FFFFFF
            assert normal == (compact if index else current)
    assert covered > 0
    print("tile precondition checks", covered)


if __name__ == "__main__":
    test()
