import argparse
from pathlib import Path

from parser.midi_parser import parse_midi
from analyzer.grid_analyzer import estimate_grid, GridEstimate
from analyzer.rhythm_analyzer import analyze_rhythm
from notation.notation_generator import generate_score, export_musicxml



def main():
    cli = argparse.ArgumentParser(
        description="Basic MIDI to MusicXML converter"
    )

    cli.add_argument("midi", help="Input MIDI path")
    cli.add_argument("--output", default="output/result.musicxml")
    cli.add_argument("--subdivisions", type=int, default=None)

    args = cli.parse_args()

    # Наш старый парсер возвращает кортеж
    ppq, notes = parse_midi(args.midi)

    # Выбираем ритмическую сетку
    if args.subdivisions is None:
        grid = estimate_grid(notes, ppq)
    else:
        if args.subdivisions <= 0:
            raise ValueError("--subdivisions must be positive")

        grid_ticks = max(1, round(ppq / args.subdivisions))

        grid = GridEstimate(
            grid_ticks,
            args.subdivisions,
            0.0
        )

    # Анализируем ритм
    analyzed = analyze_rhythm(notes, grid.grid_ticks)

    # Создаём партитуру
    # Пока используем стандартные 120 BPM и размер 4/4
    score = generate_score(
        analyzed,
        ppq=ppq,
        tempo_bpm=120.0,
        numerator=4,
        denominator=4
    )

    # Экспортируем MusicXML
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    export_musicxml(score, str(output))

    print(f"PPQ: {ppq}")
    print(f"Original notes: {len(notes)}")
    print(f"Exported notes: {len(analyzed)}")

    print(
        f"Grid: {grid.grid_ticks} ticks "
        f"({grid.subdivisions_per_quarter} subdivisions/quarter)"
    )

    print(f"Mean onset fit error: {grid.normalized_error:.6f}")
    print(f"Saved: {output.resolve()}")



if __name__ == "__main__":
    main()
