import csv
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import Bbox


PROJECT_DIR = Path(__file__).resolve().parent.parent
NODES_CSV = PROJECT_DIR / "data" / "nodes.csv"
EDGES_CSV = PROJECT_DIR / "data" / "edges.csv"
OUTPUT_PNG = PROJECT_DIR / "output" / "social_network.png"

STATE_COLORS = {
    "秦": "#D55E00",
    "趙": "#0072B2",
    "燕": "#009E73",
    "齊": "#CC79A7",
    "魏": "#E69F00",
    "楚": "#56B4E9",
    "衛": "#7A68A6",
    "宋": "#666666",
}
CROSS_STATE_COLOR = "#C2410C"
SAME_STATE_COLOR = "#AEB6BF"
FONT_FAMILY = "Microsoft YaHei"


def load_graph() -> nx.Graph:
    graph = nx.Graph()

    with NODES_CSV.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required_fields = {"node_id", "label", "state_tags", "segment_mentions"}
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{NODES_CSV} must contain columns: "
                f"{', '.join(sorted(required_fields))}"
            )

        for row in reader:
            node_id = row["node_id"].strip()
            if not node_id or node_id in graph:
                raise ValueError(f"Empty or duplicate node_id: {node_id!r}")
            try:
                segment_mentions = int(row["segment_mentions"])
            except ValueError as error:
                raise ValueError(
                    f"Invalid segment_mentions for node {node_id!r}"
                ) from error

            states = [state.strip() for state in row["state_tags"].split(";") if state.strip()]
            graph.add_node(
                node_id,
                label=row["label"].strip(),
                state_tags=states,
                segment_mentions=segment_mentions,
            )

    with EDGES_CSV.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required_fields = {
            "source_id",
            "target_id",
            "weight",
            "is_cross_state",
        }
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{EDGES_CSV} must contain columns: "
                f"{', '.join(sorted(required_fields))}"
            )

        for row in reader:
            source_id = row["source_id"].strip()
            target_id = row["target_id"].strip()
            if source_id not in graph or target_id not in graph:
                raise ValueError(
                    f"Edge references an unknown node: {source_id!r}, {target_id!r}"
                )
            if source_id == target_id or graph.has_edge(source_id, target_id):
                raise ValueError(
                    f"Self-loop or duplicate edge: {source_id!r}, {target_id!r}"
                )
            try:
                weight = int(row["weight"])
                is_cross_state = int(row["is_cross_state"])
            except ValueError as error:
                raise ValueError(
                    f"Invalid weight or is_cross_state for edge "
                    f"{source_id!r}-{target_id!r}"
                ) from error
            if weight < 1 or is_cross_state not in (0, 1):
                raise ValueError(
                    f"Invalid edge values for {source_id!r}-{target_id!r}"
                )

            graph.add_edge(
                source_id,
                target_id,
                weight=weight,
                is_cross_state=is_cross_state,
            )

    if graph.number_of_nodes() == 0:
        raise ValueError(f"No nodes found in {NODES_CSV}")
    return graph


def layout_components(graph: nx.Graph) -> dict[str, tuple[float, float]]:
    components = sorted(
        nx.connected_components(graph),
        key=lambda component: (-len(component), min(component)),
    )
    positions = {}
    right_edge = 0.0

    for index, component in enumerate(components):
        subgraph = graph.subgraph(component)
        if len(component) == 1:
            local_positions = {next(iter(component)): (0.0, 0.0)}
        else:
            local_positions = nx.spring_layout(
                subgraph,
                seed=42 + index,
                weight="weight",
                k=2.0 / math.sqrt(len(component)),
                iterations=350,
            )

        scale = 1.0 if index == 0 else min(
            1.0, max(0.65, math.sqrt(len(component) / len(components[0])))
        )
        xs = [point[0] * scale for point in local_positions.values()]
        ys = [point[1] * scale for point in local_positions.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        x_offset = -min_x if index == 0 else right_edge + 0.35 - min_x
        y_offset = -(min_y + max_y) / 2

        for node_id, (x, y) in local_positions.items():
            positions[node_id] = (x * scale + x_offset, y * scale + y_offset)
        right_edge = max(positions[node_id][0] for node_id in component)

    return positions


def draw_labels(
    axis: plt.Axes,
    graph: nx.Graph,
    positions: dict[str, tuple[float, float]],
    node_sizes: dict[str, float],
    font_size: int = 10,
) -> None:
    annotations = {}
    for node_id, position in positions.items():
        annotations[node_id] = axis.annotate(
            graph.nodes[node_id]["label"],
            xy=position,
            xytext=(0, 16),
            textcoords="offset points",
            ha="center",
            va="center",
            fontsize=font_size,
            fontfamily=FONT_FAMILY,
            fontweight="normal",
            color="#202124",
            bbox={
                "boxstyle": "round,pad=0.18",
                "facecolor": "white",
                "edgecolor": "#D5D9DD",
                "linewidth": 0.35,
                "alpha": 0.94,
            },
            arrowprops={
                "arrowstyle": "-",
                "color": "#6B7280",
                "linewidth": 0.55,
                "alpha": 0.65,
                "shrinkA": 2,
                "shrinkB": 4,
            },
            zorder=4,
        )

    axis.figure.canvas.draw()
    renderer = axis.figure.canvas.get_renderer()
    pixels_per_point = axis.figure.dpi / 72
    node_centers = {
        node_id: axis.transData.transform(position)
        for node_id, position in positions.items()
    }
    node_boxes = {}
    for node_id, (center_x, center_y) in node_centers.items():
        radius = (math.sqrt(node_sizes[node_id]) / 2 + 2) * pixels_per_point
        node_boxes[node_id] = Bbox.from_bounds(
            center_x - radius, center_y - radius, radius * 2, radius * 2
        )

    label_boxes = []
    directions = (
        (0, 1),
        (1, 1),
        (1, 0),
        (1, -1),
        (0, -1),
        (-1, -1),
        (-1, 0),
        (-1, 1),
    )
    priorities = sorted(
        positions,
        key=lambda node_id: (-graph.degree[node_id], node_id),
    )

    for node_id in priorities:
        annotation = annotations[node_id]
        text_box = annotation.get_bbox_patch().get_window_extent(renderer)
        width, height = text_box.width, text_box.height
        center_x, center_y = node_centers[node_id]
        candidates = []

        for radius in (18, 26, 34, 42, 50, 58, 66):
            for dx, dy in directions:
                length = math.hypot(dx, dy)
                offset_x = radius * dx / length
                offset_y = radius * dy / length
                box_center_x = center_x + offset_x * pixels_per_point
                box_center_y = center_y + offset_y * pixels_per_point
                box = Bbox.from_bounds(
                    box_center_x - width / 2,
                    box_center_y - height / 2,
                    width,
                    height,
                ).expanded(1.25, 1.35)
                node_collisions = sum(
                    box.overlaps(other_box)
                    for other_id, other_box in node_boxes.items()
                    if other_id != node_id
                )
                label_collisions = sum(box.overlaps(other_box) for other_box in label_boxes)
                score = node_collisions * 10000 + label_collisions * 1000000 + radius
                candidates.append((score, offset_x, offset_y, box))
                if node_collisions == 0 and label_collisions == 0:
                    break
            if candidates and candidates[-1][0] == radius:
                break

        _, offset_x, offset_y, chosen_box = min(candidates, key=lambda item: item[0])
        annotation.set_position((offset_x, offset_y))
        label_boxes.append(chosen_box)


def plot_graph(graph: nx.Graph) -> None:
    plt.rcParams["font.family"] = FONT_FAMILY
    plt.rcParams["axes.unicode_minus"] = False

    node_ids = list(graph.nodes)
    positions = layout_components(graph)
    node_colors = [
        STATE_COLORS.get(graph.nodes[node_id]["state_tags"][0], "#808080")
        if graph.nodes[node_id]["state_tags"]
        else "#808080"
        for node_id in node_ids
    ]
    node_sizes = {
        node_id: 260 + 55 * math.log1p(graph.nodes[node_id]["segment_mentions"])
        for node_id in node_ids
    }

    edge_list = list(graph.edges)
    cross_state_edges = [
        edge
        for edge in edge_list
        if graph.edges[edge]["is_cross_state"]
    ]
    same_state_edges = [
        edge for edge in edge_list if not graph.edges[edge]["is_cross_state"]
    ]

    fig, axis = plt.subplots(figsize=(24, 17))
    nx.draw_networkx_edges(
        graph,
        positions,
        edgelist=same_state_edges,
        edge_color=SAME_STATE_COLOR,
        width=[
            0.45 + 0.4 * math.log1p(graph.edges[edge]["weight"])
            for edge in same_state_edges
        ],
        alpha=0.38,
        ax=axis,
    )
    nx.draw_networkx_edges(
        graph,
        positions,
        edgelist=cross_state_edges,
        edge_color=CROSS_STATE_COLOR,
        width=[
            0.8 + 0.5 * math.log1p(graph.edges[edge]["weight"])
            for edge in cross_state_edges
        ],
        alpha=0.82,
        ax=axis,
    )
    nx.draw_networkx_nodes(
        graph,
        positions,
        nodelist=node_ids,
        node_color=node_colors,
        node_size=[node_sizes[node_id] for node_id in node_ids],
        edgecolors="white",
        linewidths=1.2,
        alpha=0.95,
        ax=axis,
    )
    draw_labels(axis, graph, positions, node_sizes)

    present_states = sorted(
        {
            state
            for _, attributes in graph.nodes(data=True)
            for state in attributes["state_tags"]
        }
    )
    legend_handles = [
        Patch(
            facecolor=STATE_COLORS.get(state, "#808080"),
            edgecolor="white",
            label=state,
        )
        for state in present_states
    ]
    legend_handles.extend(
        [
            Line2D([0], [0], color=CROSS_STATE_COLOR, lw=2, label="Cross-state edge"),
            Line2D([0], [0], color=SAME_STATE_COLOR, lw=2, label="Same-state edge"),
        ]
    )
    axis.legend(
        handles=legend_handles,
        title="Node color: first state tag",
        loc="upper left",
        bbox_to_anchor=(1.01, 1),
        frameon=True,
    )
    axis.set_title("Late Warring States Social Network", fontsize=17, pad=18)
    axis.text(
        0.5,
        -0.02,
        "Node size and edge width reflect segment mentions and co-occurrence weight.",
        transform=axis.transAxes,
        ha="center",
        va="top",
        fontsize=9,
        color="#555555",
    )
    axis.set_axis_off()
    xs = [point[0] for point in positions.values()]
    ys = [point[1] for point in positions.values()]
    padding = 0.35
    axis.set_xlim(min(xs) - padding, max(xs) + padding)
    axis.set_ylim(min(ys) - padding, max(ys) + padding)
    axis.set_aspect("equal", adjustable="box")
    fig.tight_layout(rect=(0, 0.04, 0.82, 0.96))
    fig.savefig(OUTPUT_PNG, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    graph = load_graph()
    plot_graph(graph)
    print(
        f"Saved {OUTPUT_PNG} "
        f"({graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges)"
    )


if __name__ == "__main__":
    main()
