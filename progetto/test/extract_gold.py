#!/usr/bin/env python3
"""
Estrae il campo 'gold_text' da un file JSON e lo salva in un file .txt.

Uso:
    python extract_gold_text.py input.json [output.txt]

Se output.txt non viene specificato, il file sarà salvato come 'gold_text.txt'
nella stessa directory dell'input.
"""

import json
import sys
from pathlib import Path


def extract_gold_text(input_path: Path, output_path: Path) -> None:
    with input_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if "gold_text" not in data:
        raise KeyError(f"Campo 'gold_text' non trovato in {input_path}")

    gold_text = data["gold_text"]

    with output_path.open("w", encoding="utf-8") as f:
        f.write(gold_text)

    print(f"✓ Scritti {len(gold_text):,} caratteri in {output_path}")


def main() -> int:
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Uso: python extract_gold_text.py input.json [output.txt]")
        return 1

    input_path = Path(sys.argv[1])
    if not input_path.is_file():
        print(f"Errore: file non trovato: {input_path}")
        return 1

    if len(sys.argv) == 3:
        output_path = Path(sys.argv[2])
    else:
        output_path = input_path.with_suffix(".txt")

    try:
        extract_gold_text(input_path, output_path)
    except (json.JSONDecodeError, KeyError, OSError) as e:
        print(f"Errore: {e}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())