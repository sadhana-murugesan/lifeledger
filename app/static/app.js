const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const rs = p => "₹" + (p / 100).toLocaleString("en-IN", {minimumFractionDigits: 2});
const today = () => new Date().toLocaleDateString("en-CA");
let db, edit = null, month = today().slice(0, 7), filter = {}, sort = {key: "date", dir: -1}, csvText = "", mapping = {}, preview, charts = [];

async function api(url, method = "GET", body) {
  const r = await fetch("/api/" + url, {method, headers: {"X-App": "1", "Content-Type": "application/json"}, body: body && JSON.stringify(body)});
  const out = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof out.detail === "string" ? out.detail : "Please check the values entered"), {code: r.status});
  return out;
}
async function load() {
  try { db = await api("data?month=" + month); } catch (e) { db = null; if (e.code !== 401) alert(e.message); }
  render();
}

// [name, label, type or options]
const cats = () => db.categories.map(c => c.name);
const forms = {
  transactions: () => [["title", "Title"], ["amount", "Amount ₹", "money"], ["date", "Date", "date"], ["kind", "Type", ["expense", "income"]], ["category", "Category", cats()], ["method", "Payment method", ["UPI", "Cash", "Card", "Bank transfer", "Other"]], ["description", "Description", "optional"]],
  subscriptions: () => [["name", "Name"], ["amount", "Amount ₹", "money"], ["frequency", "Billing", ["monthly", "weekly", "quarterly", "yearly"]], ["start_date", "Start date", "date"], ["next_date", "Next renewal (blank = auto)", "optdate"], ["category", "Category", cats()], ["status", "Status", ["active", "paused", "cancelled"]]],
  budgets: () => [["month", "Month", "month"], ["category", "Category", cats()], ["limit", "Limit ₹", "money"]],
  goals: () => [["name", "Goal"], ["target", "Target ₹", "money"], ["target_date", "Target date", "date"]],
  reminders: () => [["title", "Bill"], ["amount", "Amount ₹", "money"], ["date", "Due date", "date"], ["status", "Status", ["due", "paid"]]],
  categories: () => [["name", "New category"]]
};
function form(res) {
  const old = edit && edit.res === res ? db[res].find(x => x.id === edit.id) : null;
  return `<form class="box" data-res="${res}">${forms[res]().map(([n, label, type]) => {
    let v = old?.[n] ?? "";
    if (type === "money" && old) v /= 100;
    const input = Array.isArray(type) ? `<select name="${n}">${type.map(o => `<option ${o === v ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>`
      : `<input name="${n}" value="${esc(v)}" type="${{money: "number", date: "date", optdate: "date", month: "month"}[type] || "text"}" ${type === "money" ? 'step="0.01" min="0.01"' : ""} ${type?.startsWith?.("opt") ? "" : "required"}>`;
    return `<label>${label}${input}</label>`;
  }).join("")}<button>${old ? "Save changes" : "Add"}</button>${old ? `<button type="button" class="soft" data-act="cancel">Cancel</button>` : ""}</form>`;
}
const buttons = (res, id) => `${res === "categories" ? "" : `<button class="soft" data-act="edit" data-res="${res}" data-id="${id}">Edit</button> `}<button class="soft" data-act="delete" data-res="${res}" data-id="${id}">Delete</button>`;
function table(rows, cols, res) {
  if (!rows.length) return `<div class="box">Nothing here yet.</div>`;
  const list = [...rows].sort((a, b) => (a[sort.key] > b[sort.key] ? 1 : a[sort.key] < b[sort.key] ? -1 : 0) * sort.dir);
  return `<div class="box scroll"><table><tr>${cols.map(c => `<th data-sort="${c}">${c.replace("_", " ")} ↕</th>`).join("")}<th></th></tr>${list.map(r =>
    `<tr>${cols.map(c => `<td>${["amount", "limit"].includes(c) ? rs(r[c]) : esc(r[c])}</td>`).join("")}<td>${res ? buttons(res, r.id) : ""}${res === "subscriptions" && r.status === "active" ? ` <button data-act="pay" data-id="${r.id}">Mark paid</button>` : ""}</td></tr>`).join("")}</table></div>`;
}
const cards = list => `<div class="grid">${list.map(([k, v], i) => `<div class="box c${i % 4}">${k}<span class="num">${v}</span></div>`).join("")}</div>`;
const upcoming = () => [...db.subscriptions.filter(s => s.status === "active").map(s => ({date: s.next_date, title: s.name, amount: s.amount, type: "Subscription"})),
  ...db.reminders.filter(r => r.status === "due").map(r => ({...r, type: "Bill"}))]
  .filter(x => x.date <= new Date(Date.now() + 30 * 864e5).toLocaleDateString("en-CA")).sort((a, b) => a.date.localeCompare(b.date));
const due = () => upcoming().map(x => `<p class="${x.date < today() ? "over" : ""}">${x.date}: ${esc(x.title)}, ${rs(x.amount)} (${x.type}${x.date < today() ? ", overdue" : ""})</p>`).join("") || "<p>Nothing due in the next 30 days.</p>";
const budgetList = actions => db.budgets.filter(b => b.month === month).map(b => `<div class="box"><b>${esc(b.category)}</b> ${rs(b.spent)} of ${rs(b.limit)} (${b.percent}%), remaining ${rs(b.remaining)}
  <progress max="100" value="${b.percent}"></progress>${b.percent > 100 ? '<p class="over">Over the limit</p>' : b.percent >= 80 ? '<p class="warn">80% or more used</p>' : ""}${actions ? buttons("budgets", b.id) : ""}</div>`).join("") || `<div class="box">No budgets for this month.</div>`;
const picker = () => `<p>Month <input type="month" id="month" value="${month}"></p>`;
const chartBoxes = `<div class="grid"><div class="box"><h3>Income and expense</h3><canvas id="trend"></canvas></div><div class="box"><h3>Spending by category</h3><canvas id="cat"></canvas></div></div>`;

const pages = {
  dashboard: () => { const s = db.summary; return `<h2>Dashboard</h2>${picker()}${cards([["Total income", rs(s.income)], ["Total expenses", rs(s.expense)], ["Available balance", rs(s.balance)], ["Savings this month", rs(s.month_income - s.month_expense)]])}
    ${chartBoxes}<h3>Budget usage</h3>${budgetList()}<h3>Upcoming payments</h3><div class="box">${due()}</div><h3>Recent transactions</h3>${table([...db.transactions].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 5), ["date", "title", "category", "kind", "amount"])}`; },
  transactions: () => {
    const f = filter, rows = db.transactions.filter(t => (!f.q || (t.title + " " + t.description).toLowerCase().includes(f.q.toLowerCase())) && (!f.kind || t.kind === f.kind) && (!f.category || t.category === f.category) && (!f.from || t.date >= f.from) && (!f.to || t.date <= f.to));
    const opts = (list, v, all) => `<option value="">${all}</option>` + list.map(o => `<option ${o === v ? "selected" : ""}>${esc(o)}</option>`).join("");
    return `<h2>Transactions</h2><p><a class="btn" href="#add">Add transaction</a></p><form class="box" id="filter"><input name="q" placeholder="Search" value="${esc(f.q)}"><select name="kind">${opts(["income", "expense"], f.kind, "All types")}</select><select name="category">${opts(cats(), f.category, "All categories")}</select><label>From<input type="date" name="from" value="${f.from || ""}"></label><label>To<input type="date" name="to" value="${f.to || ""}"></label><button>Filter</button></form>${table(rows, ["date", "title", "category", "kind", "method", "amount"], "transactions")}
    <h3>Import CSV</h3><div class="box"><input type="file" id="file" accept=".csv">${mapping.headers ? `<form id="map">${["date", "title", "amount", "kind", "category", "method", "description"].map(k => `<label>${k}<select name="${k}"><option value="">(none)</option>${mapping.headers.map(h => `<option ${(mapping.chosen?.[k] ?? k) === h ? "selected" : ""}>${esc(h)}</option>`).join("")}</select></label>`).join("")}<button>Preview</button></form>` : ""}
    ${preview ? `<p><b>${preview.valid.length} ${preview.committed ? "imported" : "ready to import"}, ${preview.rejected.length} rejected</b></p>${preview.valid.map(t => `<div>${t.date} ${esc(t.title)} ${rs(t.amount)} ${t.kind}</div>`).join("")}${preview.rejected.map(r => `<div class="over">Line ${r.line}: ${esc(r.reason)}</div>`).join("")}${!preview.committed && preview.valid.length ? '<button data-act="commit">Import valid rows</button>' : ""}` : ""}</div>`;
  },
  add: () => `<h2>${edit ? "Edit" : "Add"} transaction</h2>${form("transactions")}`,
  subscriptions: () => `<h2>Subscriptions</h2>${cards([["Monthly cost (average)", rs(db.summary.monthly)], ["Annual cost", rs(db.summary.yearly)]])}${form("subscriptions")}${table(db.subscriptions, ["name", "amount", "frequency", "next_date", "category", "status"], "subscriptions")}<h3>History</h3>${table(db.events, ["date", "name", "note"])}`,
  budgets: () => `<h2>Budgets</h2>${picker()}${form("budgets")}${budgetList(true)}`,
  goals: () => `<h2>Savings goals</h2>${form("goals")}<div class="grid">${db.goals.map(g => `<div class="box"><h3>${esc(g.name)}</h3>${rs(g.saved)} of ${rs(g.target)} by ${g.target_date}<progress max="100" value="${g.percent}"></progress>${g.percent}% ${g.complete ? "✅ Completed" : "in progress"}
    <form data-goal="${g.id}"><input name="amount" type="number" step="0.01" min="0.01" placeholder="Amount ₹" required><button value="1">Add</button><button value="-1" class="soft">Remove</button></form>${buttons("goals", g.id)}</div>`).join("") || "No goals yet."}</div>`,
  reports: () => `<h2>Reports</h2>${picker()}<p><a class="btn" href="/api/export">Download transactions CSV</a></p>${chartBoxes}<div class="grid"><div class="box"><h3>Monthly savings</h3><canvas id="save"></canvas></div><div class="box"><h3>Subscription cost per year</h3><canvas id="subs"></canvas></div></div>
    <div class="box"><h3>Highest spending</h3>${Object.entries(db.summary.categories).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([k, v]) => `<p>${esc(k)}: ${rs(v)}</p>`).join("") || "No spending this month."}</div>`,
  reminders: () => `<h2>Reminders</h2><div class="box">${due()}<small>Reminders appear only inside this app.</small></div>${form("reminders")}${table(db.reminders, ["date", "title", "amount", "status"], "reminders")}`,
  settings: () => `<h2>Settings</h2><h3>Categories</h3>${form("categories")}${table(db.categories, ["name"], "categories")}<button data-act="logout">Log out</button>`
};
function draw(id, type, labels, sets) {
  if ($("#" + id)) charts.push(new Chart($("#" + id), {type, data: {labels, datasets: sets.map(([label, data, color]) => ({label, data: data.map(v => v / 100), backgroundColor: color || ["#b8afee", "#a8dcc0", "#f6c3c3", "#f7dc9f", "#b7d3f5", "#e3c2ea"]}))}}));
}
function render() {
  charts.forEach(c => c.destroy()); charts = [];
  $("aside").hidden = !db;
  if (!db) return void ($("main").innerHTML = `<div class="box"><h1>Welcome to LifeLedger</h1><p>Track money, bills and savings on your own computer.</p><form id="auth"><input name="username" placeholder="Username" minlength="3" required><input name="password" type="password" placeholder="Password (8+)" minlength="8" required><button value="login">Log in</button><button value="register" class="soft">Create account</button></form></div>`);
  let page = location.hash.slice(1);
  if (!pages[page]) page = "dashboard";
  $("nav").innerHTML = Object.keys(pages).map(p => `<a href="#${p}" class="${p === page ? "on" : ""}">${p === "add" ? "Add transaction" : p[0].toUpperCase() + p.slice(1)}</a>`).join("");
  $("main").innerHTML = pages[page]();
  const s = db.summary, t = s.trend, m = t.map(x => x.month), active = db.subscriptions.filter(x => x.status === "active");
  draw("trend", "bar", m, [["Income", t.map(x => x.income), "#a8dcc0"], ["Expense", t.map(x => x.expense), "#f6c3c3"]]);
  draw("cat", "doughnut", Object.keys(s.categories), [["Spent ₹", Object.values(s.categories)]]);
  draw("save", "line", m, [["Savings ₹", t.map(x => x.income - x.expense), "#6657c9"]]);
  draw("subs", "bar", active.map(x => x.name), [["₹ per year", active.map(x => x.amount * {weekly: 52, monthly: 12, quarterly: 4, yearly: 1}[x.frequency])]]);
}
const run = async work => { try { await work(); } catch (e) { alert(e.message); } };
document.addEventListener("submit", e => {
  e.preventDefault();
  const f = e.target, v = Object.fromEntries(new FormData(f)), b = e.submitter;
  run(async () => {
    if (f.id === "auth") await api(b.value, "POST", v);
    else if (f.id === "filter") { filter = v; return render(); }
    else if (f.id === "map") { mapping.chosen = v; preview = await api("import", "POST", {text: csvText, mapping: v}); return render(); }
    else if (f.dataset.goal) await api(`goals/${f.dataset.goal}/contribute`, "POST", {amount: Math.round(v.amount * 100) * Number(b.value)});
    else {
      const res = f.dataset.res, id = edit?.res === res ? edit.id : null;
      for (const [n, , type] of forms[res]()) { if (type === "money") v[n] = Math.round(v[n] * 100); if (type === "optdate" && !v[n]) v[n] = null; }
      await api(res + (id ? "/" + id : ""), id ? "PUT" : "POST", v);
      edit = null;
      if (location.hash === "#add") location.hash = "transactions";
    }
    await load();
  });
});
document.addEventListener("click", e => {
  const th = e.target.closest("[data-sort]"), b = e.target.closest("[data-act]");
  if (th) { sort = {key: th.dataset.sort, dir: sort.key === th.dataset.sort ? -sort.dir : 1}; return render(); }
  if (!b) return;
  const {act, res, id} = b.dataset;
  run(async () => {
    if (act === "edit") { edit = {res, id: +id}; if (res === "transactions") location.hash = "add"; return render(); }
    if (act === "cancel") { edit = null; return render(); }
    if (act === "delete") { if (!confirm("Delete this record?")) return; await api(`${res}/${id}`, "DELETE"); }
    if (act === "pay") { if (!confirm("Record this payment as an expense today?")) return; await api(`subscriptions/${id}/pay`, "POST"); }
    if (act === "commit") preview = await api("import", "POST", {text: csvText, mapping: mapping.chosen, commit: true});
    if (act === "logout") { await api("logout", "POST"); edit = preview = null; mapping = {}; filter = {}; csvText = ""; location.hash = ""; }
    await load();
  });
});
document.addEventListener("change", e => run(async () => {
  if (e.target.id === "month" && e.target.value) { month = e.target.value; await load(); }
  if (e.target.id === "file" && e.target.files[0]) { csvText = await e.target.files[0].text(); mapping = await api("import", "POST", {text: csvText}); preview = null; render(); }
}));
addEventListener("hashchange", () => { if (location.hash !== "#add") edit = null; if (db) render(); });
load();
