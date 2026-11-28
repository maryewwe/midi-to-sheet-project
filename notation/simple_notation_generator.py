
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import argparse

from music21 import clef, duration, meter, note, stream

from parser.midi_parser import parse_midi


@dataclass(frozen=True)
class QuantizedNote:
    pitch: int
    onset: Fraction
    duration: Fraction


def quantize_to_grid(
    value: Fraction,
    grid: Fraction,
) -> Fraction:
    """Round a musical time value to the nearest grid position."""

    if grid <= 0:
        raise ValueError("Grid must be positive")

    ratio = value / grid

    # Round non-negative rational values to the nearest integer.
    steps = (
        2 * ratio.numerator + ratio.denominator
    ) // (2 * ratio.denominator)

    return steps * grid


def select_voice(
    notes,
    track_index: int | None = None,
    channel: int | None = None,
):
    """Select one MIDI track/channel as a monophonic voice."""

    groups = defaultdict(list)

    for item in notes:
        groups[(item.track, item.channel)].append(item)

    candidates = {
        key: values
        for key, values in groups.items()
        if (track_index is None or key[0] == track_index)
        and (channel is None or key[1] == channel)
    }

    if not candidates:
        raise ValueError(
            "No notes found for the selected track/channel."
        )

    selected_key, selected_notes = max(
        candidates.items(),
        key=lambda pair: len(pair[1]),
    )

    selected_notes.sort(
        key=lambda item: (item.start_tick, item.pitch)
    )

    return selected_key, selected_notes



def quantize_melody(
    notes,
    ppq: int,
    grid: Fraction = Fraction(1, 4),
) -> list[QuantizedNote]:

    if ppq <= 0:
        raise ValueError("PPQ must be positive")

    if not notes:
        return []

    # First, quantize all MIDI events.
    candidates = []

    for item in notes:
        original_onset = Fraction(item.start_tick, ppq)
        original_duration = Fraction(
            item.end_tick - item.start_tick,
            ppq,
        )

        onset = quantize_to_grid(original_onset, grid)

        notated_duration = quantize_to_grid(
            original_duration,
            grid,
        )

        notated_duration = max(notated_duration, grid)

        candidates.append(
            QuantizedNote(
                pitch=item.pitch,
                onset=onset,
                duration=notated_duration,
            )
        )

    # Group notes that start at the same quantized position.
    simultaneous = defaultdict(list)

    for item in candidates:
        simultaneous[item.onset].append(item)

    # Keep the highest pitch at each position.
    melody = []

    for onset in sorted(simultaneous):
        group = simultaneous[onset]

        selected = max(
            group,
            key=lambda item: item.pitch,
        )

        melody.append(selected)

    # Prevent overlapping notes in the monophonic melody.
    result = []

    for index, current in enumerate(melody):
        current_duration = current.duration

        if index + 1 < len(melody):
            next_onset = melody[index + 1].onset
            available_time = next_onset - current.onset

            if current_duration > available_time:
                current_duration = available_time

        if current_duration <= 0:
            continue

        result.append(
            QuantizedNote(
                pitch=current.pitch,
                onset=current.onset,
                duration=current_duration,
            )
        )

    return result



def generate_score(
    notes: list[QuantizedNote],
    time_signature: str = "4/4",
) -> stream.Score:

    score = stream.Score()
    part = stream.Part()

    part.partName = "Melody"

    part.insert(0, clef.TrebleClef())
    part.insert(0, meter.TimeSignature(time_signature))

    for item in notes:
        musical_note = note.Note(item.pitch)

        musical_note.duration = duration.Duration(
            quarterLength=item.duration
        )

        part.insert(item.onset, musical_note)

    # Convert complex durations into valid notation,
    # create measures, rests, ties and beams.
    part.makeNotation(inPlace=True)

    score.insert(0, part)

    return score


def export_musicxml(
    score: stream.Score,
    output_path: str | Path,
) -> None:

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    score.write("musicxml", fp=str(output))

    print(f"MusicXML saved: {output.resolve()}")


def main():
    cli = argparse.ArgumentParser(
        description="Generate simple sheet music from a monophonic MIDI voice."
    )

    cli.add_argument("midi", help="Input MIDI file")

    cli.add_argument(
        "--output",
        default="output/simple_melody.musicxml",
    )

    cli.add_argument(
        "--track",
        type=int,
        default=None,
        help="MIDI track index (zero-based)",
    )

    cli.add_argument(
        "--channel",
        type=int,
        default=None,
        help="MIDI channel (zero-based)",
    )

    cli.add_argument(
        "--grid",
        choices=["1/2", "1/4", "1/8"],
        default="1/4",
        help="Grid in quarter lengths: 1/2=eighth, 1/4=sixteenth, 1/8=thirty-second",
    )

    cli.add_argument(
        "--meter",
        default="4/4",
        help="Time signature, for example 4/4 or 3/4",
    )

    args = cli.parse_args()

    ppq, midi_notes = parse_midi(args.midi)

    selected_key, selected_notes = select_voice(
        midi_notes,
        track_index=args.track,
        channel=args.channel,
    )

    grid = Fraction(args.grid)

    analyzed = quantize_melody(
        selected_notes,
        ppq,
        grid,
    )

    score = generate_score(
        analyzed,
        time_signature=args.meter,
    )

    export_musicxml(score, args.output)

    print("\n========== SIMPLE NOTATION ==========")
    print(f"PPQ: {ppq}")
    print(f"Selected track: {selected_key[0]}")
    print(f"Selected channel: {selected_key[1]}")
    print(f"Original notes: {len(selected_notes)}")
    print(f"Generated notes: {len(analyzed)}")
    print(f"Grid: {grid} quarter lengths")
    print(f"Time signature: {args.meter}")


if __name__ == "__main__":
    main()
