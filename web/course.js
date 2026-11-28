// The course view.
//
// Reads dist/course.json, which scripts/build_course.py compiled against the
// graph. Nothing here knows what a node contains: it renders what the compiler
// resolved, and every "show on map" call goes through the small window.atlas API
// in app.js so the two views cannot disagree about state.

const courseState = {
  data: null,
  module: null,
};

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key === "html") node.innerHTML = value;
    else if (key.startsWith("on") && typeof value === "function") {
      node.addEventListener(key.slice(2), value);
    } else if (value !== null && value !== undefined) {
      node.setAttribute(key, value);
    }
  }
  for (const child of [].concat(children)) {
    // Optional blocks return null when a module has nothing to compare; that must
    // collapse, not print the word "null" into the lesson.
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function setMode(mode) {
  const mapView = document.getElementById("map-view");
  const courseView = document.getElementById("course-view");
  const mapBtn = document.getElementById("mode-map");
  const courseBtn = document.getElementById("mode-course");
  const controls = document.querySelector(".topbar .controls");

  const isMap = mode === "map";
  mapView.classList.toggle("hidden", !isMap);
  courseView.classList.toggle("hidden", isMap);
  mapBtn.classList.toggle("active", isMap);
  courseBtn.classList.toggle("active", !isMap);
  mapBtn.setAttribute("aria-pressed", String(isMap));
  courseBtn.setAttribute("aria-pressed", String(!isMap));
  // The search, year and mention controls only govern the map.
  controls.style.visibility = isMap ? "visible" : "hidden";

  if (!isMap) {
    document.getElementById("inspector").classList.add("hidden");
    document.getElementById("course-main").focus({ preventScroll: true });
  }
  if (window.location.hash.startsWith("#course")) {
    // keep the hash in step with the visible pane
  } else if (!isMap) {
    history.replaceState(null, "", "#course");
  } else if (window.location.hash === "#course") {
    history.replaceState(null, "", window.location.pathname + window.location.search);
  }
}

function buildRail() {
  const rail = document.getElementById("course-rail");
  rail.innerHTML = "";

  rail.append(
    el("div", { class: "rail-title" }, ["Course outline"]),
    el(
      "button",
      {
        class: "rail-item",
        type: "button",
        onclick: () => showOverview(),
      },
      ["Overview"]
    )
  );

  for (const module of courseState.data.modules) {
    const button = el(
      "button",
      {
        class: "rail-item",
        type: "button",
        "data-module": module.id,
        onclick: () => showModule(module.id),
      },
      [module.title]
    );
    rail.append(button);
  }

  const meta = courseState.data.meta;
  rail.append(
    el("p", { class: "rail-meta" }, [
      `${meta.module_count} modules · ${meta.reading_count} readings · ` +
        `${meta.distinct_reading_count} distinct notes`,
    ])
  );
}

function markActive(id) {
  document.querySelectorAll("#course-rail .rail-item").forEach((item) => {
    item.classList.toggle("active", item.dataset.module === id);
  });
}

function readingsBlock(readings) {
  const list = el("ul", { class: "reading-list" });
  for (const reading of readings) {
    const button = el(
      "button",
      {
        class: "reading-chip",
        type: "button",
        onclick: () => openOnMap(reading.id),
        title: `Show ${reading.title} on the map`,
      },
      [reading.title]
    );
    list.append(
      el("li", { class: `reading reading-${reading.type}` }, [
        button,
        el("span", { class: "reading-type" }, [reading.type.replace("-", " ")]),
      ])
    );
  }
  return el("section", { class: "course-section" }, [
    el("h2", {}, ["Readings"]),
    el("p", { class: "course-note" }, [
      "Each is a note in the vault. Selecting one opens it on the map.",
    ]),
    list,
  ]);
}

function compareBlock(rows) {
  if (!rows.length) return null;
  const table = el("table", { class: "compare-table" });
  table.append(
    el("thead", {}, [
      el("tr", {}, [
        el("th", {}, ["Node"]),
        el("th", {}, ["Type"]),
        el("th", {}, ["Era"]),
        el("th", {}, ["Years"]),
        el("th", {}, ["Edges"]),
        el("th", {}, ["Sources"]),
      ]),
    ])
  );
  const body = el("tbody");
  for (const row of rows) {
    body.append(
      el("tr", {}, [
        el("td", {}, [el("button", { class: "link-btn", type: "button", onclick: () => openOnMap(row.id) }, [row.title])]),
        el("td", {}, [row.type.replace("-", " ")]),
        el("td", {}, [row.era.replace(/-/g, " ")]),
        el("td", {}, [row.year_end && row.year_end !== row.year_start ? `${row.year_start} to ${row.year_end}` : String(row.year_start || "n/a")]),
        el("td", {}, [String(row.degree)]),
        el("td", {}, [String(row.sources)]),
      ])
    );
  }
  table.append(body);
  return el("section", { class: "course-section" }, [
    el("h2", {}, ["For comparison"]),
    el("p", { class: "course-note" }, [
      "Generated from the compiled graph, not typed into the lesson.",
    ]),
    table,
  ]);
}

function openOnMap(nodeId, attempt = 0) {
  // A deep link can land here before app.js has fetched index.json, so retry a
  // few times rather than silently doing nothing.
  if (!window.atlas || !window.atlas.has(nodeId)) {
    if (attempt < 25) setTimeout(() => openOnMap(nodeId, attempt + 1), 200);
    return;
  }
  setMode("map");
  window.atlas.select(nodeId);
}

function objectivesBlock(module) {
  if (!module.objectives || !module.objectives.length) return null;
  return el("section", { class: "course-section" }, [
    el("h2", {}, ["By the end of this module"]),
    el(
      "ul",
      { class: "objectives" },
      module.objectives.map((line) => el("li", {}, [line]))
    ),
  ]);
}

function sessionsBlock(module) {
  if (!module.sessions || !module.sessions.length) return null;
  return el("section", { class: "course-section" }, [
    el("h2", {}, [`Sessions (${module.sessions.length})`]),
    ...module.sessions.map((session) =>
      el("article", { class: "session" }, [
        el("header", { class: "session-head" }, [
          el("h3", {}, [session.title]),
          el("span", { class: "session-meta" }, [
            `${session.minutes} min · ${session.lecture_words} words`,
          ]),
        ]),
        session.readings.length
          ? el("p", { class: "session-readings" }, [
              "Prepared with: " +
                session.readings.map((reading) => reading.title).join(", "),
            ])
          : null,
        session.readings.length
          ? el(
              "button",
              {
                class: "link-btn session-map",
                type: "button",
                onclick: () => {
                  // A session is the unit of study, so it gets its own map focus
                  // rather than borrowing the module's.
                  window.atlas.applyModule({
                    years: module.years,
                    types: module.types,
                    readings: session.readings.map((reading) => reading.id),
                  });
                  setMode("map");
                },
              },
              ["Show this session on the map"]
            )
          : null,
        el("div", { class: "course-prose", html: session.lecture_html }),
        session.discussion.length
          ? el("div", { class: "session-block" }, [
              el("h4", {}, ["Seminar"]),
              el(
                "ol",
                { class: "prompts" },
                session.discussion.map((prompt) => el("li", {}, [prompt]))
              ),
            ])
          : null,
      ])
    ),
  ]);
}

function termsBlock(module) {
  if (!module.terms || !module.terms.length) return null;
  return el("section", { class: "course-section" }, [
    el("h2", {}, ["Terms"]),
    el(
      "dl",
      { class: "terms" },
      module.terms.flatMap((entry) => [
        el("dt", {}, [entry.term]),
        el("dd", {}, [entry.gloss]),
      ])
    ),
  ]);
}

function assignmentBlock(module) {
  const work = module.assignment;
  if (!work) return null;
  return el("section", { class: "course-section" }, [
    el("h2", {}, ["Written work"]),
    el("div", { class: "assignment" }, [
      el("h3", {}, [work.title]),
      el("div", { class: "course-prose", html: work.prompt_html }),
      el("p", { class: "assignment-length" }, [`${work.length_words} words.`]),
      work.criteria.length
        ? el("div", { class: "session-block" }, [
            el("h4", {}, ["Criteria"]),
            el(
              "ul",
              { class: "criteria" },
              work.criteria.map((line) => el("li", {}, [line]))
            ),
          ])
        : null,
    ]),
  ]);
}

function moduleActions(module) {
  return el("div", { class: "course-actions" }, [
    el(
      "button",
      {
        class: "btn-primary",
        type: "button",
        onclick: () => {
          window.atlas.applyModule(module);
          setMode("map");
        },
      },
      ["Show this module on the map"]
    ),
    el(
      "button",
      {
        class: "btn-secondary",
        type: "button",
        onclick: () => {
          window.atlas.clearModule();
        },
      },
      ["Clear the filter"]
    ),
  ]);
}

function showOverview() {
  markActive(null);
  const main = document.getElementById("course-main");
  const data = courseState.data;
  main.innerHTML = "";
  main.append(
    el("article", { class: "course-article" }, [
      el("p", { class: "course-code" }, [data.course.code]),
      el("h1", {}, [data.course.title]),
      el("p", { class: "course-subtitle" }, [data.course.subtitle]),
      el("div", { class: "course-prose", html: data.course.abstract_html }),
      el("p", { class: "course-note" }, [
        `${data.meta.authored_count} of ${data.meta.module_count} modules carry full ` +
          `session notes; the rest are reading guides. ` +
          `${data.meta.session_count} sessions, ${data.meta.lecture_words} words of lecture.`,
      ]),
      el("section", { class: "course-section" }, [
        el("h2", {}, ["Modules"]),
        el(
          "ol",
          { class: "module-list" },
          data.modules.map((module) =>
            el("li", {}, [
              el("button", { class: "link-btn", type: "button", onclick: () => showModule(module.id) }, [module.title]),
              el("span", { class: "module-years" }, [`${module.years[0]}–${module.years[1]}`]),
              el("p", { class: "module-blurb" }, [
                module.sessions.length
                  ? `${module.sessions.length} sessions, ${module.readings.length} readings, ${module.compare.length} compared`
                  : `Reading guide: ${module.readings.length} readings, ${module.compare.length} compared`,
              ]),
            ])
          )
        ),
      ]),
      el("section", { class: "course-section" }, [
        el("h2", {}, ["How this is built"]),
        el("p", {}, [
          "The lessons are YAML, the readings are Obsidian notes, and the map is a " +
            "compiled JSON graph. The build resolves every node id in this syllabus " +
            "against the graph, so a lesson cannot outlive its evidence.",
        ]),
      ]),
    ])
  );
  // The overview owns the pane, but not the URL: a #node= deep link belongs to
  // the map, and rewriting it here sends the visitor to the course instead.
  if (window.location.hash !== "#course" && !/^#node=/.test(window.location.hash)) {
    history.replaceState(null, "", "#course");
  }
}

function showModule(moduleId) {
  const module = courseState.data.modules.find((item) => item.id === moduleId);
  if (!module) return;
  courseState.module = moduleId;
  markActive(moduleId);

  const main = document.getElementById("course-main");
  main.innerHTML = "";
  const article = el("article", { class: "course-article" }, [
    el("p", { class: "course-code" }, [`${module.years[0]}–${module.years[1]}`]),
    el("h1", {}, [module.title]),
    objectivesBlock(module),
    el("div", { class: "course-prose", html: module.essay_html }),
    sessionsBlock(module),
    readingsBlock(module.readings),
    termsBlock(module),
    assignmentBlock(module),
    compareBlock(module.compare),
    moduleActions(module),
  ]);
  main.append(article);
  main.scrollTop = 0;
  history.replaceState(null, "", `#course=${moduleId}`);
}

function routeFromHash() {
  const match = window.location.hash.match(/^#course(?:=(.+))?$/);
  if (!match) return; // #node=… belongs to the map; app.js handles it.
  setMode("course");
  const target = match[1];
  if (target && courseState.data.modules.some((m) => m.id === target)) {
    showModule(target);
  } else {
    showOverview();
  }
}

async function initCourse() {
  const res = await fetch("./course.json", { cache: "no-cache" });
  if (!res.ok) throw new Error(`course.json returned ${res.status}`);
  courseState.data = await res.json();
  buildRail();

  document.getElementById("mode-map").addEventListener("click", () => setMode("map"));
  document.getElementById("mode-course").addEventListener("click", () => setMode("course"));

  // Same-document hash changes do not reload the page, so the course has to
  // route them itself or a deep link silently leaves you on the old pane.
  window.addEventListener("hashchange", routeFromHash);

  if (/^#course/.test(window.location.hash)) routeFromHash();
  else showOverview();
}

document.addEventListener("DOMContentLoaded", () => {
  initCourse().catch((error) => {
    console.error(error);
    const main = document.getElementById("course-main");
    if (main) main.innerHTML = `<p class="course-note">course.json failed to load: ${error.message}</p>`;
  });
});
