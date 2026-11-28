import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass

from music21 import chord, converter, note, stream, duration, meter, tempo, clef

from parser.midi_parser import parse_midi

@dataclass
class MusicNote:
    pitch: int
    onset: float
    duration: float
    part: int
    tie_type: str | None = None

    @property
    def end(self) -> float:
        return self.onset + self.duration


def extract_midi_notes(path: str) -> tuple[int, list[MusicNote]]:
    ppq, notes = parse_midi(path)

    result = [
        MusicNote(
            pitch=n.pitch,
            onset=n.start_tick / ppq,
            duration=n.duration_ticks / ppq,
            part=n.track,
        )
        for n in notes
    ]

    return ppq, sorted(result, key=lambda n: (n.onset, n.pitch))


def extract_musicxml_notes(path: str) -> list[MusicNote]:
    score = converter.parse(path)
    result = []

    for part_index, part in enumerate(score.parts):
        flat_part = part.flatten()

        for element in flat_part.notes:
            onset = float(element.offset)
            duration = float(element.duration.quarterLength)

            if isinstance(element, note.Note):
                result.append(
                    MusicNote(
                        pitch=element.pitch.midi,
                        onset=onset,
                        duration=duration,
                        part=part_index,
                        tie_type=element.tie.type if element.tie else None,
                    )
                )

            elif isinstance(element, chord.Chord):
                for chord_note in element.notes:
                    result.append(
                        MusicNote(
                            pitch=chord_note.pitch.midi,
                            onset=onset,
                            duration=duration,
                            part=part_index,
                            tie_type=(
                                chord_note.tie.type
                                if chord_note.tie
                                else None
                            ),
                        )
                    )

    result.sort(key=lambda n: (n.part, n.pitch, n.onset))

    return merge_tied_notes(result)


def merge_tied_notes(notes: list[MusicNote]) -> list[MusicNote]:
    """Merge consecutive notes connected by notation ties."""

    result = []

    for current in notes:
        if result:
            previous = result[-1]

            same_note = (
                previous.part == current.part
                and previous.pitch == current.pitch
            )

            connected = abs(previous.end - current.onset) < 0.0001

            tie_continues = (
                previous.tie_type in ("start", "continue")
                and current.tie_type in ("continue", "stop")
            )

            if same_note and connected and tie_continues:
                previous.duration += current.duration
                previous.tie_type = current.tie_type
                continue

        result.append(current)

    return sorted(result, key=lambda n: (n.onset, n.pitch))


def match_notes(
    midi_notes: list[MusicNote],
    xml_notes: list[MusicNote],
    tolerance: float,
):
    """Match notes by pitch and nearest onset, one-to-one."""

    xml_by_pitch = defaultdict(list)

    for index, item in enumerate(xml_notes):
        xml_by_pitch[item.pitch].append((index, item))

    used_xml = set()
    matches = []
    unmatched_midi = []

    for midi_note in midi_notes:
        candidates = [
            (index, xml_note)
            for index, xml_note in xml_by_pitch[midi_note.pitch]
            if index not in used_xml
            and abs(midi_note.onset - xml_note.onset) <= tolerance
        ]

        if not candidates:
            unmatched_midi.append(midi_note)
            continue

        best_index, best_note = min(
            candidates,
            key=lambda pair: abs(
                midi_note.onset - pair[1].onset
            ),
        )

        used_xml.add(best_index)
        matches.append((midi_note, best_note))

    unmatched_xml = [
        item
        for index, item in enumerate(xml_notes)
        if index not in used_xml
    ]

    return matches, unmatched_midi, unmatched_xml


def save_comparison(
    matches,
    unmatched_midi,
    unmatched_xml,
    output_path: Path,
):
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows = []

    for midi_note, xml_note in matches:
        rows.append({
            "status": "matched",
            "pitch": midi_note.pitch,
            "midi_onset": midi_note.onset,
            "xml_onset": xml_note.onset,
            "onset_error": midi_note.onset - xml_note.onset,
            "midi_duration": midi_note.duration,
            "xml_duration": xml_note.duration,
            "duration_error": midi_note.duration - xml_note.duration,
        })

    for item in unmatched_midi:
        rows.append({
            "status": "only_in_midi",
            "pitch": item.pitch,
            "midi_onset": item.onset,
            "xml_onset": "",
            "onset_error": "",
            "midi_duration": item.duration,
            "xml_duration": "",
            "duration_error": "",
        })

    for item in unmatched_xml:
        rows.append({
            "status": "only_in_musicxml",
            "pitch": item.pitch,
            "midi_onset": "",
            "xml_onset": item.onset,
            "onset_error": "",
            "midi_duration": "",
            "xml_duration": item.duration,
            "duration_error": "",
        })

    fields = [
        "status",
        "pitch",
        "midi_onset",
        "xml_onset",
        "onset_error",
        "midi_duration",
        "xml_duration",
        "duration_error",
    ]

    with output_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    cli = argparse.ArgumentParser(
        description="Compare MIDI events with MusicXML notation."
    )

    cli.add_argument("midi", help="Path to MIDI file")
    cli.add_argument("musicxml", help="Path to MusicXML file")

    cli.add_argument(
        "--tolerance",
        type=float,
        default=0.05,
        help="Maximum onset difference in quarter lengths",
    )

    cli.add_argument(
        "--output",
        default="experiments/results/comparison.csv",
    )

    args = cli.parse_args()

    if args.tolerance < 0:
        raise ValueError("Tolerance cannot be negative")

    ppq, midi_notes = extract_midi_notes(args.midi)
    xml_notes = extract_musicxml_notes(args.musicxml)

    matches, unmatched_midi, unmatched_xml = match_notes(
        midi_notes,
        xml_notes,
        args.tolerance,
    )

    save_comparison(
        matches,
        unmatched_midi,
        unmatched_xml,
        Path(args.output),
    )

    print("\n========== COMPARISON ==========")
    print(f"PPQ: {ppq}")
    print(f"MIDI notes: {len(midi_notes)}")
    print(f"MusicXML notes: {len(xml_notes)}")
    print(f"Matched notes: {len(matches)}")
    print(f"Only in MIDI: {len(unmatched_midi)}")
    print(f"Only in MusicXML: {len(unmatched_xml)}")

    if matches:
        onset_errors = [
            abs(midi.onset - xml.onset)
            for midi, xml in matches
        ]

        duration_errors = [
            abs(midi.duration - xml.duration)
            for midi, xml in matches
        ]

        exact_durations = sum(
            abs(midi.duration - xml.duration) < 0.0001
            for midi, xml in matches
        )

        print(
            f"Mean onset error: "
            f"{sum(onset_errors) / len(onset_errors):.5f} quarters"
        )

        print(
            f"Mean duration error: "
            f"{sum(duration_errors) / len(duration_errors):.5f} quarters"
        )

        print(
            f"Exact duration matches: "
            f"{exact_durations}/{len(matches)}"
        )

    print(f"\nCSV saved to: {Path(args.output).resolve()}")

    export_midi_as_musicxml(
        midi_notes,
        "experiments/results/result.musicxml"
    )


def export_midi_as_musicxml(
    midi_notes: list[MusicNote],
    output_path: str,
    tempo_bpm: float = 120.0,
) -> None:

    score = stream.Score()
    grouped = defaultdict(list)

    # Разделяем ноты по MIDI-дорожкам
    for item in midi_notes:
        grouped[item.part].append(item)

    for part_index, items in sorted(grouped.items()):

        part = stream.Part()
        part.partName = f"Track {part_index + 1}"

        # Музыкальные параметры партии
        part.insert(0, clef.TrebleClef())
        part.insert(0, meter.TimeSignature("4/4"))
        part.insert(0, tempo.MetronomeMark(number=tempo_bpm))

        # Группируем ноты с одинаковым началом и окончанием
        simultaneous_notes = defaultdict(list)

        for item in items:
            key = (
                round(item.onset, 6),
                round(item.duration, 6)
            )
            simultaneous_notes[key].append(item)

        # Создаём ноты и аккорды
        for (onset, note_duration), group in sorted(
            simultaneous_notes.items()
        ):

            pitches = sorted({
                item.pitch for item in group
            })

            if len(pitches) == 1:
                element = note.Note(pitches[0])
            else:
                element = chord.Chord(pitches)

            element.duration = duration.Duration(note_duration)

            part.insert(onset, element)

        # Разбиваем партию на такты
        measured = part.makeMeasures()

        # Группируем ноты балками
        measured.makeBeams(inPlace=True)

        score.insert(0, measured)

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    score.write("musicxml", fp=str(output))


if __name__ == "__main__":
    main()
