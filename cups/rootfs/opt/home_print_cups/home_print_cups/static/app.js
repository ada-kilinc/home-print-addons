// The Printers page. URLs stay relative: Ingress serves us under a prefix.
const STATUS = {
  ready: "Ready",
  printing: "Printing",
  stopped: "Stopped",
  not_connected: "Not connected",
  no_driver: "No driver found",
  error: "Setup failed",
  ignored: "Removed",
};
const CONNECTION = {
  usb: "USB",
  "ipp-usb": "USB (driverless)",
  virtual: "Virtual test printer",
  other: "Added by hand",
};

const $ = (id) => document.getElementById(id);
let busy = false;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c != null));
  return node;
}

async function call(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? "" : JSON.stringify(body),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.error || `HTTP ${res.status}`);
  }
}

async function act(button, path, body) {
  busy = true;
  button.disabled = true;
  $("message").hidden = true;
  try {
    await call(path, body);
  } catch (err) {
    $("message").textContent = err.message;
    $("message").hidden = false;
  } finally {
    busy = false;
    await refresh();
  }
}

function action(printer, label, name, { confirmText, danger } = {}) {
  const button = el("button", { type: "button", textContent: label });
  if (danger) button.className = "danger";
  button.onclick = () => {
    if (confirmText && !confirm(confirmText)) return;
    act(button, `api/printers/${encodeURIComponent(printer.key)}/${name}`);
  };
  return button;
}

function actions(p) {
  const manual = p.chosen_by === "manual";
  const list = [];
  if (p.status === "ignored") {
    list.push(action(p, "Set up again", "setup-again"));
    return list;
  }
  if (["ready", "printing", "stopped"].includes(p.status)) {
    list.push(
      action(p, "Print test page", "test-page", {
        confirmText: `Print a test page on ${p.name}?`,
      }),
    );
  }
  if (!manual && p.status !== "not_connected") {
    const choose = el("button", {
      type: "button",
      textContent: p.driver ? "Change driver" : "Choose driver",
    });
    choose.onclick = () => openDrivers(p);
    list.push(choose);
  }
  if (p.status === "error" || p.status === "no_driver") {
    list.push(action(p, "Try again", "setup-again"));
  }
  if (p.connection !== "virtual") {
    list.push(
      action(p, "Remove", "remove", {
        danger: true,
        confirmText: manual
          ? `Delete the queue ${p.queue}?`
          : `Remove ${p.name}? It won't be set up again until you choose "Set up again".`,
      }),
    );
  }
  return list;
}

function card(p) {
  const details = [CONNECTION[p.connection] || p.connection];
  if (p.queue) details.push(`Queue ${p.queue}`);
  if (p.driver) details.push(p.driver);
  if (p.chosen_by === "user") details.push("driver chosen by you");
  return el(
    "li",
    {},
    el(
      "div",
      { className: "top" },
      el("span", { className: "name", textContent: p.name }),
      el("span", {
        className: `status ${p.status}`,
        textContent: STATUS[p.status] || p.status,
      }),
    ),
    el("p", { className: "details", textContent: details.join(" · ") }),
    p.error ? el("p", { className: "fault", textContent: p.error }) : null,
    el("div", { className: "actions" }, ...actions(p)),
  );
}

async function refresh() {
  if (busy) return;
  try {
    const res = await fetch("api/printers");
    const data = await res.json();
    $("port-busy").hidden = !data.port_busy;
    $("scheduler-down").hidden = data.port_busy || data.scheduler_running;
    $("empty").hidden = data.printers.length > 0;
    $("printers").replaceChildren(...data.printers.map(card));
  } catch (err) {
    $("message").textContent = `Could not load printers: ${err.message}`;
    $("message").hidden = false;
  }
}

// -- driver chooser ---------------------------------------------------------

let chosenPrinter = null;
let searchTimer = null;

function openDrivers(p) {
  chosenPrinter = p;
  $("driver-for").textContent = p.name;
  $("driver-search").value = p.name;
  $("driver-list").replaceChildren();
  $("driver-dialog").showModal();
  searchDrivers();
}

async function searchDrivers() {
  const q = $("driver-search").value;
  const res = await fetch(`api/drivers?q=${encodeURIComponent(q)}`);
  const drivers = res.ok ? await res.json() : [];
  const items = drivers.map((d) => {
    const button = el(
      "button",
      { type: "button" },
      d.make_model,
      el("small", { textContent: d.name }),
    );
    button.onclick = () => {
      $("driver-dialog").close();
      act(
        button,
        `api/printers/${encodeURIComponent(chosenPrinter.key)}/driver`,
        { driver: d.name },
      );
    };
    return el("li", {}, button);
  });
  $("driver-list").replaceChildren(
    ...(items.length ? items : [el("li", { textContent: "No matching drivers." })]),
  );
}

$("driver-search").oninput = () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(searchDrivers, 250);
};
$("rescan").onclick = () => act($("rescan"), "api/rescan");

refresh();
setInterval(refresh, 10000);
