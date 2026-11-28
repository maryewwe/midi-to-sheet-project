from dataclasses import dataclass
from models.note_event import NoteEvent

@dataclass(frozen=True)
class MidiData:
    ppq: int
    notes: list[NoteEvent]
    tempo_bpm: float
    numerator: int
    denominator: int
