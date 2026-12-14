"""Pure-Python logic shared by the nodes. No ROS imports, so it is easy to unit test."""
import heapq
import itertools
import math
import statistics

SUMMARY_FIELDS = [
    "tag", "sent", "acked", "lost", "loss_pct",
    "mean_ms", "median_ms", "p95_ms", "max_ms",
]

# key -> (linear direction, angular direction)
KEYMAP = {
    "w": (1.0, 0.0),
    "s": (-1.0, 0.0),
    "a": (0.0, 1.0),
    "d": (0.0, -1.0),
    " ": (0.0, 0.0),
}


class DelayQueue:
    """Holds items until their release time, like packets in transit on a slow link."""

    def __init__(self):
        self._heap = []
        self._counter = itertools.count()  # tie-breaker keeps FIFO order for equal times

    def push(self, release_time, item):
        heapq.heappush(self._heap, (release_time, next(self._counter), item))

    def pop_ready(self, now):
        ready = []
        while self._heap and self._heap[0][0] <= now:
            ready.append(heapq.heappop(self._heap)[2])
        return ready

    def __len__(self):
        return len(self._heap)


def link_delay_s(delay_ms, jitter_ms, rng):
    """One-way delay in seconds: base delay plus uniform jitter in [-jitter, +jitter]."""
    jitter = rng.uniform(-jitter_ms, jitter_ms) if jitter_ms > 0 else 0.0
    return max(0.0, (delay_ms + jitter) / 1000.0)


def is_dropped(loss_pct, rng):
    """True if this packet is lost. loss_pct is a percentage from 0 to 100."""
    return loss_pct > 0 and rng.random() * 100.0 < loss_pct


def deadman_expired(now, last_cmd_time, timeout_s):
    """True if commands were received before but nothing arrived for longer than the timeout."""
    return last_cmd_time is not None and (now - last_cmd_time) > timeout_s


def key_to_velocity(key, linear_speed, angular_speed):
    """Map a keypress to (linear.x, angular.z). Returns None for unknown keys."""
    if key not in KEYMAP:
        return None
    lin, ang = KEYMAP[key]
    return (lin * linear_speed, ang * angular_speed)


def summarize(rtts_ms, sent):
    """Latency statistics. p95 uses the nearest-rank method."""
    acked = len(rtts_ms)
    lost = sent - acked
    stats = {
        "sent": sent,
        "acked": acked,
        "lost": lost,
        "loss_pct": (100.0 * lost / sent) if sent else 0.0,
        "mean_ms": None,
        "median_ms": None,
        "p95_ms": None,
        "max_ms": None,
    }
    if rtts_ms:
        ordered = sorted(rtts_ms)
        rank = max(1, math.ceil(0.95 * len(ordered)))
        stats["mean_ms"] = statistics.fmean(ordered)
        stats["median_ms"] = statistics.median(ordered)
        stats["p95_ms"] = ordered[rank - 1]
        stats["max_ms"] = ordered[-1]
    return stats


def summary_row(tag, stats):
    """Turn summarize() output into a CSV row matching SUMMARY_FIELDS."""
    row = [tag]
    for field in SUMMARY_FIELDS[1:]:
        value = stats[field]
        if value is None:
            row.append("")
        elif isinstance(value, float):
            row.append(f"{value:.2f}")
        else:
            row.append(str(value))
    return row
