import csv
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib import font_manager
from matplotlib.patches import Patch


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"
NODES_CSV = DATA_DIR / "nodes.csv"
EDGES_CSV = DATA_DIR / "edges.csv"
SEGMENTS_CSV = DATA_DIR / "segments.csv"
OUTPUT_CSV = DATA_DIR / "actor_centrality_table.csv"
OUTPUT_CHART_C = OUTPUT_DIR / "centrality_comparison_C.png"
OUTPUT_CHART_D = OUTPUT_DIR / "centrality_comparison_D.png"
OUTPUT_CHART_E = OUTPUT_DIR / "centrality_comparison_E.png"

EXPECTED_COUNTS = {"nodes": 64, "edges": 205, "segments": 201, "texts": 9}
TABLE_FIELDS = (
    "node_id",
    "label",
    "state_tags",
    "role",
    "segment_mentions",
    "degree",
    "weighted_degree",
    "betweenness_weighted",
    "eigenvector_centrality",
)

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


def read_csv(path: Path, required_fields: set[str]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{path} must contain columns: {', '.join(sorted(required_fields))}"
            )
        return list(reader)


def load_graph() -> tuple[nx.Graph, list[dict[str, str]], int, int]:
    node_rows = read_csv(
        NODES_CSV,
        {"node_id", "label", "state_tags", "role", "segment_mentions"},
    )
    edge_rows = read_csv(EDGES_CSV, {"source_id", "target_id", "weight"})
    segment_rows = read_csv(SEGMENTS_CSV, {"source_file", "segment_number", "text"})
    text_count = len({row["source_file"].strip() for row in segment_rows})
    actual_counts = {
        "nodes": len(node_rows),
        "edges": len(edge_rows),
        "segments": len(segment_rows),
        "texts": text_count,
    }
    if actual_counts != EXPECTED_COUNTS:
        raise ValueError(
            f"Expected dataset counts {EXPECTED_COUNTS}, found {actual_counts}"
        )

    graph = nx.Graph()
    for row in node_rows:
        node_id = row["node_id"].strip()
        if not node_id or node_id in graph:
            raise ValueError(f"Empty or duplicate node_id: {node_id!r}")
        try:
            mentions = int(row["segment_mentions"])
        except ValueError as error:
            raise ValueError(
                f"Invalid segment_mentions for node {node_id!r}"
            ) from error
        if mentions < 0:
            raise ValueError(f"Negative segment_mentions for node {node_id!r}")
        graph.add_node(
            node_id,
            label=row["label"].strip(),
            state_tags=row["state_tags"].strip(),
            role=row["role"].strip(),
            segment_mentions=mentions,
        )

    for row in edge_rows:
        source_id = row["source_id"].strip()
        target_id = row["target_id"].strip()
        if source_id not in graph or target_id not in graph:
            raise ValueError(
                f"Edge references an unknown node: {source_id!r}, {target_id!r}"
            )
        if source_id == target_id or graph.has_edge(source_id, target_id):
            raise ValueError(f"Self-loop or duplicate edge: {source_id!r}-{target_id!r}")
        try:
            strength = float(row["weight"])
        except ValueError as error:
            raise ValueError(
                f"Invalid edge strength for {source_id!r}-{target_id!r}"
            ) from error
        if not math.isfinite(strength) or strength <= 0:
            raise ValueError(
                f"Edge strength must be positive for {source_id!r}-{target_id!r}"
            )
        graph.add_edge(
            source_id,
            target_id,
            strength=strength,
            distance=1.0 / strength,
        )
    return graph, node_rows, len(segment_rows), text_count


def calculate_metrics(graph: nx.Graph) -> dict[str, dict[str, float | int]]:
    betweenness = nx.betweenness_centrality(
        graph, normalized=True, weight="distance"
    )
    eigenvector = nx.eigenvector_centrality(
        graph, max_iter=1000, tol=1e-10, weight="strength"
    )
    return {
        node_id: {
            "degree": graph.degree[node_id],
            "weighted_degree": graph.degree(node_id, weight="strength"),
            "betweenness_weighted": betweenness[node_id],
            "eigenvector_centrality": eigenvector[node_id],
        }
        for node_id in graph.nodes
    }


def make_table_rows(
    graph: nx.Graph,
    node_rows: list[dict[str, str]],
    metrics: dict[str, dict[str, float | int]],
) -> list[dict[str, str | int | float]]:
    rows: list[dict[str, str | int | float]] = []
    groups: dict[str, list[dict[str, float | int]]] = {
        "Multi-state": [],
        "Single-state": [],
    }
    for source_row in node_rows:
        node_id = source_row["node_id"].strip()
        node = graph.nodes[node_id]
        actor_metrics = metrics[node_id]
        rows.append(
            {
                "node_id": node_id,
                "label": node["label"],
                "state_tags": node["state_tags"],
                "role": node["role"],
                "segment_mentions": node["segment_mentions"],
                **actor_metrics,
            }
        )
        group_name = "Multi-state" if ";" in node["state_tags"] else "Single-state"
        groups[group_name].append(actor_metrics)

    for group_name, actors in groups.items():
        summary: dict[str, str | int | float] = {
            "node_id": f"SUMMARY_{group_name.upper().replace('-', '_').replace(' ', '_')}",
            "label": f"{group_name} summary (n={len(actors)})",
            "state_tags": "",
            "role": "Group mean; summary row, not an actor",
            "segment_mentions": "",
        }
        for field in (
            "degree",
            "weighted_degree",
            "betweenness_weighted",
            "eigenvector_centrality",
        ):
            summary[field] = sum(float(actor[field]) for actor in actors) / len(actors)
        rows.append(summary)
    return rows


def set_cjk_font() -> None:
    installed = {font.name for font in font_manager.fontManager.ttflist}
    available = [name for name in FONT_CANDIDATES if name in installed]
    if available:
        plt.rcParams["font.sans-serif"] = available + ["DejaVu Sans"]
    else:
        print("Warning: no preferred CJK font found; labels may use font fallback.")
    plt.rcParams["axes.unicode_minus"] = False


def source_caption(segment_count: int, text_count: int) -> str:
    return (
        f"Source: {text_count} Shiji texts "
        f"(N = {EXPECTED_COUNTS['nodes']} nodes, {EXPECTED_COUNTS['edges']} edges, "
        f"{segment_count} segments). Co-occurrence indicates textual association, "
        "not causation."
    )


def top_weighted_degree_nodes(
    graph: nx.Graph,
    metrics: dict[str, dict[str, float | int]],
    limit: int = 12,
) -> list[str]:
    return sorted(
        graph.nodes,
        key=lambda node_id: (
            -float(metrics[node_id]["weighted_degree"]),
            graph.nodes[node_id]["label"],
        ),
    )[:limit]


def top_multistate_nodes(
    graph: nx.Graph,
    metrics: dict[str, dict[str, float | int]],
    ranking_metric: str,
    limit: int = 10,
) -> list[str]:
    node_ids = [
        node_id for node_id in graph.nodes if ";" in graph.nodes[node_id]["state_tags"]
    ]
    return sorted(
        node_ids,
        key=lambda node_id: (
            -float(metrics[node_id][ranking_metric]),
            graph.nodes[node_id]["label"],
        ),
    )[:limit]


def draw_panel_a(
    axis: plt.Axes, graph: nx.Graph, metrics: dict[str, dict[str, float | int]]
) -> None:
    top_nodes = top_weighted_degree_nodes(graph, metrics)
    labels = [graph.nodes[node_id]["label"] for node_id in top_nodes]
    values = [float(metrics[node_id]["weighted_degree"]) for node_id in top_nodes]
    colors = [
        MULTI_STATE_COLOR if ";" in graph.nodes[node_id]["state_tags"] else SINGLE_STATE_COLOR
        for node_id in top_nodes
    ]
    positions = list(range(len(top_nodes)))
    axis.barh(positions, values, color=colors, edgecolor="white")
    axis.set_yticks(positions, labels=labels)
    axis.invert_yaxis()
    axis.set_xlim(left=0)
    axis.set_xlabel("Weighted degree (co-occurrence strength)")
    axis.set_title("Top 12 nodes by weighted degree")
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


def draw_panel_b(
    axis: plt.Axes, graph: nx.Graph, metrics: dict[str, dict[str, float | int]]
) -> None:
    draw_scatter(
        axis,
        graph,
        metrics,
        y_metric="weighted_degree",
        y_label="Weighted degree (co-occurrence strength)",
        title="Degree vs. weighted degree",
        ranking_metric="weighted_degree",
    )


def draw_panel_c(
    axis: plt.Axes, graph: nx.Graph, metrics: dict[str, dict[str, float | int]]
) -> None:
    top_nodes = sorted(
        graph.nodes,
        key=lambda node_id: (
            -float(metrics[node_id]["betweenness_weighted"]),
            graph.nodes[node_id]["label"],
        ),
    )[:12]
    positions = list(range(len(top_nodes)))
    axis.barh(
        positions,
        [float(metrics[node_id]["betweenness_weighted"]) for node_id in top_nodes],
        color=[
            MULTI_STATE_COLOR if ";" in graph.nodes[node_id]["state_tags"] else SINGLE_STATE_COLOR
            for node_id in top_nodes
        ],
        edgecolor="white",
    )
    axis.set_yticks(
        positions, labels=[graph.nodes[node_id]["label"] for node_id in top_nodes]
    )
    axis.invert_yaxis()
    axis.set_xlim(left=0)
    axis.set_xlabel("Betweenness (inverse-strength distance)")
    axis.set_title("Top 12 nodes by weighted betweenness")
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


def draw_panel_d(
    axis: plt.Axes, graph: nx.Graph, metrics: dict[str, dict[str, float | int]]
) -> None:
    draw_scatter(
        axis,
        graph,
        metrics,
        y_metric="betweenness_weighted",
        y_label="Betweenness (inverse-strength distance)",
        title="Degree vs. weighted betweenness",
        ranking_metric="betweenness_weighted",
    )


def draw_panel_e(
    axis: plt.Axes, graph: nx.Graph, metrics: dict[str, dict[str, float | int]]
) -> None:
    top_nodes = sorted(
        graph.nodes,
        key=lambda node_id: (
            -float(metrics[node_id]["eigenvector_centrality"]),
            graph.nodes[node_id]["label"],
        ),
    )[:12]
    positions = list(range(len(top_nodes)))
    axis.barh(
        positions,
        [float(metrics[node_id]["eigenvector_centrality"]) for node_id in top_nodes],
        color=[
            MULTI_STATE_COLOR if ";" in graph.nodes[node_id]["state_tags"] else SINGLE_STATE_COLOR
            for node_id in top_nodes
        ],
        edgecolor="white",
    )
    axis.set_yticks(
        positions, labels=[graph.nodes[node_id]["label"] for node_id in top_nodes]
    )
    axis.invert_yaxis()
    axis.set_xlim(left=0)
    axis.set_xlabel("Eigenvector centrality (weighted by co-occurrence strength)")
    axis.set_title("Top 12 nodes by eigenvector centrality")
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


def draw_scatter(
    axis: plt.Axes,
    graph: nx.Graph,
    metrics: dict[str, dict[str, float | int]],
    y_metric: str,
    y_label: str,
    title: str,
    ranking_metric: str,
) -> None:
    node_ids = list(graph.nodes)
    axis.scatter(
        [int(metrics[node_id]["degree"]) for node_id in node_ids],
        [float(metrics[node_id][y_metric]) for node_id in node_ids],
        s=[float(metrics[node_id]["weighted_degree"]) * 7 for node_id in node_ids],
        color=[
            MULTI_STATE_COLOR if ";" in graph.nodes[node_id]["state_tags"] else SINGLE_STATE_COLOR
            for node_id in node_ids
        ],
        alpha=0.55,
        edgecolors="white",
        linewidths=0.45,
    )
    label_nodes = top_multistate_nodes(graph, metrics, ranking_metric)
    if y_metric == "weighted_degree":
        label_offsets = (
            (-10, 14),
            (10, 14),
            (10, 14),
            (-10, 14),
            (10, 14),
            (-10, -18),
            (10, 14),
            (10, -18),
            (-10, 14),
            (10, 14),
        )
    else:
        label_offsets = (
            (-10, 14),
            (10, 14),
            (-10, -16),
            (10, 12),
            (-10, -16),
            (10, 14),
            (10, -16),
            (-10, 12),
            (10, 28),
            (-10, 28),
        )
    for node_id, offset in zip(label_nodes, label_offsets):
        axis.annotate(
            graph.nodes[node_id]["label"],
            (
                int(metrics[node_id]["degree"]),
                float(metrics[node_id][y_metric]),
            ),
            xytext=offset,
            textcoords="offset points",
            ha="right" if offset[0] < 0 else "left",
            va="center",
            fontsize=9,
            bbox={
                "boxstyle": "round,pad=0.15",
                "facecolor": "white",
                "edgecolor": "#D9DDE2",
                "linewidth": 0.45,
                "alpha": 0.9,
            },
            arrowprops={
                "arrowstyle": "-",
                "color": "#68717A",
                "linewidth": 0.65,
                "alpha": 0.65,
                "shrinkA": 2,
                "shrinkB": 4,
            },
        )
    axis.set_xlim(left=0)
    axis.set_ylim(bottom=0)
    axis.set_xlabel("Degree")
    axis.set_ylabel(y_label)
    ranking_label = {
        "weighted_degree": "weighted degree",
        "betweenness_weighted": "weighted betweenness",
    }[ranking_metric]
    axis.set_title(
        f"{title}\nLabels: top {len(label_nodes)} multi-state by {ranking_label}"
    )
    axis.grid(color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    axis.legend(
        handles=[
            Patch(facecolor=SINGLE_STATE_COLOR, label="Single-state"),
            Patch(facecolor=MULTI_STATE_COLOR, label="Multi-state"),
        ],
        loc="upper left",
        frameon=False,
    )


def save_chart(
    output_path: Path,
    title: str,
    segment_count: int,
    text_count: int,
    draw_panel,
    graph: nx.Graph,
    metrics: dict[str, dict[str, float | int]],
    figsize: tuple[float, float],
) -> None:
    fig, axis = plt.subplots(figsize=figsize)
    draw_panel(axis, graph, metrics)
    fig.suptitle(title, fontsize=15)
    fig.text(
        0.5,
        0.025,
        source_caption(segment_count, text_count),
        ha="center",
        va="bottom",
        fontsize=8.5,
        color="#555555",
    )
    fig.tight_layout(rect=(0.03, 0.09, 0.97, 0.92))
    fig.savefig(output_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    set_cjk_font()
    graph, node_rows, segment_count, text_count = load_graph()
    metrics = calculate_metrics(graph)
    table_rows = make_table_rows(graph, node_rows, metrics)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=TABLE_FIELDS)
        writer.writeheader()
        writer.writerows(table_rows)

    save_chart(
        OUTPUT_CHART_C,
        "C. Top 12 by weighted betweenness",
        segment_count,
        text_count,
        draw_panel_c,
        graph,
        metrics,
        (9, 7.5),
    )
    save_chart(
        OUTPUT_CHART_D,
        "D. Degree vs. weighted betweenness",
        segment_count,
        text_count,
        draw_panel_d,
        graph,
        metrics,
        (10, 7.5),
    )
    save_chart(
        OUTPUT_CHART_E,
        "E. Top 12 by eigenvector centrality",
        segment_count,
        text_count,
        draw_panel_e,
        graph,
        metrics,
        (9, 7.5),
    )
    print(
        f"Saved {OUTPUT_CSV}, {OUTPUT_CHART_C}, {OUTPUT_CHART_D}, "
        f"and {OUTPUT_CHART_E} "
        f"({graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges, "
        f"{segment_count} segments across {text_count} texts)"
    )


if __name__ == "__main__":
    main()
