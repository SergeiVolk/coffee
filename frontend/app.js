/* Кофейня — SPA на чистом JS. Все данные идут через API-шлюз (/api/...). */
"use strict";

// ───────────────────────── утилиты ─────────────────────────
const $ = (s, r = document) => r.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = n => new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Math.round((+n || 0) * 100) / 100) + " ₽";
const num = n => new Intl.NumberFormat("ru-RU").format(n || 0);
const pad = n => String(n).padStart(2, "0");
const isoDate = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const today = () => isoDate(new Date());
const fmtDT = s => s ? `${s.slice(8, 10)}.${s.slice(5, 7)}.${s.slice(0, 4)} ${s.slice(11, 16)}` : "—";
const fmtD = s => s ? `${s.slice(8, 10)}.${s.slice(5, 7)}.${s.slice(0, 4)}` : "—";
const DAYS = ["Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"];
const STATUS = { new: "Новый", preparing: "Готовится", ready: "Готов", completed: "Выдан", cancelled: "Отменён" };
const NEXT = { new: ["preparing", "▶ В работу"], preparing: ["ready", "✔ Готов"], ready: ["completed", "Выдать"] };
const ICON = { "Напитки": "☕", "Десерты": "🥐", "Закуски": "🥪" };
const badge = s => `<span class="badge b-${s}">${STATUS[s]}</span>`;

async function api(method, path, body) {
  let res;
  try {
    res = await fetch("/api" + path, { method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch { toast("Нет связи с сервером", "err"); throw new Error("network"); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { toast(data.error || "Ошибка запроса", "err"); throw new Error(data.error || res.status); }
  return data;
}
const get = p => api("GET", p), post = (p, b) => api("POST", p, b), put = (p, b) => api("PUT", p, b), patch = (p, b) => api("PATCH", p, b), del = p => api("DELETE", p);

function toast(msg, kind = "") {
  const t = document.createElement("div");
  t.className = "toast " + kind; t.textContent = msg;
  $("#toasts").append(t); setTimeout(() => t.remove(), 3800);
}

function modal({ title, body, ok = "Сохранить", wide = false, onOk, hideOk = false }) {
  const root = $("#modal-root");
  root.innerHTML = `<div class="overlay"><div class="modal ${wide ? "wide" : ""}" role="dialog">
    <header><h2>${esc(title)}</h2><button class="x" aria-label="Закрыть">×</button></header>
    <div class="body">${body}</div>
    <footer><button class="btn" data-close>${hideOk ? "Закрыть" : "Отмена"}</button>${hideOk ? "" : `<button class="btn primary" data-ok>${esc(ok)}</button>`}</footer></div></div>`;
  const close = () => root.innerHTML = "";
  root.querySelector(".overlay").addEventListener("mousedown", e => { if (e.target.classList.contains("overlay")) close(); });
  root.querySelector(".x").onclick = close; root.querySelector("[data-close]").onclick = close;
  const first = root.querySelector("input,select"); if (first && !hideOk) first.focus();
  if (!hideOk) {
    const submit = async () => { try { if (await onOk(root.querySelector(".modal")) !== false) close(); } catch { /* ошибка уже показана */ } };
    root.querySelector("[data-ok]").onclick = submit;
    root.querySelector(".modal").addEventListener("keydown", e => { if (e.key === "Enter" && e.target.tagName === "INPUT") submit(); });
  }
  return { close, el: root.querySelector(".modal") };
}
const confirmBox = (text, onYes, ok = "Удалить") => modal({ title: "Подтверждение", body: `<p>${text}</p>`, ok, onOk: onYes });
const val = (el, name) => el.querySelector(`[name=${name}]`).value;

// ───────────────────────── роутер и вкладки ─────────────────────────
const TABS = [
  ["dashboard", "📊 Обзор", pageDashboard], ["pos", "🧾 Касса", pagePOS], ["orders", "📋 Заказы", pageOrders],
  ["menu", "☕ Меню", pageMenu], ["customers", "👥 Клиенты", pageCustomers], ["staff", "🧑‍🍳 Сотрудники", pageStaff], ["reports", "📈 Отчёты", pageReports],
];
const view = $("#view");
$("#tabs").innerHTML = TABS.map(([id, label]) => `<a href="#/${id}" data-tab="${id}">${label}</a>`).join("");

async function route() {
  const id = (location.hash.match(/^#\/(\w+)/) || [])[1] || "dashboard";
  const tab = TABS.find(t => t[0] === id) || TABS[0];
  document.querySelectorAll("#tabs a").forEach(a => a.classList.toggle("active", a.dataset.tab === tab[0]));
  view.innerHTML = `<div class="empty">Загрузка…</div>`;
  try { await tab[2](); } catch (e) { if (e.message !== "network") console.error(e); if (!view.querySelector(".page-head")) view.innerHTML = `<div class="card empty">Не удалось загрузить раздел. Проверьте, что сервисы запущены.</div>`; }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);

async function pollHealth() {
  try {
    const h = await (await fetch("/api/health")).json();
    $("#health").innerHTML = Object.entries(h).map(([k, v]) => `<i class="${v ? "" : "down"}" title="${k}: ${v ? "работает" : "не отвечает"}"></i>`).join("");
  } catch { $("#health").innerHTML = `<i class="down" title="Шлюз недоступен"></i>`; }
}

const head = (title, sub, actions = "") => `<div class="page-head"><div><h1>${title}</h1>${sub ? `<p>${sub}</p>` : ""}</div><div class="row">${actions}</div></div>`;
const empty = t => `<div class="empty">${t}</div>`;

// ───────────────────────── обзор ─────────────────────────
async function pageDashboard() {
  const [orders, menu, customers, shifts, sum] = await Promise.all([
    get("/orders?full=1&limit=300"), get("/menu"), get("/customers"), get(`/shifts?from=${today()}&to=${today()}`), get("/reports/summary")]);
  const t = today(), todayOrders = orders.filter(o => o.order_datetime.startsWith(t) && o.status !== "cancelled");
  const active = orders.filter(o => ["new", "preparing", "ready"].includes(o.status)).reverse();
  const stop = menu.filter(m => !m.available);
  const col = (st, title) => {
    const list = active.filter(o => o.status === st);
    return `<div class="col"><h3>${title}<span>${list.length}</span></h3>${list.map(o => `<div class="ticket">
      <div class="t-head"><span>№${o.id}</span><span class="muted small">${o.order_datetime.slice(11, 16)}</span></div>
      <ul>${o.items.map(i => `<li>${esc(i.item_name)} × ${i.quantity}</li>`).join("")}</ul>
      <div class="row"><button class="btn sm primary" data-adv="${o.id}:${NEXT[st][0]}">${NEXT[st][1]}</button><button class="btn sm danger" data-adv="${o.id}:cancelled">Отмена</button></div></div>`).join("") || `<div class="muted small">Пусто</div>`}</div>`;
  };
  view.innerHTML = head("Обзор", `Сегодня, ${fmtD(t)}`, `<a class="btn primary" href="#/pos">+ Новый заказ</a>`) + `
  <div class="grid g4">
    <div class="card kpi"><span>Заказов сегодня</span><b>${todayOrders.length}</b><small>выручка ${money(todayOrders.reduce((s, o) => s + o.paid_amount, 0))}</small></div>
    <div class="card kpi"><span>В работе сейчас</span><b>${active.length}</b><small>${active.filter(o => o.status === "ready").length} ждут выдачи</small></div>
    <div class="card kpi"><span>Выручка за всё время</span><b>${money(sum.kpi.revenue)}</b><small>${num(sum.kpi.orders)} выданных заказов, средний чек ${money(sum.kpi.avg_check)}</small></div>
    <div class="card kpi"><span>Клиентов в программе</span><b>${customers.length}</b><small>${stop.length ? `в стоп-листе: ${stop.length}` : "стоп-лист пуст"}</small></div>
  </div>
  <div class="grid g-main" style="margin-top:16px">
    <div class="card"><div class="card-head"><h2>Активные заказы</h2><a href="#/orders" class="small">Все заказы →</a></div>
      <div class="board">${col("new", "Новые")}${col("preparing", "Готовятся")}${col("ready", "Готовы")}</div></div>
    <div class="grid" style="align-content:start">
      <div class="card"><h2>Сегодня на смене</h2>${shifts.length ? `<table><tbody>${shifts.map(s => `<tr><td>${esc(s.employee_name)}<div class="muted small">${esc(s.position)}</div></td><td class="num">${s.start_time}–${s.end_time}</td></tr>`).join("")}</tbody></table>` : empty("Смены на сегодня не назначены. <br><a href='#/staff'>Составить график</a>")}</div>
      <div class="card"><h2>Хиты продаж</h2><div class="bars">${barRows(sum.top_items.slice(0, 5), "qty", v => v + " шт")}</div></div>
      ${stop.length ? `<div class="card"><h2>Стоп-лист</h2><div class="chips">${stop.map(m => `<span class="badge b-off">${esc(m.item_name)}</span>`).join("")}</div></div>` : ""}
    </div>
  </div>`;
  view.querySelectorAll("[data-adv]").forEach(b => b.onclick = async () => {
    const [id, st] = b.dataset.adv.split(":");
    const o = await patch(`/orders/${id}/status`, { status: st });
    toast(o.status === "completed" && o.bonus_earned ? `Заказ №${id} выдан, начислено ${o.bonus_earned} баллов` : `Заказ №${id}: ${STATUS[st].toLowerCase()}`, "ok"); pageDashboard();
  });
}

function barRows(list, key, fmt) {
  const max = Math.max(1, ...list.map(r => r[key]));
  return list.length ? list.map(r => `<div class="bar-row"><span class="name" title="${esc(r.name)}">${esc(r.name)}</span><div class="bar"><i style="width:${Math.max(3, r[key] / max * 100)}%"></i></div><b class="num">${fmt(r[key])}</b></div>`).join("") : empty("Нет данных");
}

// ───────────────────────── касса ─────────────────────────
const cart = new Map();       // menu_item_id -> qty
let posCat = "Все", posQ = "";
async function pagePOS() {
  const [menu, customers, staff] = await Promise.all([get("/menu"), get("/customers"), get("/employees?active=1")]);
  const byId = Object.fromEntries(menu.map(m => [m.id, m]));
  const cats = ["Все", ...new Set(menu.map(m => m.category))];
  for (const id of [...cart.keys()]) if (!byId[id] || !byId[id].available) cart.delete(id);
  const staffOpts = staff.map(e => `<option value="${e.id}">${esc(e.first_name)} ${esc(e.last_name)} — ${esc(e.position)}</option>`).join("");
  const custOpts = `<option value="">Гость (без карты)</option>` + customers.map(c => `<option value="${c.id}" data-b="${c.bonus_points}">${esc(c.name)} · ${esc(c.phone)}</option>`).join("");

  view.innerHTML = head("Касса", "Выберите позиции и оформите заказ") + `<div class="pos">
    <div><div class="card"><div class="row"><div class="chips grow" id="pcats">${cats.map(c => `<button class="chip ${c === posCat ? "active" : ""}" data-c="${esc(c)}">${esc(c)}</button>`).join("")}</div>
      <input id="pq" placeholder="Поиск…" value="${esc(posQ)}" style="width:200px"></div><div class="items" id="items"></div></div></div>
    <div class="card cart"><h2>Текущий заказ</h2><div id="cartLines"></div>
      <div class="field" style="margin-top:12px"><label>Сотрудник</label><select id="emp">${staffOpts}</select></div>
      <div class="field"><label>Клиент</label><select id="cust">${custOpts}</select></div>
      <div class="field" id="bonusBox" hidden><label>Списать баллы (1 балл = 1 ₽, до 50% суммы) <span id="bonusHint"></span></label>
        <div class="row"><input id="bonus" type="number" min="0" value="0" style="flex:1"><button class="btn sm" id="bonusMax" type="button">Макс.</button></div></div>
      <div class="field"><label>Оплата</label><select id="pay"><option value="card">Картой</option><option value="cash">Наличными</option></select></div>
      <div class="totals" id="totals"></div>
      <button class="btn primary" id="submit" style="width:100%;padding:12px">Оформить заказ</button></div></div>`;

  const drawItems = () => {
    const list = menu.filter(m => (posCat === "Все" || m.category === posCat) && m.item_name.toLowerCase().includes(posQ.toLowerCase()));
    $("#items").innerHTML = list.map(m => `<button class="item ${m.available ? "" : "off"}" data-id="${m.id}" ${m.available ? "" : "disabled"} title="${esc(m.description)}">
      ${cart.get(m.id) ? `<span class="qty">${cart.get(m.id)}</span>` : ""}<span class="ico">${ICON[m.category] || "🍽"}</span><b>${esc(m.item_name)}</b>
      <span class="muted small">${m.available ? esc(m.description) : "Нет в наличии"}</span><span class="price">${money(m.price)}</span></button>`).join("") || empty("Ничего не найдено");
  };
  const total = () => [...cart].reduce((s, [id, q]) => s + byId[id].price * q, 0);
  const bonusLimit = () => { const o = $("#cust").selectedOptions[0]; return o && o.dataset.b ? Math.min(+o.dataset.b, Math.floor(total() * .5)) : 0; };
  const drawCart = () => {
    $("#cartLines").innerHTML = cart.size ? [...cart].map(([id, q]) => `<div class="cart-line"><div>${esc(byId[id].item_name)}<div class="muted small">${money(byId[id].price)}</div></div>
      <div class="stepper"><button data-d="-1:${id}">−</button><b>${q}</b><button data-d="1:${id}">+</button></div><b>${money(byId[id].price * q)}</b></div>`).join("") : empty("Корзина пуста — нажмите на позицию");
    const lim = bonusLimit(), hasCust = !!$("#cust").value;
    $("#bonusBox").hidden = !hasCust; $("#bonus").max = lim; $("#bonusHint").textContent = hasCust ? `(доступно ${lim})` : "";
    if (+$("#bonus").value > lim) $("#bonus").value = lim;
    const b = hasCust ? +$("#bonus").value || 0 : 0, t = total(), paid = t - b;
    $("#totals").innerHTML = `<div><span>Сумма</span><span>${money(t)}</span></div>${b ? `<div><span>Оплачено баллами</span><span>−${money(b)}</span></div>` : ""}
      ${hasCust ? `<div class="muted small"><span>Будет начислено баллов (5%)</span><span>+${Math.floor(paid * .05)}</span></div>` : ""}<div class="big"><span>К оплате</span><span>${money(paid)}</span></div>`;
    $("#submit").disabled = !cart.size;
    drawItems();
  };
  drawCart();

  $("#pcats").onclick = e => { const c = e.target.closest("[data-c]"); if (!c) return; posCat = c.dataset.c; $("#pcats").querySelectorAll(".chip").forEach(x => x.classList.toggle("active", x === c)); drawItems(); };
  $("#pq").oninput = e => { posQ = e.target.value; drawItems(); };
  $("#items").onclick = e => { const b = e.target.closest(".item"); if (!b) return; const id = +b.dataset.id; cart.set(id, (cart.get(id) || 0) + 1); drawCart(); };
  $("#cartLines").onclick = e => { const b = e.target.closest("[data-d]"); if (!b) return; const [d, id] = b.dataset.d.split(":").map(Number); const q = (cart.get(id) || 0) + d; q > 0 ? cart.set(id, q) : cart.delete(id); drawCart(); };
  $("#cust").onchange = () => { $("#bonus").value = 0; drawCart(); };
  $("#bonus").oninput = drawCart;
  $("#bonusMax").onclick = () => { $("#bonus").value = bonusLimit(); drawCart(); };
  $("#submit").onclick = async () => {
    $("#submit").disabled = true;
    try {
      const o = await post("/orders", { employee_id: +$("#emp").value, customer_id: +$("#cust").value || null, payment_method: $("#pay").value,
        bonus_spent: +$("#bonus").value || 0, items: [...cart].map(([menu_item_id, quantity]) => ({ menu_item_id, quantity })) });
      cart.clear(); toast(`Заказ №${o.id} принят — ${money(o.paid_amount)}`, "ok"); pagePOS();
    } catch { $("#submit").disabled = false; }
  };
}

// ───────────────────────── заказы ─────────────────────────
let ordF = { status: "", from: "", to: "", q: "" };
async function pageOrders() {
  const qs = new URLSearchParams(); ["status", "from", "to"].forEach(k => ordF[k] && qs.set(k, ordF[k])); qs.set("limit", 300);
  let list = await get("/orders?" + qs);
  if (ordF.q) { const q = ordF.q.toLowerCase(); list = list.filter(o => String(o.id) === q.replace("#", "") || (o.customer_name || "гость").toLowerCase().includes(q) || o.employee_name.toLowerCase().includes(q)); }
  view.innerHTML = head("Заказы", `Найдено: ${list.length}`) + `<div class="card" style="margin-bottom:16px"><div class="row">
      <div class="chips grow">${[["", "Все"], ...Object.entries(STATUS)].map(([k, v]) => `<button class="chip ${ordF.status === k ? "active" : ""}" data-s="${k}">${v}</button>`).join("")}</div>
      <input id="fq" placeholder="№, клиент, сотрудник" value="${esc(ordF.q)}" style="width:190px"><input type="date" id="ff" value="${ordF.from}"><span class="muted">—</span><input type="date" id="ft" value="${ordF.to}">
      <button class="btn" id="freset">Сбросить</button></div></div>
    <div class="card table-wrap">${list.length ? `<table><thead><tr><th>№</th><th>Дата и время</th><th>Клиент</th><th>Сотрудник</th><th class="num">Поз.</th><th class="num">Сумма</th><th>Оплата</th><th>Статус</th><th></th></tr></thead><tbody>
      ${list.map(o => `<tr class="click" data-o="${o.id}"><td><b>#${o.id}</b></td><td>${fmtDT(o.order_datetime)}</td><td>${o.customer_name ? esc(o.customer_name) : '<span class="muted">Гость</span>'}</td><td>${esc(o.employee_name)}</td>
        <td class="num">${o.items_count}</td><td class="num"><b>${money(o.paid_amount)}</b>${o.bonus_spent ? `<div class="muted small">−${o.bonus_spent} баллов</div>` : ""}</td><td>${o.payment_method === "card" ? "Карта" : "Наличные"}</td><td>${badge(o.status)}</td>
        <td class="act">${NEXT[o.status] ? `<button class="btn sm primary" data-adv="${o.id}:${NEXT[o.status][0]}">${NEXT[o.status][1]}</button>` : ""}</td></tr>`).join("")}</tbody></table>` : empty("Заказов по этим условиям нет")}</div>`;
  view.querySelectorAll("[data-s]").forEach(b => b.onclick = () => { ordF.status = b.dataset.s; pageOrders(); });
  $("#fq").onchange = e => { ordF.q = e.target.value.trim(); pageOrders(); };
  $("#ff").onchange = e => { ordF.from = e.target.value; pageOrders(); };
  $("#ft").onchange = e => { ordF.to = e.target.value; pageOrders(); };
  $("#freset").onclick = () => { ordF = { status: "", from: "", to: "", q: "" }; pageOrders(); };
  view.querySelectorAll("[data-adv]").forEach(b => b.onclick = async e => { e.stopPropagation(); const [id, st] = b.dataset.adv.split(":"); await patch(`/orders/${id}/status`, { status: st }); pageOrders(); });
  view.querySelectorAll("tr[data-o]").forEach(r => r.onclick = () => orderModal(+r.dataset.o));
}

async function orderModal(id) {
  const o = await get("/orders/" + id);
  const m = modal({ title: `Заказ №${o.id}`, hideOk: true, body: `<div class="row" style="justify-content:space-between;margin-bottom:12px">${badge(o.status)}<span class="muted">${fmtDT(o.order_datetime)}</span></div>
    <table><thead><tr><th>Позиция</th><th class="num">Цена</th><th class="num">Кол-во</th><th class="num">Сумма</th></tr></thead><tbody>
    ${o.items.map(i => `<tr><td>${esc(i.item_name)}<div class="muted small">${esc(i.category)}</div></td><td class="num">${money(i.unit_price)}</td><td class="num">${i.quantity}</td><td class="num">${money(i.unit_price * i.quantity)}</td></tr>`).join("")}</tbody></table>
    <div class="totals"><div><span>Сумма</span><span>${money(o.total_amount)}</span></div>${o.bonus_spent ? `<div><span>Оплачено баллами</span><span>−${money(o.bonus_spent)}</span></div>` : ""}
    <div class="big"><span>Оплачено (${o.payment_method === "card" ? "карта" : "наличные"})</span><span>${money(o.paid_amount)}</span></div>${o.bonus_earned ? `<div class="small muted"><span>Начислено баллов</span><span>+${o.bonus_earned}</span></div>` : ""}</div>
    <p class="muted small">Клиент: ${o.customer_name ? esc(o.customer_name) : "гость"} · Принял: ${esc(o.employee_name)}${o.comment ? ` · ${esc(o.comment)}` : ""}</p>
    <div class="row">${NEXT[o.status] ? `<button class="btn primary" id="mAdv">${NEXT[o.status][1]}</button>` : ""}${["new", "preparing", "ready"].includes(o.status) ? `<button class="btn danger" id="mCancel">Отменить заказ</button>` : ""}</div>` });
  const act = async st => { await patch(`/orders/${id}/status`, { status: st }); m.close(); route(); };
  if ($("#mAdv", m.el)) $("#mAdv", m.el).onclick = () => act(NEXT[o.status][0]);
  if ($("#mCancel", m.el)) $("#mCancel", m.el).onclick = () => act("cancelled");
}

// ───────────────────────── меню ─────────────────────────
let menuCat = "Все", menuQ = "";
async function pageMenu() {
  const all = await get("/menu"), cats = ["Все", ...new Set(all.map(m => m.category))];
  const list = all.filter(m => (menuCat === "Все" || m.category === menuCat) && m.item_name.toLowerCase().includes(menuQ.toLowerCase()));
  view.innerHTML = head("Меню", `Позиций: ${all.length}, в стоп-листе: ${all.filter(m => !m.available).length}`, `<button class="btn primary" id="add">+ Добавить позицию</button>`) + `
    <div class="card" style="margin-bottom:16px"><div class="row"><div class="chips grow">${cats.map(c => `<button class="chip ${c === menuCat ? "active" : ""}" data-c="${esc(c)}">${esc(c)}</button>`).join("")}</div><input id="mq" placeholder="Поиск по названию" value="${esc(menuQ)}" style="width:220px"></div></div>
    <div class="card table-wrap">${list.length ? `<table><thead><tr><th>Название</th><th>Категория</th><th class="num">Цена</th><th>В продаже</th><th></th></tr></thead><tbody>
    ${list.map(m => `<tr><td><b>${esc(m.item_name)}</b><div class="muted small">${esc(m.description)}</div></td><td>${esc(m.category)}</td><td class="num"><b>${money(m.price)}</b></td>
      <td><label class="switch"><input type="checkbox" data-av="${m.id}" ${m.available ? "checked" : ""}><span></span></label></td>
      <td class="act"><button class="btn sm" data-e="${m.id}">Изменить</button> <button class="btn sm danger" data-d="${m.id}">Удалить</button></td></tr>`).join("")}</tbody></table>` : empty("Ничего не найдено")}</div>`;
  view.querySelectorAll("[data-c]").forEach(b => b.onclick = () => { menuCat = b.dataset.c; pageMenu(); });
  $("#mq").onchange = e => { menuQ = e.target.value; pageMenu(); };
  view.querySelectorAll("[data-av]").forEach(c => c.onchange = async () => { await patch(`/menu/${c.dataset.av}/availability`, { available: c.checked }); toast(c.checked ? "Позиция вернулась в продажу" : "Позиция в стоп-листе", "ok"); pageMenu(); });
  const form = (m = {}) => `<div class="fields"><div class="field full"><label>Название</label><input name="item_name" value="${esc(m.item_name)}"></div>
    <div class="field"><label>Категория</label><input name="category" list="catlist" value="${esc(m.category || "Напитки")}"><datalist id="catlist">${cats.slice(1).map(c => `<option>${esc(c)}`).join("")}</datalist></div>
    <div class="field"><label>Цена, ₽</label><input name="price" type="number" min="1" step="1" value="${m.price ?? ""}"></div>
    <div class="field full"><label>Описание</label><input name="description" value="${esc(m.description)}"></div></div>`;
  const read = el => ({ item_name: val(el, "item_name"), category: val(el, "category"), price: +val(el, "price"), description: val(el, "description") });
  $("#add").onclick = () => modal({ title: "Новая позиция меню", body: form(), onOk: async el => { await post("/menu", read(el)); toast("Позиция добавлена", "ok"); pageMenu(); } });
  view.querySelectorAll("[data-e]").forEach(b => b.onclick = () => { const m = all.find(x => x.id == b.dataset.e); modal({ title: "Изменить позицию", body: form(m), onOk: async el => { await put(`/menu/${m.id}`, { ...read(el), available: m.available }); toast("Сохранено", "ok"); pageMenu(); } }); });
  view.querySelectorAll("[data-d]").forEach(b => b.onclick = () => { const m = all.find(x => x.id == b.dataset.d); confirmBox(`Удалить «${esc(m.item_name)}» из меню? В старых заказах позиция сохранится.`, async () => { await del(`/menu/${m.id}`); pageMenu(); }); });
}

// ───────────────────────── клиенты ─────────────────────────
let custQ = "";
async function pageCustomers() {
  const list = await get("/customers" + (custQ ? "?q=" + encodeURIComponent(custQ) : ""));
  view.innerHTML = head("Клиенты", `Программа лояльности: 5% от оплаты возвращается баллами, 1 балл = 1 ₽`, `<button class="btn primary" id="add">+ Новый клиент</button>`) + `
    <div class="card" style="margin-bottom:16px"><input id="cq" placeholder="Поиск по имени или телефону" value="${esc(custQ)}" style="max-width:360px"></div>
    <div class="card table-wrap">${list.length ? `<table><thead><tr><th>Клиент</th><th>Телефон</th><th>С нами с</th><th class="num">Баллы</th><th></th></tr></thead><tbody>
    ${list.map(c => `<tr><td><b>${esc(c.name)}</b></td><td>${esc(c.phone)}</td><td>${fmtD(c.registration_date)}</td><td class="num"><b>${num(c.bonus_points)}</b></td>
      <td class="act"><button class="btn sm" data-h="${c.id}">История</button> <button class="btn sm" data-b="${c.id}">Баллы ±</button> <button class="btn sm" data-e="${c.id}">Изменить</button> <button class="btn sm danger" data-d="${c.id}">✕</button></td></tr>`).join("")}</tbody></table>` : empty("Клиентов не найдено")}</div>`;
  $("#cq").onchange = e => { custQ = e.target.value.trim(); pageCustomers(); };
  const form = (c = {}) => `<div class="field"><label>Имя</label><input name="name" value="${esc(c.name)}"></div><div class="field"><label>Телефон</label><input name="phone" placeholder="+7-900-000-00-00" value="${esc(c.phone)}"></div>`;
  $("#add").onclick = () => modal({ title: "Новый клиент", body: form(), onOk: async el => { await post("/customers", { name: val(el, "name"), phone: val(el, "phone") }); toast("Клиент добавлен", "ok"); pageCustomers(); } });
  const find = id => list.find(x => x.id == id);
  view.querySelectorAll("[data-e]").forEach(b => b.onclick = () => { const c = find(b.dataset.e); modal({ title: "Изменить клиента", body: form(c), onOk: async el => { await put(`/customers/${c.id}`, { name: val(el, "name"), phone: val(el, "phone") }); pageCustomers(); } }); });
  view.querySelectorAll("[data-d]").forEach(b => b.onclick = () => { const c = find(b.dataset.d); confirmBox(`Удалить клиента «${esc(c.name)}»? Его заказы останутся в истории.`, async () => { await del(`/customers/${c.id}`); pageCustomers(); }); });
  view.querySelectorAll("[data-b]").forEach(b => b.onclick = () => { const c = find(b.dataset.b); modal({ title: `Баллы: ${c.name}`, ok: "Применить", body: `<p class="muted">Сейчас на балансе: <b>${c.bonus_points}</b>. Положительное число — начислить, отрицательное — списать.</p>
    <div class="field"><label>Изменение</label><input name="delta" type="number" value="50"></div><div class="field"><label>Причина</label><input name="reason" value="Подарок от кофейни"></div>`,
    onOk: async el => { await post(`/customers/${c.id}/bonus`, { delta: +val(el, "delta"), reason: val(el, "reason") }); toast("Баланс обновлён", "ok"); pageCustomers(); } }); });
  view.querySelectorAll("[data-h]").forEach(b => b.onclick = async () => {
    const c = find(b.dataset.h), [orders, log] = await Promise.all([get(`/orders?customer_id=${c.id}&limit=20`), get(`/customers/${c.id}/bonus-log`)]);
    modal({ title: c.name, wide: true, hideOk: true, body: `<div class="grid g2"><div><h3>Заказы</h3>${orders.length ? `<table><tbody>${orders.map(o => `<tr><td>#${o.id}<div class="muted small">${fmtDT(o.order_datetime)}</div></td><td>${badge(o.status)}</td><td class="num">${money(o.paid_amount)}</td></tr>`).join("")}</tbody></table>` : empty("Заказов ещё не было")}</div>
      <div><h3>Движение баллов</h3>${log.length ? `<table><tbody>${log.map(l => `<tr><td>${esc(l.reason)}<div class="muted small">${fmtDT(l.created_at)}</div></td><td class="num" style="color:var(--${l.delta > 0 ? "ok" : "bad"})"><b>${l.delta > 0 ? "+" : ""}${l.delta}</b></td></tr>`).join("")}</tbody></table>` : empty("Операций пока нет")}</div></div>` });
  });
}

// ───────────────────────── сотрудники ─────────────────────────
let weekStart = (() => { const d = new Date(); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d; })();
async function pageStaff() {
  const days = [...Array(7)].map((_, i) => { const d = new Date(weekStart); d.setDate(d.getDate() + i); return d; });
  const [emps, shifts] = await Promise.all([get("/employees"), get(`/shifts?from=${isoDate(days[0])}&to=${isoDate(days[6])}`)]);
  const active = emps.filter(e => e.active);
  view.innerHTML = head("Сотрудники", `В штате: ${active.length} из ${emps.length}`, `<button class="btn primary" id="add">+ Новый сотрудник</button>`) + `
    <div class="card" style="margin-bottom:16px"><div class="card-head"><h2>График смен</h2><div class="row"><button class="btn sm" id="pw">←</button><b>${fmtD(isoDate(days[0]))} — ${fmtD(isoDate(days[6]))}</b><button class="btn sm" id="nw">→</button><button class="btn sm" id="tw">Эта неделя</button></div></div>
      <div class="table-wrap"><table class="week"><thead><tr><th>Сотрудник</th>${days.map(d => `<th>${DAYS[d.getDay()]} ${pad(d.getDate())}.${pad(d.getMonth() + 1)}</th>`).join("")}</tr></thead><tbody>
      ${active.map(e => `<tr><td><b>${esc(e.last_name)} ${esc(e.first_name)}</b></td>${days.map(d => { const iso = isoDate(d), s = shifts.filter(x => x.employee_id === e.id && x.shift_date === iso);
        return `<td>${s.map(x => `<span class="shift" data-ds="${x.id}" title="Нажмите, чтобы удалить">${x.start_time}–${x.end_time}</span>`).join("")}<span class="addcell" data-as="${e.id}:${iso}">+</span></td>`; }).join("")}</tr>`).join("")}</tbody></table></div></div>
    <div class="card table-wrap"><h2>Список сотрудников</h2><table><thead><tr><th>Сотрудник</th><th>Должность</th><th>Принят</th><th class="num">Ставка/час</th><th>Статус</th><th></th></tr></thead><tbody>
    ${emps.map(e => `<tr><td><b>${esc(e.last_name)} ${esc(e.first_name)}</b></td><td>${esc(e.position)}</td><td>${fmtD(e.hire_date)}</td><td class="num">${money(e.hourly_rate)}</td><td><span class="badge ${e.active ? "b-on" : "b-off"}">${e.active ? "Работает" : "Уволен"}</span></td>
      <td class="act"><button class="btn sm" data-e="${e.id}">Изменить</button> <button class="btn sm danger" data-d="${e.id}">✕</button></td></tr>`).join("")}</tbody></table></div>`;
  const shiftWeek = n => { weekStart = new Date(weekStart.getTime() + n * 7 * 864e5); pageStaff(); };
  $("#pw").onclick = () => shiftWeek(-1); $("#nw").onclick = () => shiftWeek(1);
  $("#tw").onclick = () => { const d = new Date(); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); weekStart = d; pageStaff(); };
  view.querySelectorAll("[data-ds]").forEach(s => s.onclick = () => confirmBox("Удалить эту смену?", async () => { await del(`/shifts/${s.dataset.ds}`); pageStaff(); }));
  view.querySelectorAll("[data-as]").forEach(a => a.onclick = () => { const [eid, date] = a.dataset.as.split(":"); const e = emps.find(x => x.id == eid);
    modal({ title: `Смена: ${e.first_name} ${e.last_name}, ${fmtD(date)}`, body: `<div class="fields"><div class="field"><label>Начало</label><input name="s" type="time" value="08:00"></div><div class="field"><label>Конец</label><input name="e" type="time" value="16:00"></div></div>`,
      onOk: async el => { await post("/shifts", { employee_id: +eid, shift_date: date, start_time: val(el, "s"), end_time: val(el, "e") }); pageStaff(); } }); });
  const form = (e = {}) => `<div class="fields"><div class="field"><label>Имя</label><input name="first_name" value="${esc(e.first_name)}"></div><div class="field"><label>Фамилия</label><input name="last_name" value="${esc(e.last_name)}"></div>
    <div class="field"><label>Должность</label><input name="position" list="pos" value="${esc(e.position)}"><datalist id="pos">${[...new Set(emps.map(x => x.position))].map(p => `<option>${esc(p)}`).join("")}</datalist></div>
    <div class="field"><label>Ставка, ₽/час</label><input name="hourly_rate" type="number" min="1" value="${e.hourly_rate ?? ""}"></div>
    <div class="field"><label>Дата найма</label><input name="hire_date" type="date" max="${today()}" value="${e.hire_date || today()}"></div>
    <div class="field"><label>Статус</label><select name="active"><option value="1" ${e.active !== 0 ? "selected" : ""}>Работает</option><option value="0" ${e.active === 0 ? "selected" : ""}>Уволен</option></select></div></div>`;
  const read = el => ({ first_name: val(el, "first_name"), last_name: val(el, "last_name"), position: val(el, "position"), hourly_rate: +val(el, "hourly_rate"), hire_date: val(el, "hire_date"), active: val(el, "active") === "1" });
  $("#add").onclick = () => modal({ title: "Новый сотрудник", body: form(), onOk: async el => { await post("/employees", read(el)); toast("Сотрудник добавлен", "ok"); pageStaff(); } });
  view.querySelectorAll("[data-e]").forEach(b => b.onclick = () => { const e = emps.find(x => x.id == b.dataset.e); modal({ title: "Изменить сотрудника", body: form(e), onOk: async el => { await put(`/employees/${e.id}`, read(el)); pageStaff(); } }); });
  view.querySelectorAll("[data-d]").forEach(b => b.onclick = () => { const e = emps.find(x => x.id == b.dataset.d); confirmBox(`Удалить сотрудника «${esc(e.first_name)} ${esc(e.last_name)}»? Если у него есть заказы, лучше перевести его в статус «Уволен».`, async () => { await del(`/employees/${e.id}`); pageStaff(); }); });
}

// ───────────────────────── отчёты ─────────────────────────
let repP = "all", repFrom = "", repTo = "";
async function pageReports() {
  const d = new Date(), back = n => { const x = new Date(); x.setDate(x.getDate() - n); return isoDate(x); };
  const range = { all: ["", ""], today: [today(), today()], week: [back(6), today()], month: [back(29), today()], custom: [repFrom, repTo] }[repP];
  const qs = new URLSearchParams(); if (range[0]) qs.set("from", range[0]); if (range[1]) qs.set("to", range[1]);
  const q = qs.toString() ? "?" + qs : "";
  const [r, labor, inactive] = await Promise.all([get("/reports/summary" + q), get("/reports/labor" + q), get("/reports/inactive-customers")]);
  const k = r.kpi, P = [["all", "Всё время"], ["today", "Сегодня"], ["week", "7 дней"], ["month", "30 дней"], ["custom", "Период"]];
  view.innerHTML = head("Отчёты", "Аналитика по выданным заказам") + `<div class="card" style="margin-bottom:16px"><div class="row"><div class="chips grow">${P.map(([i, l]) => `<button class="chip ${repP === i ? "active" : ""}" data-p="${i}">${l}</button>`).join("")}</div>
      ${repP === "custom" ? `<input type="date" id="rf" value="${repFrom}"><span class="muted">—</span><input type="date" id="rt" value="${repTo}">` : ""}</div></div>
    <div class="grid g4"><div class="card kpi"><span>Выручка</span><b>${money(k.revenue)}</b></div><div class="card kpi"><span>Заказов</span><b>${num(k.orders)}</b><small>продано ${num(k.items_sold)} шт.</small></div>
      <div class="card kpi"><span>Средний чек</span><b>${money(k.avg_check)}</b></div><div class="card kpi"><span>Заказы по карте клиента</span><b>${k.loyalty_share}%</b><small>скидка баллами: ${money(k.bonus_discount)}</small></div></div>
    ${k.orders ? `<div class="grid g2" style="margin-top:16px">
      <div class="card"><h2>Выручка по дням</h2>${columns(r.by_day.map(x => ({ l: x.day.slice(8) + "." + x.day.slice(5, 7), v: x.revenue })), money)}</div>
      <div class="card"><h2>Загрузка по часам (заказов)</h2>${columns(r.by_hour.map(x => ({ l: x.hour, v: x.orders })), num)}</div>
      <div class="card"><h2>Выручка по категориям</h2><div class="bars">${barRows(r.by_category, "revenue", money)}</div></div>
      <div class="card"><h2>Популярные позиции (шт.)</h2><div class="bars">${barRows(r.top_items, "qty", v => v + " шт")}</div></div>
      <div class="card"><h2>Выручка по сотрудникам</h2><div class="bars">${barRows(r.by_employee, "revenue", money)}</div></div>
      <div class="card"><h2>Самые активные клиенты</h2>${r.top_customers.length ? `<table><tbody>${r.top_customers.map(c => `<tr><td>${esc(c.name)}</td><td class="num">${c.orders} зак.</td><td class="num"><b>${money(c.revenue)}</b></td></tr>`).join("")}</tbody></table>` : empty("Нет данных")}</div></div>` : `<div class="card empty" style="margin-top:16px">За выбранный период выданных заказов нет. Выберите «Всё время» — в демо-данных заказы за октябрь 2024.</div>`}
    <div class="grid g2" style="margin-top:16px"><div class="card"><h2>Рабочее время и ФОТ (по сменам)</h2>${labor.length ? `<table><thead><tr><th>Сотрудник</th><th class="num">Смен</th><th class="num">Часов</th><th class="num">ФОТ</th></tr></thead><tbody>${labor.map(l => `<tr><td>${esc(l.name)}</td><td class="num">${l.shifts}</td><td class="num">${l.hours}</td><td class="num"><b>${money(l.cost)}</b></td></tr>`).join("")}</tbody></table>` : empty("Смен за период нет — составьте график на вкладке «Сотрудники»")}</div>
      <div class="card"><h2>Когда клиенты заходили в последний раз</h2><table><tbody>${inactive.slice(0, 8).map(c => `<tr><td>${esc(c.name)}<div class="muted small">${esc(c.phone)}</div></td><td>${c.last_order ? fmtD(c.last_order) : '<span class="muted">не заказывал</span>'}</td><td class="num">${c.bonus_points} б.</td></tr>`).join("")}</tbody></table></div></div>`;
  view.querySelectorAll("[data-p]").forEach(b => b.onclick = () => { repP = b.dataset.p; pageReports(); });
  if ($("#rf")) { $("#rf").onchange = e => { repFrom = e.target.value; pageReports(); }; $("#rt").onchange = e => { repTo = e.target.value; pageReports(); }; }
}
function columns(list, fmt) {
  const max = Math.max(1, ...list.map(x => x.v));
  return `<div class="columns">${list.map(x => `<div class="c" title="${esc(x.l)}: ${esc(fmt(x.v))}"><b>${x.v ? (fmt === money ? Math.round(x.v) : x.v) : ""}</b><i style="height:${x.v / max * 100}%"></i><span>${esc(x.l)}</span></div>`).join("")}</div>`;
}

// ───────────────────────── старт ─────────────────────────
pollHealth(); setInterval(pollHealth, 15000);
route();
