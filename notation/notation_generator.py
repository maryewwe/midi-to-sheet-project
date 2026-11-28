from collections import defaultdict
from music21 import duration, meter, note, stream, tempo
from analyzer.rhythm_analyzer import AnalyzedNote


def generate_score(
    analyzed_notes: list[AnalyzedNote],
    ppq: int,
    tempo_bpm: float = 120.0,
    numerator: int = 4,
    denominator: int = 4,
) -> stream.Score:
    if ppq <= 0:
        raise ValueError("ppq must be positive")

    grouped = defaultdict(list)
    for item in analyzed_notes:
        grouped[(item.original.track, item.original.channel)].append(item)

    score = stream.Score()
    for (track, channel), items in sorted(grouped.items()):
        part = stream.Part(id=f"track_{track}_channel_{channel}")
        part.partName = f"Track {track + 1}, Channel {channel + 1}"
        part.insert(0, meter.TimeSignature(f"{numerator}/{denominator}"))
        part.insert(0, tempo.MetronomeMark(number=tempo_bpm))

        for item in items:
            n = note.Note(item.original.pitch)
            n.volume.velocity = item.original.velocity
            n.duration = duration.Duration(item.duration_ticks / ppq)
            part.insert(item.start_tick / ppq, n)

        measured = part.makeMeasures()
        try:
            measured.makeBeams(inPlace=True)
        except Exception:
            pass
        score.insert(0, measured)

    return score


def export_musicxml(score: stream.Score, output_path: str) -> None:
    score.write("musicxml", fp=output_path)
