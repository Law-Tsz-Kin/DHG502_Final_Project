**Name**: LAW Tsz Kin, Ken

**Course**: DHG 502 Digital Approaches in Historical Research

**Research Topic**: Late Warring States Social Network Across Yan, Zhao, Qi, and Qin in *Shiji*: Structural Shifts in Power and Alliances Before Unification 

**Source**:

Sima Qian 司馬遷. *Shiji (Weiji wenku dianjiaoben)* 史記（維基文庫點校本） [Records of the Grand Historian: Wikisource Punctuated Edition]. Wikisource. Accessed November 24, 2026. https://zh.wikisource.org/wiki/%E5%8F%B2%E8%A8%98_(%E7%B6%AD%E5%9F%BA%E6%96%87%E5%BA%AB%E9%BB%9E%E6%A0%A1%E6%9C%AC).

**Prompts**:

Write a python script that scan all .txt files in raw_texts sorted by filename, split non-empty lines into paragraph segments. Remove standalone title lines.  Save segments.csv and removed_titles.csv.

Write a python script segments.csv to extract multi-character candidate terms (2-4 chars) relevant to Warring States power dynamics, cross-state movement, diplomacy, and the chapter subjects from text. remove single characters, punctuation, common classical function words, pronouns, year/number expressions, generic titles, and AMBIGUOUS_ALIAS_BLACKLIST (昭王, 惠王, 武安君, 秦王, 齊王, 趙王, 燕王). Save nodes.csv.

Read nodes.csv, and adjust it and limit it only include human figures. Update extract_nodes.py.

Update nodes.csv with (node_id, label, aliases, state_tags, role, source_chapters, segment_mentions, total_mentions, source_files). Update extract_nodes.py.

Write a python script that read segments.csv and nodes.csv to build an undirected weighted 1-mode co-occurrence edges.csv (source_id, target_id, source_label, target_label, source_states, target_states, weight, source_files, segment_ids, is_cross_state = 1 when state tag sets do not overlap, counting each node at most once per segment_id and excluding ambiguous titles) and edges_with_quotes.csv (quote_count, quotes_top3, quotes_all formatted as [segment_id] text).

Write a python script that read nodes.csv and edges.csv without modifying inputs, use networkx build the social network, save as png.

Make the png more reable, two networks need no separate so far away, just make sure it clearly show no connection between them.

Some of the nodes and edges are unclear, adjust them, and the words, too.

Write a python script that create a html with an interactive network, use edges_with_quotes.csv, there should be a column on the side show the quotes when select the edges, download any necessary tools as needed.

Adjust the interactive network, only the nodes' infomation should show when select the nodes.

Adjust the interactive network, the edges' info with quotes should also show when select the edges.

Write a python script without modifying input files. Read data/nodes.csv, data/edges.csv, and data/segments.csv. Follow chart-integrity rules: start numeric axes at 0, do NOT use dual y-axes, and include explicit denominators. Generate two deliverables: 1 Table (actor_centrality_table.csv): Export all 64 nodes with node_id, label, state_tags, role, segment_mentions, degree, weighted_degree, betweenness_weighted, and a multi-state vs. single-state summary block. 2 Chart (centrality_comparison_A.png & centrality_comparison_B.png): Two-panel chart (axes starting at 0, no dual y-axes): Panel A = horizontal bar chart of Top 10 nodes by weighted_degree colored by single-state vs. multi-state; Panel B = scatter plot of degree (x-axis from 0) vs. betweenness_weighted (y-axis from 0), dot size proportional to weighted_degree, labeling top nodes.

centrality_comparison_B.png. Also label 10 from centrality_comparison_A.png.

Make B more reable. 

centrality_comparison_A to top 12. centrality_comparison_B to degree vs weighted, label top multi-state cross-state figures. Add two png: C for top 12 betweenness_weighted (colored by multi-state vs. single-state), D for degree vs betweeneess, label top multi-state cross-state figures.

Write a python script without modifying input files. Read edges.csv and nodes.csv. Follow chart-integrity rules: start numeric axes at 0, do NOT use dual y-axes, and include explicit denominators. Generate two deliverables: Table (threshold_summary_table.csv): Save the side-by-side comparison table for weight >= 1 vs. weight >= 2 plus a top cross-state pairs summary (is_cross_state == 1 ranked by weight with source_files and share of cross-state co-occurrence weight). Chart (threshold_cross_state_A.png & threshold_cross_state_B.png): Two-panel figure (axes starting at 0, no dual y-axes): Panel A = grouped bar chart comparing weight >= 1 vs. weight >= 2 counts (all edges, cross-state edges, and isolated nodes, y-axis starting at 0, with % labels); Panel B = horizontal bar chart of top cross-state pairs (is_cross_state == 1) ranked by weight (x-axis starting at 0, annotated with weight and source_files count).

Use threshold_summary_table.csv, create chart. Panel C = horizontal bar chart of all cross-state pairs (is_cross_state == 1) with weight >= 2 (x-axis from 0, annotated with weight and source_files count).

Write a python script without modifying input files. Read nodes.csv, edges.csv, and edges_with_quotes.csv. Follow chart-integrity rules: start numeric axes at 0, do NOT use dual y-axes, and include explicit denominators. Generate two deliverables:1 Table (jingke_links_and_quotes.csv): Export all 11 direct edges of 荊軻 plus key 2-hop bridge edges, sorted by weight descending, including source_label, target_label, source_states, target_states, is_cross_state, degree, weighted_degree, betweenness_weighted, source_files, segment_ids, and quotes. 2 Chart (jingke_network_and_weights_A.png & jingke_network_and_weights_B.png): Two-panel figure (axes starting at 0, no dual y-axes): Panel A = horizontal bar chart of all 11 direct neighbors of 荊軻 ranked by weight (x-axis starting at 0, bars colored by is_cross_state 1 vs. 0, annotated with weight and % of Jing Ke's weighted degree); Panel B = ego + bridge subgraph around 荊軻 and key Qin/Zhao/Qi/Yan actors (node size by weighted_degree, node color by state group, edge width by weight, dashed edges for is_cross_state == 1).

Update actor_centrality_table.csv, jingke_links_and_quotes.csv & threshold_summary_table.csv, add eigenvector centrality. And create top 12 eigenvector centrality: centrality_comparison_E; threshold_cross_state_D & jingke_network_and_weights_C

Update interactive_network.html, allowed to choose weight

Update interactive_network.html, allowed to choose target node, and show ego + bridge subgraph around the target node and secondary nodes connected to the target node

Write a python script without modifying input files. Read edges_with_quotes.csv and nodes.csv. Classify each edge's narrative context from quotes_all using transparent classical Chinese keyword rules into three non-exclusive flags (has_military, has_court_crisis, has_espionage_rumor) and assign a primary connection_type (Military, Court Crisis, Espionage/Rumor, or General/Diplomatic when none match)(If multiple types found, assign Mix, but mention types in ()). Compare weight >= 1 vs. weight >= 2 and is_cross_state == 1 across these connection types. Follow chart-integrity rules: start all numeric axes at 0, do NOT use dual y-axes, and include explicit denominators. Generate three deliverables: Typed Edge Table (data/typed_edges.csv): Export all edges with source_label, target_label, source_states, target_states, is_cross_state, weight, connection_type, has_military, has_court_crisis, has_espionage_rumor, source_files, segment_ids, and quotes. Summary Table (tables_and_charts/connection_type_summary.csv): Export counts and percentages by connection_type comparing weight >= 1 vs. weight >= 2 and cross-state (is_cross_state == 1) vs. same-state (is_cross_state == 0).Two-Panel Figure (tables_and_charts/typed_network_and_counts_A.png & typed_network_and_counts_B.png): (axes starting at 0, no dual y-axes): Panel A = grouped bar chart of edge counts by connection_type for weight >= 1 vs. weight >= 2 (y-axis starting at 0, annotated with counts and % of denominator); Panel B = network graph of the weight >= 2 core (showing active nodes clearly) where edge color encodes connection_type (Military, Court Crisis, Espionage/Rumor, General/Diplomatic, Mix), solid vs. dashed lines distinguish is_cross_state == 0 vs. 1, and node size reflects weighted_degree.

Update interactive_network.html with types, should be shown in the selection details when selected edge.

Write a python script without modifying input files. Read edges_with_quotes.csv and nodes.csv. Classify each edge's narrative context from quotes_all using transparent classical Chinese keyword rules into three non-exclusive flags (has_military, has_court_crisis, has_espionage_rumor) and assign a primary connection_type (Military, Court Crisis, Espionage/Rumor, or General/Diplomatic when none match)(If multiple types found, assign Mix, but mention types in ()). Compare weight >= 1 vs. weight >= 2 and is_cross_state == 1 across these connection types. Follow chart-integrity rules: start all numeric axes at 0, do NOT use dual y-axes, and include explicit denominators. Generate two deliverables: a table list all only cross-state infomation, and a png show network only with cross-state.

Create another png create a social network that not need to show different type, but present in a way that easily identify which node has more cross-state edges.

Update jingke_network_and_weights_C, it should about the eigenvector centrality of the whole network but ranked only nodes in the subgroup.

Remove centrality_comparison_A, centrality_comparison_B, cross_state_typed_network, jingke_network_and_weights_A, threshold_cross_state_B, threshold_cross_state_C, threshold_cross_state_D, typed_network_and_counts_B. Update .py

Create typed_network_and_counts_B, count total number of military flags, court-crisis flags, and espionage or rumor flags. Don't nedd divided weight 1 and 2. Also count mix sparately,e.g. mix has military and court-crisis, both count 1. Don't include mix type.