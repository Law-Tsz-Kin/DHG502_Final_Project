import csv
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib import font_manager
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"
NODES_CSV = DATA_DIR / "nodes.csv"
EDGES_CSV = DATA_DIR / "edges.csv"
OUTPUT_CSV = DATA_DIR / "threshold_summary_table.csv"
OUTPUT_CHART_A = OUTPUT_DIR / "threshold_cross_state_A.png"

THRESHOLDS = (1, 2)
TOP_PAIR_COUNT = 10
TABLE_FIELDS = (
    "section",
    "metric",
    "weight_ge_1",
    "weight_ge_2",
    "threshold",
    "rank",
    "source_id",
    "target_id",
    "source_label",
    "target_label",
    "weight",
    "source_files",
    "source_files_count",
    "cross_state_weight_share_pct",
    "denominator",
    "node_id",
    "node_label",
    "state_tags",
    "eigenvector_centrality",
)

THRESHOLD_COLORS = {1: "#0072B2", 2: "#E69F00"}
SINGLE_STATE_COLOR = "#E69F00"
MULTI_STATE_COLOR = "#0072B2"
FONT_CANDIDATES = (
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "Noto Sans CJK TC",
    "Source Han Sans CN",
    "Arial Unicode MS",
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


def split_source_files(value: str) -> list[str]:
    return sorted({part.strip() for part in value.split(";") if part.strip()})


def load_data() -> tuple[dict[str, dict[str, str]], list[dict[str, object]]]:
    node_rows = read_csv(NODES_CSV, {"node_id", "label", "state_tags"})
    edge_rows = read_csv(
        EDGES_CSV,
        {"source_id", "target_id", "weight", "source_files", "is_cross_state"},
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
        edges.append(
            {
                "source_id": source_id,
                "target_id": target_id,
                "source_label": nodes[source_id]["label"],
                "target_label": nodes[target_id]["label"],
                "weight": weight,
                "is_cross_state": is_cross_state,
                "source_files": split_source_files(row["source_files"]),
            }
        )
    return nodes, edges


def threshold_graph(
    nodes: dict[str, dict[str, str]],
    edges: list[dict[str, object]],
    threshold: int,
) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(nodes)
    graph.add_edges_from(
        (
            edge["source_id"],
            edge["target_id"],
            {"strength": int(edge["weight"])},
        )
        for edge in edges
        if int(edge["weight"]) >= threshold
    )
    return graph


def summarize_thresholds(
    nodes: dict[str, dict[str, str]], edges: list[dict[str, object]]
) -> dict[int, dict[str, int]]:
    summaries = {}
    for threshold in THRESHOLDS:
        selected_edges = [edge for edge in edges if int(edge["weight"]) >= threshold]
        graph = threshold_graph(nodes, edges, threshold)
        summaries[threshold] = {
            "nodes": len(nodes),
            "edges": len(selected_edges),
            "cross_state_edges": sum(
                int(edge["is_cross_state"]) == 1 for edge in selected_edges
            ),
            "isolated_nodes": sum(degree == 0 for _, degree in graph.degree()),
            "cross_state_weight": sum(
                int(edge["weight"])
                for edge in selected_edges
                if int(edge["is_cross_state"]) == 1
            ),
        }
    return summaries


def eigenvector_by_threshold(
    nodes: dict[str, dict[str, str]], edges: list[dict[str, object]]
) -> dict[int, dict[str, float]]:
    scores = {}
    for threshold in THRESHOLDS:
        graph = threshold_graph(nodes, edges, threshold)
        scores[threshold] = nx.eigenvector_centrality(
            graph, max_iter=1000, tol=1e-10, weight="strength"
        )
    return scores


def make_table_rows(
    nodes: dict[str, dict[str, str]],
    edges: list[dict[str, object]],
    summaries: dict[int, dict[str, int]],
    eigenvectors: dict[int, dict[str, float]],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    comparison_metrics = (
        ("Node count", "nodes", f"N = {len(nodes)}"),
        ("All edges", "edges", f"E = {len(edges)} (weight >= 1)"),
        ("Cross-state edges", "cross_state_edges", f"E = {len(edges)} total edges"),
        ("Isolated nodes", "isolated_nodes", f"N = {len(nodes)} nodes"),
        (
            "Cross-state co-occurrence weight",
            "cross_state_weight",
            "Sum of cross-state edge weights at each threshold",
        ),
    )
    for label, key, denominator in comparison_metrics:
        rows.append(
            {
                "section": "Threshold comparison",
                "metric": label,
                "weight_ge_1": summaries[1][key],
                "weight_ge_2": summaries[2][key],
                "denominator": denominator,
            }
        )

    for threshold in THRESHOLDS:
        cross_state_edges = sorted(
            (
                edge
                for edge in edges
                if int(edge["is_cross_state"]) == 1
                and int(edge["weight"]) >= threshold
            ),
            key=lambda edge: (
                -int(edge["weight"]),
                str(edge["source_label"]),
                str(edge["target_label"]),
            ),
        )
        total_cross_state_weight = summaries[threshold]["cross_state_weight"]
        pair_rows = (
            cross_state_edges[:TOP_PAIR_COUNT]
            if threshold == 1
            else cross_state_edges
        )
        for rank, edge in enumerate(pair_rows, start=1):
            weight = int(edge["weight"])
            source_files = edge["source_files"]
            rows.append(
                {
                    "section": "Top cross-state pairs",
                    "metric": (
                        f"Top {TOP_PAIR_COUNT} by edge weight"
                        if threshold == 1
                        else "All qualifying cross-state pairs ranked by edge weight"
                    ),
                    "threshold": f"weight >= {threshold}",
                    "rank": rank,
                    "source_id": edge["source_id"],
                    "target_id": edge["target_id"],
                    "source_label": edge["source_label"],
                    "target_label": edge["target_label"],
                    "weight": weight,
                    "source_files": "; ".join(source_files),
                    "source_files_count": len(source_files),
                    "cross_state_weight_share_pct": (
                        weight / total_cross_state_weight * 100
                        if total_cross_state_weight
                        else 0
                    ),
                    "denominator": (
                        f"Cross-state weight total at threshold >= {threshold}: "
                        f"{total_cross_state_weight}"
                    ),
                }
            )
    for threshold in THRESHOLDS:
        for node_id, node in nodes.items():
            rows.append(
                {
                    "section": "Node eigenvector centrality",
                    "metric": "Weighted eigenvector centrality",
                    "threshold": f"weight >= {threshold}",
                    "node_id": node_id,
                    "node_label": node["label"],
                    "state_tags": node.get("state_tags", ""),
                    "eigenvector_centrality": eigenvectors[threshold][node_id],
                    "denominator": (
                        f"Threshold graph: N = {len(nodes)} nodes, "
                        f"E = {summaries[threshold]['edges']} edges"
                    ),
                }
            )
    return rows


def draw_threshold_counts(
    axis: plt.Axes, summaries: dict[int, dict[str, int]], node_count: int, edge_count: int
) -> None:
    categories = (
        ("All edges", "edges", edge_count),
        ("Cross-state\nedges", "cross_state_edges", edge_count),
        ("Isolated\nnodes", "isolated_nodes", node_count),
    )
    positions = list(range(len(categories)))
    width = 0.34
    for offset, threshold in ((-width / 2, 1), (width / 2, 2)):
        values = [summaries[threshold][key] for _, key, _ in categories]
        bars = axis.bar(
            [position + offset for position in positions],
            values,
            width,
            color=THRESHOLD_COLORS[threshold],
            label=f"weight >= {threshold}",
            edgecolor="white",
        )
        for bar, (_, key, denominator) in zip(bars, categories):
            percentage = summaries[threshold][key] / denominator * 100 if denominator else 0
            height = bar.get_height()
            axis.annotate(
                f"{int(height)} ({percentage:.1f}%)",
                (bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8,
            )
    axis.set_xticks(positions, [category[0] for category in categories])
    axis.set_ylabel("Count")
    axis.set_ylim(bottom=0)
    axis.yaxis.set_major_locator(MaxNLocator(integer=True))
    axis.set_title("Counts by minimum edge weight")
    axis.grid(axis="y", color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    axis.legend(frameon=False)
    axis.text(
        0.5,
        -0.14,
        "Labels show count and share of denominator: E for edges, N for isolated nodes.",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=8,
        color="#555555",
    )


def draw_cross_state_pairs(
    axis: plt.Axes,
    edges: list[dict[str, object]],
    total_cross_state_weight: int,
    cross_state_edge_count: int,
) -> None:
    top_edges = sorted(
        (
            edge
            for edge in edges
            if int(edge["is_cross_state"]) == 1
        ),
        key=lambda edge: (
            -int(edge["weight"]),
            str(edge["source_label"]),
            str(edge["target_label"]),
        ),
    )[:TOP_PAIR_COUNT]
    labels = [
        f"{edge['source_label']} — {edge['target_label']}" for edge in top_edges
    ]
    weights = [int(edge["weight"]) for edge in top_edges]
    positions = list(range(len(top_edges)))
    axis.barh(positions, weights, color="#0072B2", edgecolor="white")
    axis.set_yticks(positions, labels=labels)
    axis.invert_yaxis()
    axis.set_xlim(left=0)
    axis.set_xlabel("Edge weight (co-occurrence strength)")
    axis.set_title("Top cross-state pairs by weight (weight >= 1)")
    axis.grid(axis="x", color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    for position, edge, weight in zip(positions, top_edges, weights):
        axis.annotate(
            f"{weight}  |  {len(edge['source_files'])} source files",
            (weight, position),
            xytext=(5, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=8,
        )
    axis.set_xlim(right=max(weights, default=0) * 1.35 or 1)
    axis.text(
        0.5,
        -0.14,
        f"Top {len(top_edges)} of {cross_state_edge_count} cross-state edges; "
        f"total cross-state co-occurrence weight = {total_cross_state_weight}.",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=8,
        color="#555555",
    )


def draw_all_threshold_two_pairs_from_table(
    axis: plt.Axes, table_path: Path
) -> None:
    required_fields = {
        "section",
        "threshold",
        "rank",
        "source_label",
        "target_label",
        "weight",
        "source_files_count",
        "weight_ge_2",
    }
    rows = read_csv(table_path, required_fields)
    qualifying_pairs = [
        row
        for row in rows
        if row["section"] == "Top cross-state pairs"
        and row["threshold"] == "weight >= 2"
    ]
    comparison = next(
        (
            row
            for row in rows
            if row["section"] == "Threshold comparison"
            and row["metric"] == "Cross-state edges"
        ),
        None,
    )
    if comparison is None:
        raise ValueError("Threshold comparison row for cross-state edges is missing")
    expected_count = int(comparison["weight_ge_2"])
    if len(qualifying_pairs) != expected_count:
        raise ValueError(
            "The summary table does not contain every cross-state pair with weight >= 2 "
            f"({len(qualifying_pairs)} rows found; expected {expected_count})"
        )

    qualifying_pairs.sort(key=lambda row: int(row["rank"]))
    labels = [
        f"{row['source_label']} — {row['target_label']}" for row in qualifying_pairs
    ]
    weights = [int(row["weight"]) for row in qualifying_pairs]
    positions = list(range(len(qualifying_pairs)))
    axis.barh(positions, weights, color="#0072B2", edgecolor="white")
    axis.set_yticks(positions, labels=labels)
    axis.invert_yaxis()
    axis.set_xlim(left=0)
    axis.set_xlabel("Edge weight (co-occurrence strength)")
    axis.set_title("All cross-state pairs with weight >= 2")
    axis.grid(axis="x", color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    for position, row, weight in zip(positions, qualifying_pairs, weights):
        axis.annotate(
            f"{weight}  |  {int(row['source_files_count'])} source files",
            (weight, position),
            xytext=(5, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=8,
        )
    axis.set_xlim(right=max(weights, default=0) * 1.35 or 1)
    axis.text(
        0.5,
        -0.08,
        f"All {len(qualifying_pairs)} qualifying pairs; bars ranked by weight.",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=8,
        color="#555555",
    )


def draw_top_threshold_eigenvectors(axis: plt.Axes, table_path: Path) -> None:
    rows = read_csv(
        table_path,
        {
            "section",
            "threshold",
            "node_id",
            "node_label",
            "state_tags",
            "eigenvector_centrality",
            "denominator",
        },
    )
    node_rows = [
        row
        for row in rows
        if row["section"] == "Node eigenvector centrality"
        and row["threshold"] == "weight >= 2"
    ]
    if not node_rows:
        raise ValueError("No eigenvector centrality rows for weight >= 2")
    node_rows.sort(
        key=lambda row: (
            -float(row["eigenvector_centrality"]),
            row["node_label"],
        )
    )
    top_nodes = node_rows[:12]
    positions = list(range(len(top_nodes)))
    axis.barh(
        positions,
        [float(row["eigenvector_centrality"]) for row in top_nodes],
        color=[
            MULTI_STATE_COLOR if ";" in row["state_tags"] else SINGLE_STATE_COLOR
            for row in top_nodes
        ],
        edgecolor="white",
    )
    axis.set_yticks(positions, labels=[row["node_label"] for row in top_nodes])
    axis.invert_yaxis()
    axis.set_xlim(left=0)
    axis.set_xlabel("Eigenvector centrality (edge strength)")
    axis.set_title("Top 12 eigenvector centrality, weight >= 2")
    axis.grid(axis="x", color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    axis.legend(
        handles=[
            Patch(facecolor=SINGLE_STATE_COLOR, label="Single-state"),
            Patch(facecolor=MULTI_STATE_COLOR, label="Multi-state"),
        ],
        loc="lower right",
        frameon=False,
    )
    axis.text(
        0.5,
        -0.14,
        f"{top_nodes[0]['denominator']}.",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=8,
        color="#555555",
    )


def save_chart(
    output_path: Path,
    title: str,
    draw_panel,
    panel_args: tuple,
    node_count: int,
    edge_count: int,
    figsize: tuple[float, float],
    caption_extra: str = "",
) -> None:
    fig, axis = plt.subplots(figsize=figsize)
    draw_panel(axis, *panel_args)
    fig.suptitle(title, fontsize=15)
    fig.text(
        0.5,
        0.025,
        f"Source: nodes.csv and edges.csv (N = {node_count} nodes, "
        f"E = {edge_count} edges). {caption_extra} "
        "Co-occurrence does not imply causation.",
        ha="center",
        va="bottom",
        fontsize=8.5,
        color="#555555",
    )
    fig.tight_layout(rect=(0.03, 0.1, 0.97, 0.92))
    fig.savefig(output_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    set_cjk_font()
    nodes, edges = load_data()
    summaries = summarize_thresholds(nodes, edges)
    eigenvectors = eigenvector_by_threshold(nodes, edges)
    table_rows = make_table_rows(nodes, edges, summaries, eigenvectors)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=TABLE_FIELDS)
        writer.writeheader()
        writer.writerows(table_rows)

    save_chart(
        OUTPUT_CHART_A,
        "A. Network counts by edge-weight threshold",
        draw_threshold_counts,
        (summaries, len(nodes), len(edges)),
        len(nodes),
        len(edges),
        (10, 7.5),
    )
    print(
        f"Saved {OUTPUT_CSV} and {OUTPUT_CHART_A} "
        f"(N={len(nodes)} nodes, E={len(edges)} edges)"
    )


if __name__ == "__main__":
    main()
