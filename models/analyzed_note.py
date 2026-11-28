
from dataclasses import dataclass

from models.note_event import NoteEvent


@dataclass(frozen=True)
class AnalyzedNote:
    original: NoteEvent
    start_tick: int
    end_tick: int

    @property
    def duration_ticks(self) -> int:
        return self.end_tick - self.start_tick
