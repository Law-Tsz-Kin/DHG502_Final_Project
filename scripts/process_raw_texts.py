import csv
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
SOURCE_DIR = PROJECT_DIR / "raw_texts"
SEGMENTS_CSV = PROJECT_DIR / "data" / "segments.csv"
REMOVED_TITLES_CSV = PROJECT_DIR / "data" / "removed_titles.csv"
MAX_TITLE_LENGTH = 40
SENTENCE_ENDINGS = "。！？!?；;：:」』”’\")）"


def is_standalone_title(line: str) -> bool:
    return len(line) <= MAX_TITLE_LENGTH and line[-1] not in SENTENCE_ENDINGS


def main() -> None:
    segments = []
    removed_titles = []

    for text_file in sorted(SOURCE_DIR.glob("*.txt"), key=lambda path: path.name):
        segment_number = 0
        with text_file.open(encoding="utf-8-sig") as source:
            for line_number, raw_line in enumerate(source, start=1):
                line = raw_line.strip()
                if not line:
                    continue

                if is_standalone_title(line):
                    removed_titles.append(
                        {
                            "source_file": text_file.name,
                            "line_number": line_number,
                            "title": line,
                        }
                    )
                else:
                    segment_number += 1
                    segments.append(
                        {
                            "source_file": text_file.name,
                            "segment_number": segment_number,
                            "text": line,
                        }
                    )

    with SEGMENTS_CSV.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(
            output, fieldnames=("source_file", "segment_number", "text")
        )
        writer.writeheader()
        writer.writerows(segments)

    with REMOVED_TITLES_CSV.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(
            output, fieldnames=("source_file", "line_number", "title")
        )
        writer.writeheader()
        writer.writerows(removed_titles)


if __name__ == "__main__":
    main()
