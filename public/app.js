const get = id => document.getElementById(id);
const money = cents => (cents / 100).toFixed(2) + " PLN";
const cents = id => Math.round(Number(get(id).value) * 100);
const today = new Date().toLocaleDateString("sv-SE");
let key = sessionStorage.getItem("key") || "";
let report;
let editing;

get("month").value = today.slice(0, 7);
for (const name of ["Food", "Travel", "Home", "Study", "Other"]) {
  get("filter").add(new Option(name));
  get("category").add(new Option(name));
}

async function api(path, method = "GET", data) {
  get("error").textContent = "";
  const response = await fetch("/api/" + path, {
    method,
    headers: {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    body: JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

window.onunhandledrejection = event => {
  const message = event.reason.message || "Connection failed. Please retry.";
  if (document.querySelector("dialog[open]")) alert(message);
  else get("error").textContent = message;
};

get("create").onclick = async () => {
  const account = await api("accounts", "POST");
  get("newKey").value = account.key;
  get("account").hidden = false;
  get("welcome").hidden = true;
};

get("copy").onclick = async () => {
  await navigator.clipboard.writeText(get("newKey").value);
  get("copy").textContent = "Copied";
};

get("start").onclick = () => {
  key = get("newKey").value;
  return load();
};

get("login").onsubmit = event => {
  event.preventDefault();
  key = get("key").value.trim();
  return load();
};

get("logout").onclick = () => {
  sessionStorage.removeItem("key");
  location.reload();
};

// The server returns one month. Filtering the list leaves the monthly totals intact.
async function load() {
  const month = get("month").value;
  if (!month) return;
  const result = await api("expenses?month=" + month);
  if (month !== get("month").value) return;
  report = result;
  sessionStorage.setItem("key", key);
  get("welcome").hidden = get("account").hidden = true;
  get("dashboard").hidden = get("logout").hidden = false;

  let total = 0;
  for (const group of report.totals) total += group.total;
  get("spent").textContent = money(total);
  get("meter").max = report.budget || 1;
  get("meter").value = report.budget ? total : 0;
  const left = report.budget - total;
  get("balance").textContent = report.budget
    ? money(Math.abs(left)) + (left < 0 ? " over budget" : " left") + " of " + money(report.budget)
    : "No budget set for this month";
  get("budgetButton").textContent = report.budget ? "Edit budget" : "Set budget";

  const chart = get("chart");
  chart.textContent = total ? "" : "Add an expense to see the breakdown.";
  for (const group of report.totals) {
    const line = document.createElement("div");
    line.className = "legend";
    const value = document.createElement("span");
    value.textContent = money(group.total);
    line.append(group.category, value);
    const bar = document.createElement("progress");
    bar.max = total;
    bar.value = group.total;
    bar.setAttribute("aria-label", group.category);
    chart.append(line, bar);
  }
  showList();
}

function showList() {
  const list = get("list");
  list.replaceChildren();
  const filter = get("filter").value;
  for (const item of report.items) {
    if (filter && item.category !== filter) continue;
    const row = document.createElement("div");
    row.className = "row";
    const details = document.createElement("div");
    const info = document.createElement("span");
    info.textContent = item.category + " · " + item.day;
    details.append(item.title, info);
    const edit = document.createElement("button");
    edit.textContent = "Edit";
    edit.onclick = () => openEditor(item);
    const remove = document.createElement("button");
    remove.textContent = "Delete";
    remove.onclick = async () => {
      if (!confirm("Delete this expense?")) return;
      await api("expenses/" + item.id, "DELETE");
      await load();
    };
    row.append(details, money(item.cents), edit, remove);
    list.append(row);
  }
  if (!list.children.length) list.textContent = "No expenses in this view.";
}

function openEditor(item) {
  editing = item?.id;
  get("heading").textContent = editing ? "Edit expense" : "Add expense";
  get("title").value = item?.title || "";
  get("amount").value = item ? item.cents / 100 : "";
  get("category").value = item?.category || get("filter").value || "Food";
  const month = get("month").value;
  get("day").value = item?.day || (today.startsWith(month) ? today : month + "-01");
  get("editor").showModal();
}

get("expense").onsubmit = async event => {
  event.preventDefault();
  const data = {
    title: get("title").value, cents: cents("amount"),
    day: get("day").value, category: get("category").value
  };
  if (editing) await api("expenses/" + editing, "PUT", data);
  else await api("expenses", "POST", data);
  get("editor").close();
  get("month").value = data.day.slice(0, 7);
  get("filter").value = "";
  await load();
};

get("budgetButton").onclick = () => {
  get("cap").value = report.budget / 100 || "";
  get("limit").showModal();
};
get("budget").onsubmit = async event => {
  event.preventDefault();
  await api("budget", "PUT", {month: get("month").value, cents: cents("cap")});
  get("limit").close();
  await load();
};

get("add").onclick = () => openEditor();
get("month").onchange = () => {
  if (!get("month").value) get("month").value = today.slice(0, 7);
  return load();
};
get("filter").onchange = showList;
for (const button of document.querySelectorAll(".cancel")) {
  button.onclick = () => button.closest("dialog").close();
}
if (key) load();

