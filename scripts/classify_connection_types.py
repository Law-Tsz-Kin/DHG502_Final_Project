"""Classify edge quotes with explicit substring rules and chart the results."""

import csv
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from connection_type_rules import classify_quote, connection_group
from plot_network import draw_labels


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"
NODES_CSV = DATA_DIR / "nodes.csv"
EDGES_WITH_QUOTES_CSV = DATA_DIR / "edges_with_quotes.csv"
TYPED_EDGES_CSV = DATA_DIR / "typed_edges.csv"
SUMMARY_CSV = DATA_DIR / "connection_type_summary.csv"
COUNTS_CHART = OUTPUT_DIR / "typed_network_and_counts_A.png"
FLAG_COUNTS_CHART = OUTPUT_DIR / "typed_network_and_counts_B.png"

THRESHOLDS = (1, 2)
CONNECTION_TYPES = (
    "Military",
    "Court Crisis",
    "Espionage/Rumor",
    "General/Diplomatic",
    "Mix",
)

TYPE_COLORS = {
    "Military": "#D55E00",
    "Court Crisis": "#0072B2",
    "Espionage/Rumor": "#CC79A7",
    "General/Diplomatic": "#8A8F98",
    "Mix": "#009E73",
}
FONT_CANDIDATES = (
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "Noto Sans CJK TC",
    "Source Han Sans CN",
    "Arial Unicode MS",
)
TYPED_EDGE_FIELDS = (
    "source_id",
    "target_id",
    "source_label",
    "target_label",
    "source_states",
    "target_states",
    "is_cross_state",
    "weight",
    "connection_type",
    "connection_type_group",
    "mix_types",
    "has_military",
    "has_court_crisis",
    "has_espionage_rumor",
    "source_files",
    "segment_ids",
    "quotes",
)
SUMMARY_FIELDS = (
    "connection_type",
    "weight_threshold",
    "edge_count",
    "edge_percent_of_threshold_edges",
    "cross_state_count",
    "cross_state_percent_of_cross_state_edges",
    "same_state_count",
    "same_state_percent_of_same_state_edges",
    "all_edges_denominator",
    "cross_state_denominator",
    "same_state_denominator",
)


def set_cjk_font() -> None:
    installed = {font.name for font in font_manager.fontManager.ttflist}
    available = [name for name in FONT_CANDIDATES if name in installed]
    if available:
        plt.rcParams["font.sans-serif"] = available + ["DejaVu Sans"]
    else:
        print("Warning: no preferred CJK font found; labels may use font fallback.")
    plt.rcParams["axes.unicode_minus"] = False


def read_csv(path: Path, required_fields: set[str]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{path} must contain columns: {', '.join(sorted(required_fields))}"
            )
        return list(reader)


def load_inputs() -> tuple[dict[str, dict[str, str]], list[dict[str, object]]]:
    node_rows = read_csv(NODES_CSV, {"node_id", "label", "state_tags"})
    edge_rows = read_csv(
        EDGES_WITH_QUOTES_CSV,
        {
            "source_id",
            "target_id",
            "weight",
            "is_cross_state",
            "source_files",
            "segment_ids",
            "quotes_all",
        },
    )
    nodes: dict[str, dict[str, str]] = {}
    for row in node_rows:
        node_id = row["node_id"].strip()
        if not node_id or node_id in nodes:
            raise ValueError(f"Empty or duplicate node_id: {node_id!r}")
        nodes[node_id] = {
            "label": row["label"].strip(),
            "state_tags": row["state_tags"].strip(),
        }

    edges: list[dict[str, object]] = []
    seen_pairs: set[frozenset[str]] = set()
    for row in edge_rows:
        source_id = row["source_id"].strip()
        target_id = row["target_id"].strip()
        if source_id not in nodes or target_id not in nodes:
            raise ValueError(
                f"Edge references an unknown node: {source_id!r}, {target_id!r}"
            )
        pair = frozenset((source_id, target_id))
        if source_id == target_id or pair in seen_pairs:
            raise ValueError(f"Self-loop or duplicate edge: {source_id!r}-{target_id!r}")
        seen_pairs.add(pair)
        try:
            weight = int(row["weight"])
            is_cross_state = int(row["is_cross_state"])
        except ValueError as error:
            raise ValueError(
                f"Invalid weight or is_cross_state for {source_id!r}-{target_id!r}"
            ) from error
        if weight < 1 or is_cross_state not in (0, 1):
            raise ValueError(
                f"Invalid weight or is_cross_state for {source_id!r}-{target_id!r}"
            )

        flags, connection_type = classify_quote(row["quotes_all"])
        edges.append(
            {
                "source_id": source_id,
                "target_id": target_id,
                "source_label": nodes[source_id]["label"],
                "target_label": nodes[target_id]["label"],
                "source_states": nodes[source_id]["state_tags"],
                "target_states": nodes[target_id]["state_tags"],
                "is_cross_state": is_cross_state,
                "weight": weight,
                "connection_type": connection_type,
                "connection_group": connection_group(connection_type),
                "mix_types": (
                    "; ".join(
                        category
                        for category, matched in flags.items()
                        if matched
                    )
                    if connection_type.startswith("Mix (")
                    else ""
                ),
                "has_military": int(flags["Military"]),
                "has_court_crisis": int(flags["Court Crisis"]),
                "has_espionage_rumor": int(flags["Espionage/Rumor"]),
                "source_files": row["source_files"].strip(),
                "segment_ids": row["segment_ids"].strip(),
                "quotes": row["quotes_all"],
            }
        )
    return nodes, edges


def write_csv(path: Path, fields: tuple[str, ...], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def summarize_edges(edges: list[dict[str, object]]) -> list[dict[str, object]]:
    rows = []
    for threshold in THRESHOLDS:
        selected = [edge for edge in edges if int(edge["weight"]) >= threshold]
        cross_state_denominator = sum(
            int(edge["is_cross_state"]) == 1 for edge in selected
        )
        same_state_denominator = sum(
            int(edge["is_cross_state"]) == 0 for edge in selected
        )
        for connection_type in CONNECTION_TYPES:
            matching = [
                edge
                for edge in selected
                if edge["connection_group"] == connection_type
            ]
            cross_count = sum(
                int(edge["is_cross_state"]) == 1 for edge in matching
            )
            same_count = sum(
                int(edge["is_cross_state"]) == 0 for edge in matching
            )
            rows.append(
                {
                    "connection_type": connection_type,
                    "weight_threshold": f"weight >= {threshold}",
                    "edge_count": len(matching),
                    "edge_percent_of_threshold_edges": (
                        len(matching) / len(selected) * 100 if selected else 0
                    ),
                    "cross_state_count": cross_count,
                    "cross_state_percent_of_cross_state_edges": (
                        cross_count / cross_state_denominator * 100
                        if cross_state_denominator
                        else 0
                    ),
                    "same_state_count": same_count,
                    "same_state_percent_of_same_state_edges": (
                        same_count / same_state_denominator * 100
                        if same_state_denominator
                        else 0
                    ),
                    "all_edges_denominator": len(selected),
                    "cross_state_denominator": cross_state_denominator,
                    "same_state_denominator": same_state_denominator,
                }
            )
    return rows


def draw_counts_chart(edges: list[dict[str, object]]) -> None:
    thresholds = list(THRESHOLDS)
    positions = list(range(len(CONNECTION_TYPES)))
    width = 0.36
    counts_by_threshold = {
        threshold: [
            sum(
                int(edge["weight"]) >= threshold
                and edge["connection_group"] == connection_type
                for edge in edges
            )
            for connection_type in CONNECTION_TYPES
        ]
        for threshold in thresholds
    }
    denominators = {
        threshold: sum(int(edge["weight"]) >= threshold for edge in edges)
        for threshold in thresholds
    }

    figure, axis = plt.subplots(figsize=(13, 7))
    for offset, threshold in zip((-width / 2, width / 2), thresholds):
        counts = counts_by_threshold[threshold]
        bars = axis.bar(
            [position + offset for position in positions],
            counts,
            width,
            color="#0072B2" if threshold == 1 else "#E69F00",
            edgecolor="white",
            label=f"weight >= {threshold}",
        )
        for bar, count in zip(bars, counts):
            denominator = denominators[threshold]
            percentage = count / denominator * 100 if denominator else 0
            axis.annotate(
                f"{count}\n{percentage:.1f}% (E={denominator})",
                (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8,
            )

    axis.set_xticks(positions, CONNECTION_TYPES)
    axis.set_ylabel("Edge count")
    axis.set_ylim(bottom=0)
    axis.set_xlim(-0.6, len(CONNECTION_TYPES) - 0.4)
    axis.yaxis.set_major_locator(MaxNLocator(integer=True))
    axis.set_title("Narrative connection types by edge-weight threshold")
    axis.grid(axis="y", color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    axis.legend(frameon=False)
    axis.text(
        0.5,
        -0.16,
        "Labels show count and percentage of all edges at that threshold (E). "
        "Mix bars aggregate detailed Mix subtypes; see typed_edges.csv for the "
        "matched types.",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=9,
        color="#555555",
    )
    figure.tight_layout(rect=(0, 0.06, 1, 1))
    figure.savefig(COUNTS_CHART, dpi=220, bbox_inches="tight")
    plt.close(figure)


def draw_flag_counts_chart(edges: list[dict[str, object]]) -> None:
    flag_fields = (
        ("Military flag", "has_military", TYPE_COLORS["Military"]),
        ("Court-crisis flag", "has_court_crisis", TYPE_COLORS["Court Crisis"]),
        (
            "Espionage/rumor flag",
            "has_espionage_rumor",
            TYPE_COLORS["Espionage/Rumor"],
        ),
    )
    denominator = len(edges)
    counts = [
        sum(int(edge[field]) for edge in edges)
        for _, field, _ in flag_fields
    ]
    labels = [label for label, _, _ in flag_fields]
    colors = [color for _, _, color in flag_fields]

    figure, axis = plt.subplots(figsize=(11, 6))
    bars = axis.bar(range(len(labels)), counts, color=colors, edgecolor="white")
    for bar, count in zip(bars, counts):
        percentage = count / denominator * 100 if denominator else 0
        axis.annotate(
            f"{count}\n{percentage:.1f}% (E={denominator})",
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
        )

    axis.set_xticks(range(len(labels)), labels)
    axis.set_ylabel("Flagged edge count")
    axis.set_ylim(0, max(counts, default=0) * 1.2 + 1)
    axis.yaxis.set_major_locator(MaxNLocator(integer=True))
    axis.set_title("Narrative flag counts across all edges")
    axis.grid(axis="y", color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    axis.text(
        0.5,
        -0.17,
        "Flags are non-exclusive, so an edge may count in multiple categories. "
        "Counts are not split by weight; percentages use all edges (E).",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=9,
        color="#555555",
    )
    figure.tight_layout(rect=(0, 0.08, 1, 1))
    figure.savefig(FLAG_COUNTS_CHART, dpi=220, bbox_inches="tight")
    plt.close(figure)


def layout_balanced_components(
    graph: nx.Graph,
) -> dict[str, tuple[float, float]]:
    components = sorted(
        nx.connected_components(graph),
        key=lambda component: (-len(component), min(component)),
    )
    positions: dict[str, tuple[float, float]] = {}
    right_edge = 0.0

    for index, component in enumerate(components):
        subgraph = graph.subgraph(component)
        local_positions = nx.spring_layout(
            subgraph,
            seed=42 + index,
            weight="weight",
            k=2.8 / math.sqrt(len(component)),
            iterations=400,
        )
        if index == 0:
            scale = 4.0
        elif len(component) >= 3:
            scale = 0.5
        else:
            scale = 0.25

        center_x = sum(point[0] for point in local_positions.values()) / len(component)
        center_y = sum(point[1] for point in local_positions.values()) / len(component)
        scaled_positions = {
            node_id: (
                (point[0] - center_x) * scale,
                (point[1] - center_y) * scale,
            )
            for node_id, point in local_positions.items()
        }
        min_x = min(point[0] for point in scaled_positions.values())
        min_y = min(point[1] for point in scaled_positions.values())
        max_y = max(point[1] for point in scaled_positions.values())
        x_offset = -min_x if index == 0 else right_edge + 0.05 - min_x
        y_offset = -(min_y + max_y) / 2

        for node_id, (x, y) in scaled_positions.items():
            positions[node_id] = (x + x_offset, y + y_offset)
        right_edge = max(positions[node_id][0] for node_id in component)

    return positions


def draw_core_network(
    nodes: dict[str, dict[str, str]], edges: list[dict[str, object]]
) -> None:
    threshold = 2
    core_edges = [edge for edge in edges if int(edge["weight"]) >= threshold]
    graph = nx.Graph()
    for edge in core_edges:
        for node_id in (str(edge["source_id"]), str(edge["target_id"])):
            graph.add_node(node_id, label=nodes[node_id]["label"])
        graph.add_edge(
            str(edge["source_id"]),
            str(edge["target_id"]),
            weight=int(edge["weight"]),
            connection_group=str(edge["connection_group"]),
            is_cross_state=int(edge["is_cross_state"]),
        )
    if graph.number_of_nodes() == 0:
        raise ValueError("No edges qualify for the weight >= 2 network core")

    positions = layout_balanced_components(graph)
    weighted_degrees = dict(graph.degree(weight="weight"))
    node_scale = 72
    node_sizes = {
        node_id: node_scale * weighted_degrees[node_id] for node_id in graph.nodes
    }
    figure, axis = plt.subplots(figsize=(22, 14))

    for connection_type in CONNECTION_TYPES:
        for is_cross_state, line_style in ((0, "solid"), (1, "dashed")):
            edge_list = [
                (source, target)
                for source, target, attributes in graph.edges(data=True)
                if attributes["connection_group"] == connection_type
                and attributes["is_cross_state"] == is_cross_state
            ]
            if edge_list:
                widths = [
                    0.5 + 0.35 * graph.edges[edge]["weight"]
                    for edge in edge_list
                ]
                nx.draw_networkx_edges(
                    graph,
                    positions,
                    ax=axis,
                    edgelist=edge_list,
                    edge_color=TYPE_COLORS[connection_type],
                    style=line_style,
                    width=widths,
                    alpha=0.78,
                )

    nx.draw_networkx_nodes(
        graph,
        positions,
        ax=axis,
        node_size=[node_sizes[node_id] for node_id in graph.nodes],
        node_color="#C9D7E8",
        edgecolors="#273746",
        linewidths=0.7,
    )
    draw_labels(axis, graph, positions, node_sizes)
    axis.set_title(
        f"Weight >= {threshold} core: {graph.number_of_nodes()} active nodes, "
        f"{graph.number_of_edges()} edges",
        pad=18,
    )
    axis.axis("off")

    type_handles = [
        Line2D([0], [0], color=TYPE_COLORS[name], linewidth=2.5, label=name)
        for name in CONNECTION_TYPES
    ]
    state_handles = [
        Line2D([0], [0], color="#444444", linewidth=1.8, linestyle="solid",
               label="Same-state (is_cross_state = 0)"),
        Line2D([0], [0], color="#444444", linewidth=1.8, linestyle="dashed",
               label="Cross-state (is_cross_state = 1)"),
    ]
    figure.legend(
        handles=type_handles + state_handles,
        loc="lower center",
        ncol=4,
        frameon=False,
        bbox_to_anchor=(0.5, 0.035),
        fontsize=9,
    )
    figure.text(
        0.5,
        0.012,
        "Active nodes only; node area is proportional to weighted degree within "
        "the weight >= 2 core. Edge width scales with weight.",
        ha="center",
        fontsize=9,
        color="#555555",
    )
    figure.subplots_adjust(left=0.03, right=0.97, top=0.93, bottom=0.10)
    figure.savefig(NETWORK_CHART, dpi=220, bbox_inches="tight")
    plt.close(figure)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    set_cjk_font()
    nodes, edges = load_inputs()
    typed_rows = [
        {
            **{
                field: edge[field]
                for field in TYPED_EDGE_FIELDS
                if field != "connection_type_group"
            },
            "connection_type_group": edge["connection_group"],
        }
        for edge in edges
    ]
    summary_rows = summarize_edges(edges)

    write_csv(TYPED_EDGES_CSV, TYPED_EDGE_FIELDS, typed_rows)
    write_csv(SUMMARY_CSV, SUMMARY_FIELDS, summary_rows)
    draw_counts_chart(edges)
    draw_flag_counts_chart(edges)

    print(f"Wrote {TYPED_EDGES_CSV} ({len(typed_rows)} edges)")
    print(f"Wrote {SUMMARY_CSV} ({len(summary_rows)} summary rows)")
    print(f"Wrote {COUNTS_CHART}")
    print(f"Wrote {FLAG_COUNTS_CHART}")


if __name__ == "__main__":
    main()
