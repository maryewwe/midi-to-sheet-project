from models.note_event import NoteEvent
from models.analyzed_note import AnalyzedNote


def quantize_tick(tick: int, grid_size: int) -> int:
    if grid_size <= 0:
        raise ValueError("Grid size must be positive")

    return ((tick + grid_size // 2) // grid_size) * grid_size


def analyze_rhythm(
    notes: list[NoteEvent],
    ppq: int,
    subdivisions: int = 4
) -> list[AnalyzedNote]:

    if ppq <= 0 or subdivisions <= 0:
        raise ValueError("PPQ and subdivisions must be positive")

    if ppq % subdivisions != 0:
        raise ValueError("PPQ must be divisible by subdivisions")

    grid_size = ppq // subdivisions

    result = []

    for n in notes:
        start = quantize_tick(n.start_tick, grid_size)
        end = quantize_tick(n.end_tick, grid_size)

        if end <= start:
            end = start + grid_size

        analyzed = AnalyzedNote(
            original=n,
            start_tick=start,
            end_tick=end
        )

        result.append(analyzed)

    return result