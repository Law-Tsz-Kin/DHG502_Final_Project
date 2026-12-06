import csv
import html
import json
import math
import re
from pathlib import Path

from pyvis.network import Network

from connection_type_rules import classify_quote


PROJECT_DIR = Path(__file__).resolve().parent.parent
NODES_CSV = PROJECT_DIR / "data" / "nodes.csv"
EDGES_WITH_QUOTES_CSV = PROJECT_DIR / "data" / "edges_with_quotes.csv"
OUTPUT_HTML = PROJECT_DIR / "output" / "interactive_network.html"
SIDEBAR_WIDTH = 410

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

SIDEBAR_HTML = """
<aside id="node-info-panel">
  <h1>Selection details</h1>
  <p id="selection-prompt">Select a node or edge to view its information.</p>
  <div id="weight-filter">
    <label for="minimum-edge-weight">Minimum edge weight</label>
    <select id="minimum-edge-weight">
      <option value="0">All weights</option>
    </select>
  </div>
  <div id="edge-state-filter">
    <label for="edge-state">Edge state</label>
    <select id="edge-state">
      <option value="all">All edges</option>
      <option value="1">Cross-state only</option>
      <option value="0">Same-state only</option>
    </select>
  </div>
  <div id="target-node-filter">
    <label for="target-node">Target node</label>
    <select id="target-node">
      <option value="">Entire network</option>
    </select>
  </div>
  <section id="node-details" hidden>
    <h2 id="node-label"></h2>
    <dl>
      <dt>Node ID</dt><dd id="node-id"></dd>
      <dt>Aliases</dt><dd id="node-aliases"></dd>
      <dt>State tags</dt><dd id="node-states"></dd>
      <dt>Role</dt><dd id="node-role"></dd>
      <dt>Source chapters</dt><dd id="node-chapters"></dd>
      <dt>Segment mentions</dt><dd id="node-segment-mentions"></dd>
      <dt>Total mentions</dt><dd id="node-total-mentions"></dd>
      <dt>Source files</dt><dd id="node-files"></dd>
    </dl>
  </section>
  <section id="edge-details" hidden>
    <h2 id="edge-labels"></h2>
    <dl>
      <dt>Source states</dt><dd id="edge-source-states"></dd>
      <dt>Target states</dt><dd id="edge-target-states"></dd>
      <dt>Weight</dt><dd id="edge-weight"></dd>
      <dt>Connection type</dt><dd id="edge-connection-type"></dd>
      <dt>Military context</dt><dd id="edge-has-military"></dd>
      <dt>Court crisis</dt><dd id="edge-has-court-crisis"></dd>
      <dt>Espionage/rumor</dt><dd id="edge-has-espionage-rumor"></dd>
      <dt>Cross-state</dt><dd id="edge-cross-state"></dd>
      <dt>Quote count</dt><dd id="edge-quote-count"></dd>
      <dt>Source files</dt><dd id="edge-files"></dd>
      <dt>Segment IDs</dt><dd id="edge-segments"></dd>
    </dl>
    <h3>Quotes</h3>
    <pre id="edge-quotes"></pre>
  </section>
</aside>
"""

SIDEBAR_CSS = f"""
<style>
  html, body {{
    width: 100%;
    height: 100%;
    margin: 0;
    overflow: hidden;
    font-family: Arial, "Microsoft YaHei", sans-serif;
    color: #202124;
  }}
  body .card {{
    width: 100% !important;
    height: 100vh !important;
    margin: 0 !important;
  }}
  .card-body {{
    padding: 0 !important;
  }}
  #mynetwork {{
    width: calc(100vw - {SIDEBAR_WIDTH}px) !important;
    height: 100vh !important;
    border: 0 !important;
    background: #f7f8fa !important;
  }}
  #node-info-panel {{
    position: fixed;
    z-index: 20;
    top: 0;
    right: 0;
    box-sizing: border-box;
    width: {SIDEBAR_WIDTH}px;
    height: 100vh;
    padding: 22px 20px;
    overflow: auto;
    border-left: 1px solid #d5d9dd;
    background: #fff;
    box-shadow: -3px 0 12px rgba(0, 0, 0, 0.08);
  }}
  #node-info-panel h1 {{
    margin: 0 0 12px;
    font-size: 21px;
  }}
  #weight-filter,
  #edge-state-filter,
  #target-node-filter {{
    display: grid;
    gap: 6px;
    margin: 0 0 18px;
  }}
  #weight-filter label,
  #edge-state-filter label,
  #target-node-filter label {{
    font-weight: 700;
  }}
  #weight-filter select,
  #edge-state-filter select,
  #target-node-filter select {{
    box-sizing: border-box;
    width: 100%;
    padding: 8px;
    border: 1px solid #c7cdd3;
    border-radius: 4px;
    background: #fff;
    color: inherit;
    font: inherit;
  }}
  #node-info-panel h2 {{
    margin: 20px 0 8px;
    font-size: 17px;
    line-height: 1.4;
  }}
  #node-info-panel h3 {{
    margin: 18px 0 8px;
    font-size: 15px;
  }}
  #node-info-panel dl {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 4px;
    margin: 0;
  }}
  #node-info-panel dt {{
    margin-top: 10px;
    font-weight: 700;
  }}
  #node-info-panel dd {{
    margin: 0;
    color: #59636e;
    line-height: 1.5;
    overflow-wrap: anywhere;
  }}
  #selection-prompt {{
    color: #59636e;
    line-height: 1.5;
  }}
  #edge-quotes {{
    margin: 0;
    padding: 12px;
    border: 1px solid #e1e5e9;
    border-radius: 6px;
    background: #f7f8fa;
    font-family: Arial, "Microsoft YaHei", sans-serif;
    font-size: 14px;
    line-height: 1.7;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }}
  @media (max-width: 760px) {{
    body .card {{
      height: 60vh !important;
    }}
    #mynetwork {{
      width: 100vw !important;
      height: 60vh !important;
    }}
    #node-info-panel {{
      top: 60vh;
      width: 100%;
      height: 40vh;
      padding: 14px;
      border-top: 1px solid #d5d9dd;
      border-left: 0;
    }}
  }}
</style>
"""

SIDEBAR_SCRIPT = """
<script>
  const selectionInfo = JSON.parse(
    document.getElementById("selection-info-data").textContent
  );
  const selectionPrompt = document.getElementById("selection-prompt");
  const nodeDetails = document.getElementById("node-details");
  const edgeDetails = document.getElementById("edge-details");
  const minimumEdgeWeight = document.getElementById("minimum-edge-weight");
  const edgeState = document.getElementById("edge-state");
  const targetNode = document.getElementById("target-node");

  const edgeWeights = Array.from(new Set(
    Object.keys(allEdges).map(function (edgeId) {
      return Number(allEdges[edgeId].value);
    }).filter(function (weight) {
      return Number.isFinite(weight);
    })
  )).sort(function (a, b) {
    return a - b;
  });
  edgeWeights.forEach(function (weight) {
    const option = document.createElement("option");
    option.value = String(weight);
    option.textContent = "≥ " + weight;
    minimumEdgeWeight.appendChild(option);
  });

  Object.keys(allNodes)
    .sort(function (a, b) {
      return allNodes[a].label.localeCompare(allNodes[b].label);
    })
    .forEach(function (nodeId) {
      const option = document.createElement("option");
      const nodeInfo = selectionInfo.nodes[nodeId];
      option.value = nodeId;
      option.textContent = allNodes[nodeId].label +
        (nodeInfo && nodeInfo.state_tags ? " (" + nodeInfo.state_tags + ")" : "");
      targetNode.appendChild(option);
    });

  function clearSelectionDetails() {
    selectionPrompt.hidden = false;
    nodeDetails.hidden = true;
    edgeDetails.hidden = true;
  }

  function showNodeDetails(nodeId) {
    const node = selectionInfo.nodes[nodeId];
    if (!node) {
      clearSelectionDetails();
      return;
    }

    selectionPrompt.hidden = true;
    nodeDetails.hidden = false;
    edgeDetails.hidden = true;
    document.getElementById("node-label").textContent = node.label;
    document.getElementById("node-id").textContent = node.node_id;
    document.getElementById("node-aliases").textContent = node.aliases || "—";
    document.getElementById("node-states").textContent = node.state_tags || "—";
    document.getElementById("node-role").textContent = node.role || "—";
    document.getElementById("node-chapters").textContent =
      node.source_chapters || "—";
    document.getElementById("node-segment-mentions").textContent =
      node.segment_mentions;
    document.getElementById("node-total-mentions").textContent =
      node.total_mentions;
    document.getElementById("node-files").textContent =
      node.source_files || "—";
  }

  function showEdgeDetails(edgeId) {
    const edge = selectionInfo.edges[edgeId];
    if (!edge) {
      clearSelectionDetails();
      return;
    }

    selectionPrompt.hidden = true;
    nodeDetails.hidden = true;
    edgeDetails.hidden = false;
    document.getElementById("edge-labels").textContent =
      edge.source_label + " ↔ " + edge.target_label;
    document.getElementById("edge-source-states").textContent =
      edge.source_states || "—";
    document.getElementById("edge-target-states").textContent =
      edge.target_states || "—";
    document.getElementById("edge-weight").textContent = edge.weight;
    document.getElementById("edge-connection-type").textContent =
      edge.connection_type;
    document.getElementById("edge-has-military").textContent =
      edge.has_military ? "Yes" : "No";
    document.getElementById("edge-has-court-crisis").textContent =
      edge.has_court_crisis ? "Yes" : "No";
    document.getElementById("edge-has-espionage-rumor").textContent =
      edge.has_espionage_rumor ? "Yes" : "No";
    document.getElementById("edge-cross-state").textContent =
      edge.is_cross_state ? "Yes" : "No";
    document.getElementById("edge-quote-count").textContent = edge.quote_count;
    document.getElementById("edge-files").textContent =
      edge.source_files || "—";
    document.getElementById("edge-segments").textContent =
      edge.segment_ids || "—";
    document.getElementById("edge-quotes").textContent =
      edge.quotes_all || edge.quotes_top3 || "No quote text available.";
  }

  function updateNetworkView() {
    const threshold = Number(minimumEdgeWeight.value);
    let visibleEdges = Object.keys(allEdges)
      .map(function (edgeId) {
        return allEdges[edgeId];
      })
      .filter(function (edge) {
        const selectedState = edgeState.value;
        const edgeInfo = selectionInfo.edges[edge.id];
        return Number(edge.value) >= threshold &&
          (selectedState === "all" ||
            (edgeInfo && String(edgeInfo.is_cross_state) === selectedState));
      });
    let visibleNodeIds = new Set(Object.keys(allNodes));
    const targetId = targetNode.value;

    if (targetId) {
      visibleNodeIds = new Set([targetId]);
      visibleEdges.forEach(function (edge) {
        if (edge.from === targetId) {
          visibleNodeIds.add(edge.to);
        } else if (edge.to === targetId) {
          visibleNodeIds.add(edge.from);
        }
      });
      visibleEdges = visibleEdges.filter(function (edge) {
        return visibleNodeIds.has(edge.from) && visibleNodeIds.has(edge.to);
      });
    }

    const visibleNodes = Array.from(visibleNodeIds).map(function (nodeId) {
      return allNodes[nodeId];
    });
    network.unselectAll();
    edges.clear();
    nodes.clear();
    nodes.add(visibleNodes);
    edges.add(visibleEdges);
    clearSelectionDetails();
  }

  minimumEdgeWeight.addEventListener("change", updateNetworkView);
  edgeState.addEventListener("change", updateNetworkView);
  targetNode.addEventListener("change", updateNetworkView);

  network.on("selectNode", function (selection) {
    if (selection.nodes.length) {
      showNodeDetails(selection.nodes[0]);
    }
  });
  network.on("selectEdge", function (selection) {
    if (selection.edges.length) {
      showEdgeDetails(selection.edges[0]);
    }
  });
  network.on("deselectNode", function () {
    if (!network.getSelectedEdges().length) {
      clearSelectionDetails();
    }
  });
  network.on("deselectEdge", function () {
    if (!network.getSelectedNodes().length) {
      clearSelectionDetails();
    }
  });
</script>
"""


def read_csv(path: Path, required_fields: set[str]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{path} must contain columns: {', '.join(sorted(required_fields))}"
            )
        return list(reader)


def build_html() -> str:
    node_rows = read_csv(
        NODES_CSV,
        {
            "node_id",
            "label",
            "aliases",
            "state_tags",
            "role",
            "source_chapters",
            "segment_mentions",
            "total_mentions",
            "source_files",
        },
    )
    edge_rows = read_csv(
        EDGES_WITH_QUOTES_CSV,
        {
            "source_id",
            "target_id",
            "source_label",
            "target_label",
            "source_states",
            "target_states",
            "weight",
            "is_cross_state",
            "source_files",
            "segment_ids",
            "quote_count",
            "quotes_top3",
            "quotes_all",
        },
    )

    network = Network(
        height="100vh",
        width="100%",
        directed=False,
        bgcolor="#f7f8fa",
        font_color="#202124",
        cdn_resources="in_line",
    )
    network.set_options(
        """
        {
          "interaction": {
            "hover": true,
            "navigationButtons": true,
            "keyboard": true,
            "multiselect": false,
            "selectConnectedEdges": false
          },
          "physics": {
            "solver": "barnesHut",
            "stabilization": {
              "enabled": true,
              "iterations": 300
            }
          },
          "edges": {
            "smooth": {
              "enabled": false
            },
            "scaling": {
              "min": 1,
              "max": 7
            }
          }
        }
        """
    )

    node_ids = set()
    node_info = {}
    for row in node_rows:
        node_id = row["node_id"].strip()
        if not node_id or node_id in node_ids:
            raise ValueError(f"Empty or duplicate node_id: {node_id!r}")
        node_ids.add(node_id)
        states = [state.strip() for state in row["state_tags"].split(";") if state.strip()]
        try:
            mentions = int(row["segment_mentions"])
            total_mentions = int(row["total_mentions"])
        except ValueError as error:
            raise ValueError(
                f"Invalid mention count for node {node_id!r}"
            ) from error

        color = STATE_COLORS.get(states[0], "#808080") if states else "#808080"
        aliases = row["aliases"].strip() or "None"
        title = (
            f"<b>{html.escape(row['label'])}</b><br>"
            f"State: {html.escape('; '.join(states) or 'Unknown')}<br>"
            f"Role: {html.escape(row['role'])}<br>"
            f"Aliases: {html.escape(aliases)}"
        )
        network.add_node(
            node_id,
            label=row["label"],
            title=title,
            size=16 + 3 * math.log1p(mentions),
            color={
                "background": color,
                "border": "#ffffff",
                "highlight": {"background": color, "border": "#202124"},
            },
            borderWidth=2,
            font={"face": "Microsoft YaHei", "size": 20, "color": "#202124"},
        )
        node_info[node_id] = {
            "node_id": node_id,
            "label": row["label"],
            "aliases": row["aliases"],
            "state_tags": row["state_tags"],
            "role": row["role"],
            "source_chapters": row["source_chapters"],
            "segment_mentions": mentions,
            "total_mentions": total_mentions,
            "source_files": row["source_files"],
        }

    seen_edges = set()
    edge_info = {}
    for row in edge_rows:
        source_id = row["source_id"].strip()
        target_id = row["target_id"].strip()
        if source_id not in node_ids or target_id not in node_ids:
            raise ValueError(
                f"Edge references an unknown node: {source_id!r}, {target_id!r}"
            )
        if source_id == target_id:
            raise ValueError(f"Self-loop found for node {source_id!r}")
        edge_key = frozenset((source_id, target_id))
        if edge_key in seen_edges:
            raise ValueError(f"Duplicate undirected edge: {source_id!r}-{target_id!r}")
        seen_edges.add(edge_key)

        try:
            weight = int(row["weight"])
            is_cross_state = int(row["is_cross_state"])
        except ValueError as error:
            raise ValueError(
                f"Invalid edge weight or state flag: {source_id!r}-{target_id!r}"
            ) from error
        if weight < 1 or is_cross_state not in (0, 1):
            raise ValueError(
                f"Invalid edge values: {source_id!r}-{target_id!r}"
            )

        flags, connection_type = classify_quote(row["quotes_all"])
        edge_id = f"{source_id}--{target_id}"
        edge_color = "#C2410C" if is_cross_state else "#9AA4AE"
        edge_title = (
            f"{html.escape(row['source_label'])} ↔ "
            f"{html.escape(row['target_label'])}<br>"
            f"Weight: {weight}<br>"
            f"Cross-state: {'Yes' if is_cross_state else 'No'}"
        )
        network.add_edge(
            source_id,
            target_id,
            id=edge_id,
            value=weight,
            title=edge_title,
            color={"color": edge_color, "highlight": "#202124"},
        )
        edge_info[edge_id] = {
            "source_label": row["source_label"],
            "target_label": row["target_label"],
            "source_states": row["source_states"],
            "target_states": row["target_states"],
            "weight": weight,
            "connection_type": connection_type,
            "has_military": int(flags["Military"]),
            "has_court_crisis": int(flags["Court Crisis"]),
            "has_espionage_rumor": int(flags["Espionage/Rumor"]),
            "is_cross_state": is_cross_state,
            "source_files": row["source_files"],
            "segment_ids": row["segment_ids"],
            "quote_count": int(row["quote_count"]),
            "quotes_top3": row["quotes_top3"],
            "quotes_all": row["quotes_all"],
        }

    page = network.generate_html()
    if "</head>" not in page or "<body>" not in page or "</body>" not in page:
        raise RuntimeError("Unexpected PyVis HTML template; cannot add the selection panel.")

    page = re.sub(r"<link[^>]*bootstrap[^>]*>\s*", "", page, flags=re.IGNORECASE)
    page = re.sub(
        r"<script[^>]*bootstrap[^>]*>\s*</script>\s*",
        "",
        page,
        flags=re.IGNORECASE,
    )
    page = page.replace("</head>", SIDEBAR_CSS + "\n</head>", 1)
    page = page.replace("<body>", "<body>\n" + SIDEBAR_HTML, 1)
    safe_json = (
        json.dumps({"nodes": node_info, "edges": edge_info}, ensure_ascii=False)
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    selection_info_element = (
        '<script type="application/json" id="selection-info-data">'
        + safe_json
        + "</script>\n"
    )
    page = page.replace(
        "</body>", selection_info_element + SIDEBAR_SCRIPT + "\n</body>", 1
    )
    return page


def main() -> None:
    page = build_html()
    OUTPUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(page, encoding="utf-8")
    print(f"Saved {OUTPUT_HTML}")


if __name__ == "__main__":
    main()
