
from collections import defaultdict, Counter

from models.note_event import NoteEvent


def analyze_onsets(
    notes: list[NoteEvent]
) -> dict[tuple[int, int], list[int]]:

    onsets = defaultdict(set)

    for note in notes:
        key = (note.track, note.channel)
        onsets[key].add(note.start_tick)

    result = {}

    for key, positions in onsets.items():
        sorted_positions = sorted(positions)

        intervals = [
            sorted_positions[i + 1] - sorted_positions[i]
            for i in range(len(sorted_positions) - 1)
        ]

        result[key] = intervals

    return result


def get_interval_frequency(
    intervals: list[int]
) -> Counter[int]:
    return Counter(intervals)
