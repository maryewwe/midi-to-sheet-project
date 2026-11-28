
from dataclasses import dataclass


@dataclass(frozen=True)
class NoteEvent:
    pitch: int
    start_tick: int
    end_tick: int
    velocity: int
    channel: int
    track: int

    @property
    def duration_ticks(self) -> int:
        return self.end_tick - self.start_tick
