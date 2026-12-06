import csv
import math
from pathlib import Path
from typing import TypedDict

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Patch


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"
NODES_CSV = DATA_DIR / "nodes.csv"
EDGES_CSV = DATA_DIR / "edges.csv"
EDGES_WITH_QUOTES_CSV = DATA_DIR / "edges_with_quotes.csv"
OUTPUT_CSV = DATA_DIR / "jingke_links_and_quotes.csv"
OUTPUT_CHART_B = OUTPUT_DIR / "jingke_network_and_weights_B.png"
OUTPUT_CHART_C = OUTPUT_DIR / "jingke_network_and_weights_C.png"

JINGKE_LABEL = "荊軻"
DIRECT_EDGE_COUNT = 11
KEY_STATES = ("秦", "趙", "齊", "燕")
STATE_COLORS = {
    "秦": "#D55E00",
    "趙": "#0072B2",
    "齊": "#CC79A7",
    "燕": "#009E73",
    "Multi-state": "#7A68A6",
    "Other": "#777777",
}
IS_CROSS_STATE_COLOR = "#C2410C"
SAME_STATE_COLOR = "#AEB6BF"
FONT_CANDIDATES = (
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "Noto Sans CJK TC",
    "Source Han Sans CN",
    "Arial Unicode MS",
)
TABLE_FIELDS = (
    "edge_type",
    "source_id",
    "target_id",
    "source_label",
    "target_label",
    "source_states",
    "target_states",
    "is_cross_state",
    "weight",
    "source_degree",
    "target_degree",
    "source_weighted_degree",
    "target_weighted_degree",
    "source_betweenness_weighted",
    "target_betweenness_weighted",
    "source_eigenvector_centrality",
    "target_eigenvector_centrality",
    "source_files",
    "segment_ids",
    "quotes",
)


class Node(TypedDict):
    node_id: str
    label: str
    state_tags: str


class Edge(TypedDict):
    source_id: str
    target_id: str
    source_label: str
    target_label: str
    source_states: str
    target_states: str
    is_cross_state: int
    weight: int
    source_files: str
    segment_ids: str
    quotes: str


def read_csv(path: Path, required_fields: set[str]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{path} must contain columns: {', '.join(sorted(required_fields))}"
            )
        return list(reader)


def edge_key(source_id: str, target_id: str) -> frozenset[str]:
    return frozenset((source_id, target_id))


def load_inputs() -> tuple[dict[str, Node], list[Edge], nx.Graph, str]:
    node_rows = read_csv(NODES_CSV, {"node_id", "label", "state_tags"})
    edge_rows = read_csv(
        EDGES_CSV,
        {
            "source_id",
            "target_id",
            "source_label",
            "target_label",
            "source_states",
            "target_states",
            "is_cross_state",
            "weight",
            "source_files",
            "segment_ids",
        },
    )
    quote_rows = read_csv(
        EDGES_WITH_QUOTES_CSV,
        {"source_id", "target_id", "quotes_all"},
    )

    nodes: dict[str, Node] = {}
    jingke_ids = []
    for row in node_rows:
        node_id = row["node_id"].strip()
        label = row["label"].strip()
        if not node_id or node_id in nodes:
            raise ValueError(f"Empty or duplicate node_id: {node_id!r}")
        nodes[node_id] = Node(
            node_id=node_id,
            label=label,
            state_tags=row["state_tags"].strip(),
        )
        if label == JINGKE_LABEL:
            jingke_ids.append(node_id)
    if len(jingke_ids) != 1:
        raise ValueError(
            f"Expected exactly one node labeled {JINGKE_LABEL!r}; found {len(jingke_ids)}"
        )

    quotes_by_pair: dict[frozenset[str], str] = {}
    for row in quote_rows:
        key = edge_key(row["source_id"].strip(), row["target_id"].strip())
        if key in quotes_by_pair:
            raise ValueError(f"Duplicate quote edge: {sorted(key)}")
        quotes_by_pair[key] = row["quotes_all"]

    edges: list[Edge] = []
    graph = nx.Graph()
    graph.add_nodes_from(nodes)
    seen_pairs: set[frozenset[str]] = set()
    for row in edge_rows:
        source_id = row["source_id"].strip()
        target_id = row["target_id"].strip()
        if source_id not in nodes or target_id not in nodes:
            raise ValueError(
                f"Edge references an unknown node: {source_id!r}-{target_id!r}"
            )
        key = edge_key(source_id, target_id)
        if source_id == target_id or key in seen_pairs:
            raise ValueError(f"Self-loop or duplicate edge: {source_id!r}-{target_id!r}")
        seen_pairs.add(key)
        try:
            weight = int(row["weight"])
            is_cross_state = int(row["is_cross_state"])
        except ValueError as error:
            raise ValueError(
                f"Invalid edge weight or state flag: {source_id!r}-{target_id!r}"
            ) from error
        if weight <= 0 or is_cross_state not in (0, 1):
            raise ValueError(
                f"Invalid edge weight or state flag: {source_id!r}-{target_id!r}"
            )
        if key not in quotes_by_pair:
            raise ValueError(f"No matching quote row for edge {source_id!r}-{target_id!r}")
        edge = Edge(
            source_id=source_id,
            target_id=target_id,
            source_label=nodes[source_id]["label"],
            target_label=nodes[target_id]["label"],
            source_states=row["source_states"].strip(),
            target_states=row["target_states"].strip(),
            is_cross_state=is_cross_state,
            weight=weight,
            source_files=row["source_files"].strip(),
            segment_ids=row["segment_ids"].strip(),
            quotes=quotes_by_pair[key],
        )
        edges.append(edge)
        graph.add_edge(source_id, target_id, strength=weight, distance=1.0 / weight)

    return nodes, edges, graph, jingke_ids[0]


def state_set(state_tags: str) -> set[str]:
    return {state.strip() for state in state_tags.split(";") if state.strip()}


def select_network(
    nodes: dict[str, Node],
    edges: list[Edge],
    graph: nx.Graph,
    jingke_id: str,
) -> tuple[set[str], set[frozenset[str]], dict[str, str], set[str]]:
    direct_edges = [
        edge
        for edge in edges
        if jingke_id in (edge["source_id"], edge["target_id"])
    ]
    if len(direct_edges) != DIRECT_EDGE_COUNT:
        raise ValueError(
            f"Expected {DIRECT_EDGE_COUNT} direct Jing Ke edges; found {len(direct_edges)}"
        )
    direct_neighbors = {
        edge["target_id"] if edge["source_id"] == jingke_id else edge["source_id"]
        for edge in direct_edges
    }

    second_hop_nodes = set()
    for neighbor_id in direct_neighbors:
        second_hop_nodes.update(graph.neighbors(neighbor_id))
    second_hop_nodes -= direct_neighbors | {jingke_id}
    candidate_nodes = direct_neighbors | second_hop_nodes

    weighted_degree = dict(graph.degree(weight="strength"))
    key_actors: dict[str, str] = {}
    for state in KEY_STATES:
        eligible = [
            node_id
            for node_id in candidate_nodes
            if state in state_set(nodes[node_id]["state_tags"])
        ]
        if not eligible:
            raise ValueError(f"No Jing Ke ego/second-hop actor found for state {state!r}")
        key_actors[state] = min(
            eligible,
            key=lambda node_id: (
                -float(weighted_degree[node_id]),
                nodes[node_id]["label"],
            ),
        )

    key_actor_ids = set(key_actors.values())
    direct_edge_keys = {
        edge_key(edge["source_id"], edge["target_id"]) for edge in direct_edges
    }
    selected_edge_keys = set(direct_edge_keys)
    bridge_edges = [
        edge
        for edge in edges
        if edge_key(edge["source_id"], edge["target_id"]) not in direct_edge_keys
        and (
            (
                edge["source_id"] in direct_neighbors
                and edge["target_id"] in key_actor_ids
            )
            or (
                edge["target_id"] in direct_neighbors
                and edge["source_id"] in key_actor_ids
            )
        )
    ]
    selected_edge_keys.update(
        edge_key(edge["source_id"], edge["target_id"]) for edge in bridge_edges
    )
    selected_nodes = {jingke_id} | direct_neighbors | key_actor_ids
    return selected_nodes, selected_edge_keys, key_actors, direct_neighbors


def build_table_rows(
    nodes: dict[str, Node],
    edges: list[Edge],
    graph: nx.Graph,
    jingke_id: str,
    selected_edge_keys: set[frozenset[str]],
) -> list[dict[str, object]]:
    degree = dict(graph.degree())
    weighted_degree = dict(graph.degree(weight="strength"))
    betweenness = nx.betweenness_centrality(
        graph, normalized=True, weight="distance"
    )
    eigenvector = nx.eigenvector_centrality(
        graph, max_iter=1000, tol=1e-10, weight="strength"
    )
    rows = []
    for edge in edges:
        key = edge_key(edge["source_id"], edge["target_id"])
        if key not in selected_edge_keys:
            continue
        is_direct = jingke_id in (edge["source_id"], edge["target_id"])
        source_id = edge["source_id"]
        target_id = edge["target_id"]
        rows.append(
            {
                "edge_type": "direct" if is_direct else "2-hop bridge",
                "source_id": source_id,
                "target_id": target_id,
                "source_label": nodes[source_id]["label"],
                "target_label": nodes[target_id]["label"],
                "source_states": edge["source_states"],
                "target_states": edge["target_states"],
                "is_cross_state": edge["is_cross_state"],
                "weight": edge["weight"],
                "source_degree": degree[source_id],
                "target_degree": degree[target_id],
                "source_weighted_degree": weighted_degree[source_id],
                "target_weighted_degree": weighted_degree[target_id],
                "source_betweenness_weighted": betweenness[source_id],
                "target_betweenness_weighted": betweenness[target_id],
                "source_eigenvector_centrality": eigenvector[source_id],
                "target_eigenvector_centrality": eigenvector[target_id],
                "source_files": edge["source_files"],
                "segment_ids": edge["segment_ids"],
                "quotes": edge["quotes"],
            }
        )
    rows.sort(
        key=lambda row: (
            -int(row["weight"]),
            0 if row["edge_type"] == "direct" else 1,
            str(row["source_label"]),
            str(row["target_label"]),
        )
    )
    return rows


def set_cjk_font() -> str:
    installed = {font.name for font in font_manager.fontManager.ttflist}
    available = [name for name in FONT_CANDIDATES if name in installed]
    if available:
        plt.rcParams["font.sans-serif"] = available + ["DejaVu Sans"]
        font_family = available[0]
    else:
        print("Warning: no preferred CJK font found; labels may use font fallback.")
        font_family = "DejaVu Sans"
    plt.rcParams["axes.unicode_minus"] = False
    return font_family


def source_caption(node_count: int, edge_count: int, extra: str) -> str:
    return (
        f"Source: nodes.csv, edges.csv, edges_with_quotes.csv "
        f"(N = {node_count} nodes, E = {edge_count} edges). "
        f"{extra} Textual co-occurrence does not establish causation."
    )


def draw_direct_weights(
    axis: plt.Axes,
    nodes: dict[str, Node],
    edges: list[Edge],
    jingke_id: str,
    weighted_degree: float,
) -> None:
    direct_edges = [
        edge
        for edge in edges
        if jingke_id in (edge["source_id"], edge["target_id"])
    ]
    direct_edges.sort(
        key=lambda edge: (
            -edge["weight"],
            edge["target_label"] if edge["source_id"] == jingke_id else edge["source_label"],
        )
    )
    labels = [
        edge["target_label"] if edge["source_id"] == jingke_id else edge["source_label"]
        for edge in direct_edges
    ]
    positions = list(range(len(direct_edges)))
    weights = [edge["weight"] for edge in direct_edges]
    colors = [
        IS_CROSS_STATE_COLOR if edge["is_cross_state"] else SAME_STATE_COLOR
        for edge in direct_edges
    ]
    axis.barh(positions, weights, color=colors, edgecolor="white")
    axis.set_yticks(positions, labels=labels)
    axis.invert_yaxis()
    axis.set_xlim(left=0, right=max(weights) * 1.35)
    axis.set_xlabel("Co-occurrence edge weight")
    axis.set_title("All 11 direct links of 荊軻, ranked by weight")
    axis.grid(axis="x", color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    for position, edge, weight in zip(positions, direct_edges, weights):
        share = weight / weighted_degree * 100 if weighted_degree else 0
        axis.annotate(
            f"{weight}  |  {share:.1f}% of 荊軻 weighted degree",
            (weight, position),
            xytext=(5, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=8,
        )
    axis.legend(
        handles=[
            Patch(facecolor=SAME_STATE_COLOR, label="is_cross_state = 0"),
            Patch(facecolor=IS_CROSS_STATE_COLOR, label="is_cross_state = 1"),
        ],
        loc="lower right",
        frameon=False,
    )


def state_group(node: Node) -> str:
    states = state_set(node["state_tags"])
    if len(states) > 1:
        return "Multi-state"
    if states:
        state = next(iter(states))
        return state if state in STATE_COLORS else "Other"
    return "Other"


def draw_ego_bridges(
    axis: plt.Axes,
    nodes: dict[str, Node],
    edges: list[Edge],
    graph: nx.Graph,
    jingke_id: str,
    selected_nodes: set[str],
    selected_edge_keys: set[frozenset[str]],
    key_actors: dict[str, str],
    font_family: str,
) -> None:
    subgraph = nx.Graph()
    for node_id in selected_nodes:
        subgraph.add_node(
            node_id,
            label=nodes[node_id]["label"],
            state_group=state_group(nodes[node_id]),
            weighted_degree=graph.degree(node_id, weight="strength"),
        )
    chosen_edges = [
        edge
        for edge in edges
        if edge_key(edge["source_id"], edge["target_id"]) in selected_edge_keys
    ]
    for edge in chosen_edges:
        subgraph.add_edge(
            edge["source_id"],
            edge["target_id"],
            weight=edge["weight"],
            is_cross_state=edge["is_cross_state"],
        )

    positions = nx.spring_layout(
        subgraph,
        seed=42,
        weight="weight",
        k=1.25 / math.sqrt(max(len(subgraph), 1)),
        iterations=400,
    )
    same_state_edges = [
        (source, target)
        for source, target, attributes in subgraph.edges(data=True)
        if not attributes["is_cross_state"]
    ]
    cross_state_edges = [
        (source, target)
        for source, target, attributes in subgraph.edges(data=True)
        if attributes["is_cross_state"]
    ]
    nx.draw_networkx_edges(
        subgraph,
        positions,
        edgelist=same_state_edges,
        edge_color=SAME_STATE_COLOR,
        width=[0.6 + 0.6 * subgraph.edges[edge]["weight"] for edge in same_state_edges],
        alpha=0.68,
        style="solid",
        ax=axis,
    )
    nx.draw_networkx_edges(
        subgraph,
        positions,
        edgelist=cross_state_edges,
        edge_color=IS_CROSS_STATE_COLOR,
        width=[0.6 + 0.6 * subgraph.edges[edge]["weight"] for edge in cross_state_edges],
        alpha=0.88,
        style="dashed",
        ax=axis,
    )
    for group in sorted({attributes["state_group"] for _, attributes in subgraph.nodes(data=True)}):
        group_nodes = [
            node_id
            for node_id, attributes in subgraph.nodes(data=True)
            if attributes["state_group"] == group
        ]
        nx.draw_networkx_nodes(
            subgraph,
            positions,
            nodelist=group_nodes,
            node_color=STATE_COLORS.get(group, STATE_COLORS["Other"]),
            node_size=[
                subgraph.nodes[node_id]["weighted_degree"] * 28 for node_id in group_nodes
            ],
            edgecolors=[
                "#202124" if node_id == jingke_id else "white" for node_id in group_nodes
            ],
            linewidths=[2.0 if node_id == jingke_id else 1.0 for node_id in group_nodes],
            alpha=0.94,
            ax=axis,
        )

    labels = {node_id: nodes[node_id]["label"] for node_id in subgraph.nodes}
    nx.draw_networkx_labels(
        subgraph,
        positions,
        labels=labels,
        font_size=9,
        font_family=font_family,
        font_color="#202124",
        bbox={
            "boxstyle": "round,pad=0.15",
            "facecolor": "white",
            "edgecolor": "#D5D9DD",
            "linewidth": 0.4,
            "alpha": 0.9,
        },
        ax=axis,
    )

    state_handles = [
        Patch(facecolor=STATE_COLORS[group], label=group)
        for group in sorted({attributes["state_group"] for _, attributes in subgraph.nodes(data=True)})
    ]
    edge_handles = [
        Line2D([0], [0], color=SAME_STATE_COLOR, lw=1.5, label="Same-state edge"),
        Line2D(
            [0],
            [0],
            color=IS_CROSS_STATE_COLOR,
            lw=1.5,
            linestyle="--",
            label="Cross-state edge",
        ),
    ]
    axis.legend(
        handles=state_handles + edge_handles,
        loc="upper left",
        frameon=True,
        fontsize=8,
        ncol=2,
    )
    axis.set_title("荊軻 ego network and selected two-hop bridges")
    axis.set_axis_off()
    axis.margins(0.18)
    key_labels = ", ".join(
        f"{state}: {nodes[node_id]['label']}" for state, node_id in key_actors.items()
    )
    axis.text(
        0.5,
        -0.035,
        f"Key state actors (highest weighted degree in the two-hop neighborhood): {key_labels}",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=8,
        color="#555555",
    )


def draw_subgroup_whole_network_eigenvector(
    axis: plt.Axes,
    nodes: dict[str, Node],
    graph: nx.Graph,
    selected_nodes: set[str],
) -> int:
    eigenvector = nx.eigenvector_centrality(
        graph, max_iter=1000, tol=1e-10, weight="strength"
    )
    top_nodes = sorted(
        selected_nodes,
        key=lambda node_id: (-eigenvector[node_id], nodes[node_id]["label"]),
    )[:12]
    positions = list(range(len(top_nodes)))
    axis.barh(
        positions,
        [eigenvector[node_id] for node_id in top_nodes],
        color=[
            STATE_COLORS.get(state_group(nodes[node_id]), STATE_COLORS["Other"])
            for node_id in top_nodes
        ],
        edgecolor="white",
    )
    axis.set_yticks(
        positions, labels=[nodes[node_id]["label"] for node_id in top_nodes]
    )
    axis.invert_yaxis()
    axis.set_xlim(left=0)
    axis.set_xlabel("Whole-network eigenvector centrality (edge strength)")
    axis.set_title("Top Jing Ke subgroup nodes by whole-network eigenvector centrality")
    axis.grid(axis="x", color="#D9DDE2", linewidth=0.7)
    axis.set_axisbelow(True)
    groups = sorted({state_group(nodes[node_id]) for node_id in top_nodes})
    axis.legend(
        handles=[
            Patch(facecolor=STATE_COLORS[group], label=group) for group in groups
        ],
        loc="lower right",
        frameon=False,
    )
    axis.text(
        0.5,
        -0.14,
        f"Scores calculated on the full network (N = {graph.number_of_nodes()}, "
        f"E = {graph.number_of_edges()}); ranked only among "
        f"{len(selected_nodes)} Jing Ke subgroup nodes.",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=8,
        color="#555555",
    )
    return len(top_nodes)


def save_chart_a(
    nodes: dict[str, Node],
    edges: list[Edge],
    jingke_id: str,
    weighted_degree: float,
) -> None:
    fig, axis = plt.subplots(figsize=(12, 8))
    draw_direct_weights(axis, nodes, edges, jingke_id, weighted_degree)
    fig.suptitle("A. 荊軻 direct-neighbor weights", fontsize=15)
    fig.text(
        0.5,
        0.025,
        source_caption(
            len(nodes),
            len(edges),
            f"11 direct edges; 荊軻 weighted degree = {weighted_degree:g}.",
        ),
        ha="center",
        va="bottom",
        fontsize=8.5,
        color="#555555",
    )
    fig.tight_layout(rect=(0.03, 0.09, 0.97, 0.92))
    fig.savefig(OUTPUT_CHART_A, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def save_chart_b(
    nodes: dict[str, Node],
    edges: list[Edge],
    graph: nx.Graph,
    jingke_id: str,
    selected_nodes: set[str],
    selected_edge_keys: set[frozenset[str]],
    key_actors: dict[str, str],
    font_family: str,
) -> None:
    fig, axis = plt.subplots(figsize=(14, 11))
    draw_ego_bridges(
        axis,
        nodes,
        edges,
        graph,
        jingke_id,
        selected_nodes,
        selected_edge_keys,
        key_actors,
        font_family,
    )
    fig.suptitle("B. 荊軻 ego and bridge subgraph", fontsize=15)
    bridge_summary = (
        f"Subgraph: N = {len(selected_nodes)} nodes, "
        f"E = {len(selected_edge_keys)} edges."
    )
    fig.text(
        0.5,
        0.025,
        source_caption(len(nodes), len(edges), bridge_summary),
        ha="center",
        va="bottom",
        fontsize=8.5,
        color="#555555",
    )
    fig.tight_layout(rect=(0.03, 0.08, 0.97, 0.92))
    fig.savefig(OUTPUT_CHART_B, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def save_chart_c(
    nodes: dict[str, Node],
    graph: nx.Graph,
    selected_nodes: set[str],
) -> None:
    fig, axis = plt.subplots(figsize=(10, 8))
    ranked_node_count = draw_subgroup_whole_network_eigenvector(
        axis, nodes, graph, selected_nodes
    )
    fig.suptitle("C. Jing Ke subgroup ranked by whole-network eigenvector", fontsize=15)
    fig.text(
        0.5,
        0.025,
        source_caption(
            len(nodes),
            graph.number_of_edges(),
            f"Top {ranked_node_count} nodes from the Jing Ke subgroup; "
            f"scores use the full network; only subgroup nodes are ranked.",
        ),
        ha="center",
        va="bottom",
        fontsize=8.5,
        color="#555555",
    )
    fig.tight_layout(rect=(0.03, 0.09, 0.97, 0.92))
    fig.savefig(OUTPUT_CHART_C, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    font_family = set_cjk_font()
    nodes, edges, graph, jingke_id = load_inputs()
    selected_nodes, selected_edge_keys, key_actors, _ = select_network(
        nodes, edges, graph, jingke_id
    )
    metrics_rows = build_table_rows(
        nodes, edges, graph, jingke_id, selected_edge_keys
    )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=TABLE_FIELDS)
        writer.writeheader()
        writer.writerows(metrics_rows)

    save_chart_b(
        nodes,
        edges,
        graph,
        jingke_id,
        selected_nodes,
        selected_edge_keys,
        key_actors,
        font_family,
    )
    save_chart_c(nodes, graph, selected_nodes)
    direct_count = sum(row["edge_type"] == "direct" for row in metrics_rows)
    bridge_count = len(metrics_rows) - direct_count
    print(
        f"Saved {OUTPUT_CSV}, {OUTPUT_CHART_B}, and {OUTPUT_CHART_C} "
        f"({direct_count} direct edges, {bridge_count} selected bridge edges; "
        f"N={len(nodes)}, E={len(edges)})"
    )


if __name__ == "__main__":
    main()
