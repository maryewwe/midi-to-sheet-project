from dataclasses import dataclass
from statistics import mean
from models.note_event import NoteEvent

@dataclass(frozen=True)
class GridEstimate:
    grid_ticks: int
    subdivisions_per_quarter: int
    normalized_error: float

CANDIDATE_SUBDIVISIONS = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32)


def quantize_tick(tick: int, grid_ticks: int) -> int:
    if grid_ticks <= 0:
        raise ValueError("grid_ticks must be positive")
    return ((tick + grid_ticks // 2) // grid_ticks) * grid_ticks


def estimate_grid(notes: list[NoteEvent], ppq: int) -> GridEstimate:
    """Heuristic grid choice: onset fit plus a mild complexity penalty."""
    if ppq <= 0:
        raise ValueError("ppq must be positive")
    positions = sorted({n.start_tick for n in notes})
    if len(positions) < 2:
        return GridEstimate(max(1, ppq // 4), 4, 0.0)

    best = None
    for subdivisions in CANDIDATE_SUBDIVISIONS:
        grid = max(1, round(ppq / subdivisions))
        residual = mean(abs(t - quantize_tick(t, grid)) for t in positions)
        fit_error = residual / ppq
        complexity_penalty = 0.0025 * subdivisions.bit_length()
        candidate = (fit_error + complexity_penalty, grid, subdivisions, fit_error)
        if best is None or candidate[0] < best[0]:
            best = candidate

    return GridEstimate(best[1], best[2], best[3])
