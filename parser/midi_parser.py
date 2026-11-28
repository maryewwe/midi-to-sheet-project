from collections import defaultdict, deque
from pathlib import Path

import mido

from models.note_event import NoteEvent


def parse_midi(path: str | Path) -> tuple[int, list[NoteEvent]]:
    midi = mido.MidiFile(path)
    result = []

    for track_index, track in enumerate(midi.tracks):
        tick = 0
        active = defaultdict(deque)

        for message in track:
            tick += message.time

            if message.type not in ("note_on", "note_off"):
                continue

            key = (message.channel, message.note)

            if message.type == "note_on" and message.velocity > 0:
                active[key].append((tick, message.velocity))

            elif active[key]:
                start, velocity = active[key].popleft()

                result.append(
                    NoteEvent(
                        pitch=message.note,
                        start_tick=start,
                        end_tick=tick,
                        velocity=velocity,
                        channel=message.channel,
                        track=track_index,
                    )
                )

    result.sort(key=lambda n: (n.start_tick, n.pitch, n.track))

    return midi.ticks_per_beat, result
