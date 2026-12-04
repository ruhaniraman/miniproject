import json

import numpy as np

from backend.live.listener import FootStream, SensorListener


def packet(n, start_us=0):
    """Packet n of a steady stream where ax counts up by 1 per sample."""
    return [((start_us + i * 2000) % 2**32, i, 0, 1, 0, 0, 0) for i in range(n * 25, n * 25 + 25)]


def feed(stream, numbers, start_us=0, now=0.0):
    for n in numbers:
        stream.add(n, packet(n, start_us), now + n * 0.05)


def test_window_needs_400_ms():
    s = FootStream()
    feed(s, range(7))
    assert s.window() is None
    feed(s, [7])
    assert s.window().shape == (200, 6)
    assert s.window()[:, 0].tolist() == list(range(200))


def test_clock_wrap_is_invisible():
    s = FootStream()
    feed(s, range(8), start_us=2**32 - 200_000)
    assert s.window()[:, 0].tolist() == list(range(200))


def test_lost_packet_is_counted_and_filled_in():
    s = FootStream()
    feed(s, [0, 1, 2, 3, 4, 6, 7, 8, 9])
    assert s.dropped == 1
    assert np.allclose(s.window()[:, 0], range(50, 250))


def test_long_gap_gives_no_window():
    s = FootStream()
    feed(s, [*range(8), 12])
    assert s.window() is None


def test_late_packet_is_ignored():
    s = FootStream()
    feed(s, range(8))
    assert not s.add(6, packet(6), 0.4)
    assert s.window()[-1, 0] == 199


def test_reboot_starts_fresh():
    s = FootStream()
    feed(s, range(10))
    feed(s, range(7), start_us=5_000_000, now=5)
    assert s.window() is None and s.dropped == 0
    feed(s, [7], start_us=5_000_000, now=5)
    assert s.window() is not None


def test_bad_packets_and_left_foot_do_no_harm():
    got = []
    listener = SensorListener(lambda foot, stream: got.append(foot))
    for bad in (b"hello", b"\xff", b"[]", b'{"foot": "R"}', b'{"foot": [], "seq": 1}',
                b'{"foot": "R", "seq": 1, "samples": [[1, 2]]}',
                b'{"foot": "R", "seq": 1, "samples": [[1, NaN, 0, 0, 0, 0, 0]]}'):
        listener.datagram_received(bad, None)
    assert listener.bad_packets == 7
    for foot in "LR":
        listener.datagram_received(json.dumps({"foot": foot, "seq": 0, "samples": packet(0)}).encode(), None)
    assert got == ["R"] and listener.feet["R"].received == 1
