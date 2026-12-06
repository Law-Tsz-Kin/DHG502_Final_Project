import csv
import re
from itertools import combinations
from pathlib import Path
from typing import TypedDict


PROJECT_DIR = Path(__file__).resolve().parent.parent
SEGMENTS_CSV = PROJECT_DIR / "data" / "segments.csv"
NODES_CSV = PROJECT_DIR / "data" / "nodes.csv"
EDGES_CSV = PROJECT_DIR / "data" / "edges.csv"
EDGES_WITH_QUOTES_CSV = PROJECT_DIR / "data" / "edges_with_quotes.csv"

AMBIGUOUS_ALIAS_BLACKLIST = {
    "昭王",
    "惠王",
    "武安君",
    "秦王",
    "齊王",
    "趙王",
    "燕王",
}

EDGE_FIELDS = (
    "source_id",
    "target_id",
    "source_label",
    "target_label",
    "source_states",
    "target_states",
    "weight",
    "source_files",
    "segment_ids",
    "is_cross_state",
)


class Node(TypedDict):
    node_id: str
    label: str
    aliases: str
    state_tags: str
    pattern: re.Pattern[str]
    states: set[str]


class Evidence(TypedDict):
    source_file: str
    segment_number: int
    segment_id: str
    text: str


def split_values(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def load_nodes() -> dict[str, Node]:
    nodes = {}
    seen_names = {}

    with NODES_CSV.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required_fields = {"node_id", "label", "aliases", "state_tags"}
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{NODES_CSV} must contain columns: "
                f"{', '.join(sorted(required_fields))}"
            )

        for row in reader:
            node_id = row["node_id"].strip()
            label = row["label"].strip()
            aliases = split_values(row["aliases"])
            if not node_id or not label:
                raise ValueError("nodes.csv contains an empty node_id or label")
            if node_id in nodes:
                raise ValueError(f"Duplicate node_id: {node_id}")
            if label in AMBIGUOUS_ALIAS_BLACKLIST:
                continue

            names = {label, *aliases} - AMBIGUOUS_ALIAS_BLACKLIST
            for name in names:
                owner = seen_names.get(name)
                if owner is not None and owner != node_id:
                    raise ValueError(
                        f"Name {name!r} is assigned to multiple nodes: "
                        f"{owner} and {node_id}"
                    )
                seen_names[name] = node_id

            if not names:
                continue

            pattern = re.compile(
                "|".join(
                    re.escape(name)
                    for name in sorted(names, key=lambda value: (-len(value), value))
                )
            )
            nodes[node_id] = Node(
                node_id=node_id,
                label=label,
                aliases=row["aliases"].strip(),
                state_tags=row["state_tags"].strip(),
                pattern=pattern,
                states=set(split_values(row["state_tags"])),
            )

    return nodes


def load_segments(nodes: dict[str, Node]) -> dict[tuple[str, str], list[Evidence]]:
    edge_evidence: dict[tuple[str, str], list[Evidence]] = {}
    seen_segment_ids = set()

    with SEGMENTS_CSV.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required_fields = {"source_file", "segment_number", "text"}
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{SEGMENTS_CSV} must contain columns: "
                f"{', '.join(sorted(required_fields))}"
            )

        for row in reader:
            source_file = row["source_file"].strip()
            try:
                segment_number = int(row["segment_number"])
            except ValueError as error:
                raise ValueError(
                    f"Invalid segment_number in {source_file!r}: "
                    f"{row['segment_number']!r}"
                ) from error

            segment_id = f"{source_file}#{segment_number}"
            if segment_id in seen_segment_ids:
                raise ValueError(f"Duplicate segment_id: {segment_id}")
            seen_segment_ids.add(segment_id)

            present_nodes = sorted(
                node_id
                for node_id, node in nodes.items()
                if node["pattern"].search(row["text"])
            )
            evidence = Evidence(
                source_file=source_file,
                segment_number=segment_number,
                segment_id=segment_id,
                text=row["text"],
            )
            for source_id, target_id in combinations(present_nodes, 2):
                edge_evidence.setdefault((source_id, target_id), []).append(evidence)

    return edge_evidence


def edge_row(
    source: Node, target: Node, evidence: list[Evidence]
) -> dict[str, str | int]:
    source_states = source["states"]
    target_states = target["states"]
    segment_ids = [item["segment_id"] for item in evidence]
    source_files = sorted({item["source_file"] for item in evidence})

    return {
        "source_id": source["node_id"],
        "target_id": target["node_id"],
        "source_label": source["label"],
        "target_label": target["label"],
        "source_states": source["state_tags"],
        "target_states": target["state_tags"],
        "weight": len(evidence),
        "source_files": "; ".join(source_files),
        "segment_ids": "; ".join(segment_ids),
        "is_cross_state": int(not source_states.intersection(target_states)),
    }


def write_csv(path: Path, fields: tuple[str, ...], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    nodes = load_nodes()
    evidence_by_edge = load_segments(nodes)
    edges = []
    edges_with_quotes = []

    for (source_id, target_id), evidence in sorted(evidence_by_edge.items()):
        evidence.sort(key=lambda item: (item["source_file"], item["segment_number"]))
        row = edge_row(nodes[source_id], nodes[target_id], evidence)
        quotes = [
            f"[{item['segment_id']}] {item['text']}" for item in evidence
        ]
        edges.append(row)
        edges_with_quotes.append(
            {
                **row,
                "quote_count": len(quotes),
                "quotes_top3": "\n".join(quotes[:3]),
                "quotes_all": "\n".join(quotes),
            }
        )

    write_csv(EDGES_CSV, EDGE_FIELDS, edges)
    write_csv(
        EDGES_WITH_QUOTES_CSV,
        EDGE_FIELDS + ("quote_count", "quotes_top3", "quotes_all"),
        edges_with_quotes,
    )


if __name__ == "__main__":
    main()
