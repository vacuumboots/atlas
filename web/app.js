// Relational explorer for the Fielder-Seyfried-Holmes universe.
// Data contract: dist/index.json plus dist/notes/<id>.json, from scripts/build_graph.py.

const TYPE_COLORS = {
  person: "#83a598",
  persona: "#d3869b",
  work: "#b8bb26",
  "broadcast-segment": "#8ec07c",
  mechanism: "#fabd2f",
  artifact: "#fe8019",
};

const TYPE_LABELS = {
  person: "people",
  persona: "personas",
  work: "works",
  "broadcast-segment": "broadcast",
  mechanism: "mechanisms",
  artifact: "artifacts",
};

const PREDICATE_COLORS = {
  created_persona: "#d3869b",
  portrayed_by: "#b16286",
  reenacts: "#83a598",
  appeared_in: "#b8bb26",
  directed_or_created: "#8ec07c",
  produced: "#689d6a",
  bridges: "#fb4934",
  uses_mechanism: "#fabd2f",
  prefigures: "#d79921",
  featured_artifact: "#fe8019",
  part_of: "#928374",
  mentions: "#7c6f64",
};

const state = {
  nodes: [],
  edges: [],
  types: [],
  predicates: [],
  activeTypes: new Set(),
  showMentions: false,
  minYear: 2003,
  maxYear: 2026,
  yearFrom: 2003,
  year: 2026,
  query: "",
  selected: null,
  focusSet: null,
  fitted: false,
};

const positions = new Map();
const byId = new Map();

let settleTimer = null;
let zoomBehavior = null;
let svg = null;
let rootLayer = null;
let edgeLayer = null;
let edgeHitLayer = null;
let edgeLabelLayer = null;
let nodeLayer = null;
let nodeLabelLayer = null;
let edgeSel = null;
let edgeHitSel = null;
let edgeLabelSel = null;
let nodeSel = null;
let labelSel = null;

function nodeRadius(node) {
  return Math.max(9, Math.min(26, 8 + Math.sqrt(node.degree || 1) * 2.6));
}

function idOf(endpoint) {
  return typeof endpoint === "object" && endpoint !== null ? endpoint.id : endpoint;
}

// A course module focuses a subset of the map: everything it does not teach stays
// present but recedes, so the shape of the argument is visible without deleting
// the context that makes it an argument.
function dimmedNode(node) {
  return Boolean(state.focusSet) && !state.focusSet.has(node.id);
}

function dimmedEdge(edge) {
  if (!state.focusSet) return false;
  return !(
    state.focusSet.has(idOf(edge.source)) && state.focusSet.has(idOf(edge.target))
  );
}

// The map loads an index and fetches a note body only when someone opens it.
// Inlining every rendered body put ~5KB per node in one file, which is tens of
// megabytes at a few thousand nodes and has to be parsed before the first
// circle appears. Bodies are cached per session so a second click is instant.
const bodyCache = new Map();
let bodyRequest = 0;

async function loadBody(nodeId) {
  if (bodyCache.has(nodeId)) return bodyCache.get(nodeId);
  const res = await fetch(`./notes/${encodeURIComponent(nodeId)}.json`, {
    cache: "no-cache",
  });
  if (!res.ok) throw new Error(`notes/${nodeId}.json returned ${res.status}`);
  const body = await res.json();
  bodyCache.set(nodeId, body);
  return body;
}

async function init() {
  const res = await fetch("./index.json", { cache: "no-cache" });
  if (!res.ok) throw new Error(`index.json returned ${res.status}`);
  const data = await res.json();

  state.nodes = data.nodes;
  state.edges = data.edges;
  for (const node of state.nodes) byId.set(node.id, node);

  state.minYear = data.meta.year_min || 2003;
  state.maxYear = data.meta.year_max || 2026;
  state.yearFrom = state.minYear;
  state.year = state.maxYear;

  state.types = (data.meta.types || []).filter((type) => TYPE_COLORS[type]);
  state.activeTypes = new Set(state.types);
  // Predicates come from the data, not from the colour map. A predicate added to
  // the vault must never silently disappear from the legend.
  state.predicates = data.meta.predicates || [];

  const slider = document.getElementById("year-slider");
  slider.min = state.minYear;
  slider.max = state.maxYear;
  slider.value = state.maxYear;
  updateYearLabel();

  buildChips();
  buildLegend();
  buildStaticSvg();
  bindControls();
  render();

  const hashMatch = window.location.hash.match(/node=([a-z0-9-]+)/);
  if (hashMatch && byId.has(hashMatch[1])) selectNode(hashMatch[1], false);
}

function buildChips() {
  const container = document.getElementById("type-filters");
  container.innerHTML = "";
  for (const type of state.types) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "type-chip";
    btn.dataset.type = type;
    btn.innerHTML =
      `<span class="type-dot" style="background:${TYPE_COLORS[type]}"></span>` +
      `${TYPE_LABELS[type] || type}`;
    btn.addEventListener("click", () => {
      if (state.activeTypes.has(type)) state.activeTypes.delete(type);
      else state.activeTypes.add(type);
      btn.classList.toggle("inactive", !state.activeTypes.has(type));
      render();
    });
    container.appendChild(btn);
  }
}

// Chips are the visible form of state.activeTypes, so anything that sets the set
// programmatically (a course module) has to bring the buttons back into sync.
function syncChips() {
  document.querySelectorAll(".type-chip").forEach((chip) => {
    chip.classList.toggle("inactive", !state.activeTypes.has(chip.dataset.type));
  });
}

function updateYearLabel() {
  const label = document.getElementById("year-label");
  label.textContent =
    state.yearFrom > state.minYear
      ? `${state.yearFrom}–${state.year}`
      : String(state.year);
}

function predicateColor(predicate) {
  return PREDICATE_COLORS[predicate] || "#7c6f64";
}

function buildLegend() {
  const container = document.getElementById("legend-items");
  container.innerHTML = "";
  for (const pred of state.predicates) {
    const row = document.createElement("div");
    row.className = "legend-row";
    const style =
      pred === "mentions"
        ? `border-top:2px dashed ${predicateColor(pred)};`
        : `background:${predicateColor(pred)};`;
    row.innerHTML = `<span class="legend-line" style="${style}"></span><span>${pred}</span>`;
    container.appendChild(row);
  }
}

function buildStaticSvg() {
  svg = d3.select("#graph-svg");
  svg.selectAll("*").remove();

  const defs = svg.append("defs");
  for (const pred of state.predicates) {
    defs
      .append("marker")
      .attr("id", `arrow-${pred}`)
      .attr("viewBox", "0 -5 10 10")
      .attr("refX", 0)
      .attr("refY", 0)
      .attr("markerWidth", 7)
      .attr("markerHeight", 7)
      .attr("orient", "auto")
      .append("path")
      .attr("d", "M0,-4L8,0L0,4")
      .attr("fill", predicateColor(pred));
  }

  rootLayer = svg.append("g");
  edgeLayer = rootLayer.append("g").attr("class", "edges");
  edgeHitLayer = rootLayer.append("g").attr("class", "edge-hits");
  edgeLabelLayer = rootLayer.append("g").attr("class", "edge-labels");
  nodeLayer = rootLayer.append("g").attr("class", "nodes");
  nodeLabelLayer = rootLayer.append("g").attr("class", "node-labels");

  zoomBehavior = d3
    .zoom()
    .scaleExtent([0.2, 4])
    .on("zoom", (event) => {
      rootLayer.attr("transform", event.transform);
      rootLayer.classed("zoomed-out", event.transform.k < 0.85);
    // Below this the labels are three-pixel lies; the dots still read as a map.
    rootLayer.classed("far-out", event.transform.k < 0.45);
    });

  svg.call(zoomBehavior);
  svg.on("click", (event) => {
    if (event.target === svg.node()) clearSelection();
  });
}

function bindControls() {
  document.getElementById("search-input").addEventListener("input", (e) => {
    state.query = e.target.value.trim().toLowerCase();
    render();
  });

  document.getElementById("year-slider").addEventListener("input", (e) => {
    state.year = Number(e.target.value);
    updateYearLabel();
    render();
  });

  document.getElementById("toggle-mentions").addEventListener("change", (e) => {
    state.showMentions = e.target.checked;
    render();
  });

  document.getElementById("close-inspector").addEventListener("click", clearSelection);

  document.getElementById("reset-btn").addEventListener("click", () => {
    state.activeTypes = new Set(state.types);
    document
      .querySelectorAll(".type-chip")
      .forEach((chip) => chip.classList.remove("inactive"));
    state.query = "";
    document.getElementById("search-input").value = "";
    state.showMentions = false;
    document.getElementById("toggle-mentions").checked = false;
    state.year = state.maxYear;
    state.yearFrom = state.minYear;
    state.focusSet = null;
    document.getElementById("year-slider").value = String(state.maxYear);
    updateYearLabel();
    clearSelection();
    state.fitted = false;
    render();
  });

  window.addEventListener("hashchange", () => {
    const match = window.location.hash.match(/node=([a-z0-9-]+)/);
    if (match && byId.has(match[1])) selectNode(match[1], false);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && state.selected) clearSelection();
  });
}

function filtered() {
  const query = state.query;
  const nodes = state.nodes.filter((node) => {
    if (!state.activeTypes.has(node.type)) return false;
    // A course module's own readings are always present: the year window exists
    // to trim context, not to hide the things the module is about. Without this,
    // a 2026 module loses every subject whose story began earlier.
    const inFocus = Boolean(state.focusSet) && state.focusSet.has(node.id);
    if (!inFocus) {
      if (node.year_start && node.year_start > state.year) return false;
      if (node.year_start && node.year_start < state.yearFrom) return false;
    }
    if (query) {
      const hay = [node.title, node.summary, (node.tags || []).join(" "), node.id]
        .join(" ")
        .toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  const visible = new Set(nodes.map((n) => n.id));
  const edges = state.edges.filter((edge) => {
    if (!state.showMentions && !edge.explicit) return false;
    return visible.has(idOf(edge.source)) && visible.has(idOf(edge.target));
  });

  // Count parallel edges so curved siblings can be spaced apart.
  const pairCount = new Map();
  for (const edge of edges) {
    const key = [idOf(edge.source), idOf(edge.target)].sort().join("::");
    pairCount.set(key, (pairCount.get(key) || 0) + 1);
  }
  const pairIndex = new Map();
  const curved = edges.map((edge) => {
    const key = [idOf(edge.source), idOf(edge.target)].sort().join("::");
    const total = pairCount.get(key);
    const index = pairIndex.get(key) || 0;
    pairIndex.set(key, index + 1);
    return {
      ...edge,
      source: idOf(edge.source),
      target: idOf(edge.target),
      curveOffset: total === 1 ? 0 : (index - (total - 1) / 2) * 30,
    };
  });

  return {
    nodes: nodes.map((node) => ({ ...node })),
    edges: curved,
  };
}

function linkPath(edge) {
  const source = edge.source;
  const target = edge.target;
  const dx = target.x - source.x;
  const dy = target.y - source.y;
  const dist = Math.hypot(dx, dy) || 1;
  const ux = dx / dist;
  const uy = dy / dist;

  const startX = source.x + ux * (nodeRadius(source) + 2);
  const startY = source.y + uy * (nodeRadius(source) + 2);
  const endPad = nodeRadius(target) + 7;

  if (!edge.curveOffset) {
    return `M${startX},${startY}L${target.x - ux * endPad},${target.y - uy * endPad}`;
  }

  const midX = (source.x + target.x) / 2 - uy * edge.curveOffset;
  const midY = (source.y + target.y) / 2 + ux * edge.curveOffset;
  const cdx = target.x - midX;
  const cdy = target.y - midY;
  const cdist = Math.hypot(cdx, cdy) || 1;
  const endX = target.x - (cdx / cdist) * endPad;
  const endY = target.y - (cdy / cdist) * endPad;
  return `M${startX},${startY}Q${midX},${midY} ${endX},${endY}`;
}

function labelPoint(edge) {
  const source = edge.source;
  const target = edge.target;
  const dx = target.x - source.x;
  const dy = target.y - source.y;
  const dist = Math.hypot(dx, dy) || 1;
  const shift = edge.curveOffset * 0.55;
  return {
    x: (source.x + target.x) / 2 - (dy / dist) * shift,
    y: (source.y + target.y) / 2 + (dx / dist) * shift,
  };
}

// The layout is shipped with the artifact, not solved in the browser, so nothing
// centres it automatically. Fit the canvas to the node bounds on first paint and
// on reset; leave the visitor's own pan and zoom alone after that.
function fitToNodes() {
  const el = svg && svg.node();
  if (!el || !state.nodes.length) return;
  const width = el.clientWidth || 900;
  const height = el.clientHeight || 600;

  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  for (const node of state.nodes) {
    if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) continue;
    minX = Math.min(minX, node.x);
    maxX = Math.max(maxX, node.x);
    minY = Math.min(minY, node.y);
    maxY = Math.max(maxY, node.y);
  }
  if (!Number.isFinite(minX)) return;

  const spanX = Math.max(maxX - minX, 1);
  const spanY = Math.max(maxY - minY, 1);
  // Proportional padding: a fixed 140px eats a third of a phone canvas and none of
  // a desktop one, which is how the map ended up a stamp in the middle of a phone.
  const margin = Math.min(140, Math.min(width, height) * 0.2);
  const scale = Math.min((width - margin) / spanX, (height - margin) / spanY, 1.1);
  const transform = d3.zoomIdentity
    .translate(width / 2, height / 2)
    .scale(scale)
    .translate(-(minX + maxX) / 2, -(minY + maxY) / 2);
  svg.call(zoomBehavior.transform, transform);
}

function render() {
  const { nodes, edges } = filtered();

  // filtered() hands back edges whose endpoints are ids. The force simulation used
  // to rewrite those into node objects for us; without it, point them at the nodes
  // this render is drawing, so linkPath reads real coordinates instead of NaN.
  const drawn = new Map(nodes.map((node) => [node.id, node]));
  for (const edge of edges) {
    edge.source = drawn.get(idOf(edge.source)) || edge.source;
    edge.target = drawn.get(idOf(edge.target)) || edge.target;
  }

  document.getElementById("stats-badge").textContent =
    `${nodes.length} nodes, ${edges.length} edges`;

  // Restore layout from the previous render so filtering does not reshuffle.
  for (const node of nodes) {
    const saved = positions.get(node.id);
    if (saved) {
      node.x = saved.x;
      node.y = saved.y;
      node.vx = 0;
      node.vy = 0;
    }
  }

  edgeSel = edgeLayer
    .selectAll("path")
    .data(edges, (d) => d.id)
    .join("path")
    .attr("fill", "none")
    .attr("stroke", (d) => predicateColor(d.predicate))
    .attr("stroke-width", (d) => (d.explicit ? 1.7 : 1.05))
    .attr("stroke-dasharray", (d) => (d.explicit ? null : "4,4"))
    .attr("stroke-opacity", (d) => (d.explicit ? 0.72 : 0.45))
    .attr("marker-end", (d) => `url(#arrow-${d.predicate})`)
    .classed("dimmed", dimmedEdge);

  edgeLabelSel = edgeLabelLayer
    .selectAll("text")
    .data(edges, (d) => d.id)
    .join("text")
    .attr("class", "edge-label")
    .attr("text-anchor", "middle")
    .text((d) => d.predicate);

  // Invisible wide strokes so a 1.7px edge can still be hovered, and the label
  // appears on demand instead of every incident edge shouting at once.
  edgeHitSel = edgeHitLayer
    .selectAll("path")
    .data(edges, (d) => d.id)
    .join("path")
    .attr("fill", "none")
    .attr("stroke", "transparent")
    .attr("stroke-width", 14)
    .attr("pointer-events", "stroke")
    .on("mouseenter", (event, d) => {
      edgeLabelSel.filter((label) => label.id === d.id).classed("visible", true);
    })
    .on("mouseleave", (event, d) => {
      if (!state.selected) {
        edgeLabelSel.filter((label) => label.id === d.id).classed("visible", false);
      } else if (!isIncident(d)) {
        edgeLabelSel.filter((label) => label.id === d.id).classed("visible", false);
      }
    });

  nodeSel = nodeLayer
    .selectAll("circle")
    .data(nodes, (d) => d.id)
    .join("circle")
    .attr("r", nodeRadius)
    .attr("fill", (d) => TYPE_COLORS[d.type] || "#a89984")
    .attr("stroke", "#1d2021")
    .attr("stroke-width", 2)
    .attr("data-node-id", (d) => d.id)
    .classed("dimmed", dimmedNode)
    .style("cursor", "pointer")
    .on("click", (event, d) => {
      event.stopPropagation();
      selectNode(d.id);
    })
    .call(
      d3
        .drag()
        .on("start", (event, d) => {
          if (event.sourceEvent) event.sourceEvent.stopPropagation();
          d.dragged = true;
        })
        .on("drag", (event, d) => {
          d.x = event.x;
          d.y = event.y;
          draw();
        })
        .on("end", (event, d) => {
          d.dragged = false;
          declutterLabels();
        })
    );

  labelSel = nodeLabelLayer
    .selectAll("text")
    .data(nodes, (d) => d.id)
    .join("text")
    .attr("class", (d) => `node-label${d.degree > 5 ? "" : " low-priority"}`)
    .classed("dimmed", dimmedNode)
    .attr("dx", (d) => nodeRadius(d) + 5)
    .attr("dy", 4)
    .text((d) => d.title);

  // Positions ship in the index (scripts/layout.py). Drawing them is the whole
  // animation: no force simulation, so the picture is identical on every load and
  // the page stops burning CPU once it has painted.
  const draw = () => {
    edgeSel.attr("d", linkPath);
    edgeHitSel.attr("d", linkPath);
    edgeLabelSel.each(function (d) {
      const point = labelPoint(d);
      d3.select(this).attr("x", point.x).attr("y", point.y);
    });
    nodeSel.attr("cx", (d) => d.x).attr("cy", (d) => d.y);
    labelSel.attr("x", (d) => d.x).attr("y", (d) => d.y);
    for (const node of nodes) {
      positions.set(node.id, { x: node.x, y: node.y });
    }
  };
  draw();

  if (state.selected && byId.has(state.selected)) highlightNeighborhood(state.selected);
  else {
    for (const node of nodes) highlightNode(node, false);
  }

  if (!state.fitted) {
    fitToNodes();
    state.fitted = true;
  }
  declutterLabels();
  clearTimeout(settleTimer);
  settleTimer = setTimeout(declutterLabels, 300);
}

// The layout puts labels where the circles land. Labels do not repel, so a
// few always overlap. Greedy declutter: the busiest nodes keep their label, and
// a label that collides with one already kept is hidden. The count is asserted
// in verification rather than eyeballed.
function declutterLabels() {
  if (!labelSel) return;

  const elements = labelSel.nodes();
  const items = elements
    .map((el) => ({ el, datum: d3.select(el).datum() }))
    .filter((item) => Number.isFinite(item.datum.x) && Number.isFinite(item.datum.y))
    .sort((a, b) => (b.datum.degree || 0) - (a.datum.degree || 0));

  // Before the first tick every label sits at the origin, so measuring them
  // would mark all but one as collided.
  if (!items.length || items.length !== elements.length) return;

  // Unhide everything first, then measure in one pass. Measuring an element in
  // the same statement that unhides it can return a stale box, which silently
  // leaves the previously hidden label unchecked.
  for (const el of elements) d3.select(el).classed("collided", false);
  const boxes = new Map(elements.map((el) => [el, el.getBBox()]));

  const kept = [];
  for (const item of items) {
    const box = boxes.get(item.el);
    if (!box || !box.width || !box.height) continue;
    // Inflate by the halo so a near-miss does not ship as visual overlap.
    const pad = 3;
    const inflated = {
      x: box.x - pad,
      y: box.y - pad,
      width: box.width + pad * 2,
      height: box.height + pad * 2,
    };
    const overlaps = kept.some(
      (other) =>
        inflated.x < other.x + other.width &&
        other.x < inflated.x + inflated.width &&
        inflated.y < other.y + other.height &&
        other.y < inflated.y + inflated.height
    );
    if (overlaps) d3.select(item.el).classed("collided", true);
    else kept.push(inflated);
  }
}

function selectNode(nodeId, updateHash = true) {
  const node = byId.get(nodeId);
  if (!node) return;

  state.selected = nodeId;
  if (updateHash) history.replaceState(null, "", `#node=${nodeId}`);

  highlightNeighborhood(nodeId);
  openInspector(node);
  focusNode(node);
}

// The inspector covers the right edge of the canvas, so pan the selected node
// into the part of the canvas a visitor can actually see.
function focusNode(node) {
  const svgEl = svg.node();
  const width = svgEl.clientWidth;
  const height = svgEl.clientHeight;
  const panel = window.innerWidth > 720 ? Math.min(460, window.innerWidth * 0.94) : 0;
  const visibleWidth = width - panel;
  if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) return;

  const current = d3.zoomTransform(svgEl);
  const screenX = current.applyX(node.x);
  const screenY = current.applyY(node.y);
  const margin = 90;
  const alreadyVisible =
    screenX > margin && screenX < visibleWidth - margin && screenY > margin && screenY < height - margin;
  if (alreadyVisible) return;

  const scale = Math.max(current.k, 0.75);
  const transform = d3.zoomIdentity
    .translate(visibleWidth / 2 - node.x * scale, height / 2 - node.y * scale)
    .scale(scale);
  svg.transition().duration(350).call(zoomBehavior.transform, transform);
}

function openInspector(node) {
  const inspector = document.getElementById("inspector");
  inspector.classList.remove("hidden");
  inspector.setAttribute("aria-hidden", "false");

  const badge = document.getElementById("insp-type");
  badge.textContent = node.type;
  badge.style.background = TYPE_COLORS[node.type] || "#a89984";

  const years = [node.year_start, node.year_end]
    .filter((value) => value && value !== node.year_start)
    .join(" to ");
  document.getElementById("insp-era").textContent = node.year_start
    ? `${node.era} · ${node.year_start}${years ? " to " + years : ""}`
    : node.era;

  document.getElementById("insp-title").textContent = node.title;
  document.getElementById("insp-summary").textContent = node.summary;

  document.getElementById("insp-tags").innerHTML = (node.tags || [])
    .map((tag) => `<span class="tag">#${tag}</span>`)
    .join("");

  const outgoing = state.edges.filter(
    (edge) => idOf(edge.source) === node.id && (state.showMentions || edge.explicit)
  );
  const incoming = state.edges.filter(
    (edge) => idOf(edge.target) === node.id && (state.showMentions || edge.explicit)
  );

  renderRelations("insp-outgoing", "outgoing", outgoing, (edge) => idOf(edge.target));
  renderRelations("insp-incoming", "incoming", incoming, (edge) => idOf(edge.source));

  const body = document.getElementById("insp-body");
  const sources = document.getElementById("insp-sources");
  body.innerHTML = "";
  sources.innerHTML = "";

  // A fast click sequence can land two fetches out of order. The later selection
  // owns the panel, so an earlier response is dropped rather than painted.
  const token = ++bodyRequest;
  loadBody(node.id)
    .then((data) => {
      if (token !== bodyRequest) return;
      body.innerHTML = data.html || "";
      body.querySelectorAll("a.wikilink").forEach((link) => {
        link.addEventListener("click", (event) => {
          event.preventDefault();
          selectNode(link.dataset.nodeId);
        });
      });

      const listed = data.sources || [];
      if (listed.length) {
        sources.innerHTML =
          '<div class="sources-title">sources</div>' +
          listed
            .map(
              (url) =>
                `<a href="${url}" target="_blank" rel="noopener">${url.replace(/^https?:\/\//, "")}</a>`
            )
            .join("");
      } else {
        sources.innerHTML =
          '<div class="sources-title">sources</div>' +
          '<span class="missing">not yet cited</span>';
      }
      inspector.scrollTop = 0;
    })
    .catch(() => {
      if (token !== bodyRequest) return;
      body.innerHTML =
        '<p class="missing">this note has no body file in the build</p>';
    });
}

const PREDICATE_VERBS = {
  created_persona: "",
  portrayed_by: "played by",
  reenacts: "reenacts",
  appeared_in: "in",
  directed_or_created: "made",
  produced: "produced",
  bridges: "introduced",
  uses_mechanism: "uses",
  prefigures: "prefigures",
  featured_artifact: "features",
  mentions: "mentions",
};

function renderRelations(containerId, heading, edges, otherId) {
  const container = document.getElementById(containerId);
  if (!edges.length) {
    container.innerHTML = "";
    return;
  }
  container.innerHTML = `<div class="rel-group-title">${heading}</div>`;
  for (const edge of edges) {
    const other = byId.get(otherId(edge));
    if (!other) continue;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "rel-pill";
    const verb = PREDICATE_VERBS[edge.predicate] || edge.predicate;
    btn.innerHTML =
      `<span class="rel-pred">${verb || edge.predicate}</span>` +
      `<span>${other.title}</span>`;
    btn.addEventListener("click", () => selectNode(other.id));
    container.appendChild(btn);
  }
}

function highlightNode(node, active) {
  nodeSel
    .filter((d) => d.id === node.id)
    .attr("stroke", active ? "#fbf1c7" : "#1d2021")
    .attr("stroke-width", active ? 3 : 2)
    .attr("opacity", active ? 1 : 0.22);
  labelSel.filter((d) => d.id === node.id).attr("opacity", active ? 1 : 0.28);
}

function isIncident(edge) {
  if (!state.selected) return false;
  return idOf(edge.source) === state.selected || idOf(edge.target) === state.selected;
}

function highlightNeighborhood(nodeId) {
  const neighbors = new Set([nodeId]);
  const incident = [];
  for (const edge of state.edges) {
    if (!state.showMentions && !edge.explicit) continue;
    const source = idOf(edge.source);
    const target = idOf(edge.target);
    if (source === nodeId) {
      neighbors.add(target);
      incident.push(edge.id);
    }
    if (target === nodeId) {
      neighbors.add(source);
      incident.push(edge.id);
    }
  }

  nodeSel
    .attr("opacity", (d) => (neighbors.has(d.id) ? 1 : 0.18))
    .attr("stroke", (d) => (d.id === nodeId ? "#fbf1c7" : "#1d2021"))
    .attr("stroke-width", (d) => (d.id === nodeId ? 3 : 2));

  labelSel.attr("opacity", (d) => (neighbors.has(d.id) ? 1 : 0.2));

  edgeSel
    .attr("stroke-opacity", (d) => {
      const hit = idOf(d.source) === nodeId || idOf(d.target) === nodeId;
      if (hit) return d.explicit ? 0.95 : 0.7;
      return 0.08;
    })
    .attr("stroke-width", (d) => {
      const hit = idOf(d.source) === nodeId || idOf(d.target) === nodeId;
      return hit ? 2.4 : d.explicit ? 1.7 : 1.05;
    });

  // Past a dozen incident edges the labels collide into noise, so the legend
  // and the inspector pills carry the predicate names instead.
  const showAllLabels = incident.length <= 14;
  edgeLabelSel.classed(
    "visible",
    (d) => showAllLabels && incident.includes(d.id)
  );
}

function clearSelection() {
  state.selected = null;
  history.replaceState(null, "", window.location.pathname + window.location.search);

  const inspector = document.getElementById("inspector");
  inspector.classList.add("hidden");
  inspector.setAttribute("aria-hidden", "true");

  nodeSel.attr("opacity", 1).attr("stroke", "#1d2021").attr("stroke-width", 2);
  labelSel.attr("opacity", 1);
  edgeSel
    .attr("stroke-opacity", (d) => (d.explicit ? 0.72 : 0.45))
    .attr("stroke-width", (d) => (d.explicit ? 1.7 : 1.05));
  edgeLabelSel.classed("visible", false);
}

// Public surface used by course.js. Kept deliberately small: set a module state,
// clear it, or open a node. Everything else stays private to this file.
window.atlas = {
  applyModule(module) {
    const years = module.years || [state.minYear, state.maxYear];
    state.yearFrom = years[0];
    state.year = years[1];

    const wanted = new Set(
      (module.types || []).filter((type) => state.types.includes(type))
    );
    state.activeTypes = wanted.size ? wanted : new Set(state.types);
    // course.json resolves readings to objects so the lesson can print titles;
    // the map only cares about ids.
    state.focusSet = new Set(
      (module.readings || []).map((reading) =>
        typeof reading === "string" ? reading : reading.id
      )
    );

    document.getElementById("year-slider").value = String(state.year);
    updateYearLabel();
    syncChips();
    render();
  },

  clearModule() {
    state.yearFrom = state.minYear;
    state.year = state.maxYear;
    state.activeTypes = new Set(state.types);
    state.focusSet = null;
    document.getElementById("year-slider").value = String(state.maxYear);
    updateYearLabel();
    syncChips();
    render();
  },

  select(nodeId) {
    if (byId.has(nodeId)) selectNode(nodeId);
  },

  has(nodeId) {
    return byId.has(nodeId);
  },
};

init().catch((error) => {
  document.getElementById("stats-badge").textContent = "graph failed to load";
  console.error(error);
});
