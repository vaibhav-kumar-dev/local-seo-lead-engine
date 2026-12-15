// Streetlevel lead engine dashboard. No framework: plain modules and template strings.
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const TRADE = { plumber: "Plumber", roofer: "Roofer", hvac: "HVAC", dentist: "Dentist", electrician: "Electrician", landscaper: "Landscaper", "auto repair": "Auto repair", "pest control": "Pest control" };
const GAP = {
  gbp_category: "Wrong category", gbp_hours: "No hours", gbp_photos: "Few photos", gbp_reviews: "Few reviews",
  gbp_rating: "Low rating", gbp_replies: "Unanswered reviews", gbp_posts: "No recent posts", gbp_description: "No description",
  gbp_services: "No services", site_ssl: "No HTTPS", site_title: "Weak page title", site_meta: "No meta description",
  site_h1: "No H1", site_schema: "No schema", site_nap: "Phone mismatch", site_speed: "Slow on mobile", site_call: "No tap-to-call",
};
const LANES = [
  ["audited", "Audited", "Checked today, no email written"],
  ["pending", "Waiting for OK", "Drafts that need your approval"],
  ["sent", "Sent", "Approved and delivered"],
  ["replied", "Replied", "Replies sorted by intent"],
  ["client", "Clients", "Paying monthly through Stripe"],
];

const STATIC = location.hostname.endsWith("github.io") || location.protocol === "file:" || new URLSearchParams(location.search).has("static");

/* ---------------- data layer ---------------- */
function staticApi() {
  let db;
  const load = async () => (db ??= await (await fetch("data.json")).json());
  const board = () => {
    const cols = Object.fromEntries(LANES.map(([k]) => [k, []]));
    for (const p of Object.values(db.prospects)) if (cols[p.status]) cols[p.status].push(p);
    for (const v of Object.values(cols)) v.sort((a, b) => b.rank.opportunity - a.rank.opportunity);
    return cols;
  };
  return {
    board: async () => (await load(), board()),
    prospect: async (id) => (await load(), db.prospects[id]),
    approvals: async () => (await load(), db.approvals),
    run: async () => (await load(), db.run),
    clients: async () => (await load(), db.clients),
    n8n: async () => (await load(), db.n8n),
    async decide(id, status) {
      const d = db.approvals.find((a) => a.id === id);
      d.status = status;
      if (status === "approved") d.approved_at = new Date().toISOString();
      if (db.prospects[d.prospect_id].draft) db.prospects[d.prospect_id].draft = d;
      return d;
    },
    async edit(id, subject, body) {
      const d = db.approvals.find((a) => a.id === id);
      Object.assign(d, { subject, body, edited: true });
      return d;
    },
    async newRun() { return null; },
  };
}

function liveApi() {
  const j = async (url, opt) => {
    const r = await fetch(url, opt);
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
    return r.json();
  };
  return {
    board: () => j("/api/board"),
    prospect: (id) => j(`/api/prospects/${id}`),
    approvals: async () => {
      const pending = await j("/api/approvals");
      return pending;
    },
    run: () => j("/api/runs/latest"),
    clients: () => j("/api/clients"),
    n8n: () => j("n8n/lead-engine.workflow.json"),
    decide: (id, status) => j(`/api/approvals/${id}/${status === "approved" ? "approve" : "skip"}`, { method: "POST" }),
    edit: (id, subject, body) => j(`/api/approvals/${id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ subject, body }) }),
    newRun: () => j("/api/runs", { method: "POST" }),
  };
}

const api = STATIC ? staticApi() : liveApi();
const app = $("#app");
const layer = $("#layer");
let approvalsCache = null;
let selected = null;

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (t.hidden = true), 3800);
}

/* ---------------- small pieces ---------------- */
function healthBar(health) {
  const on = Math.round(health / 10);
  const cls = health >= 70 ? "" : health >= 50 ? "mid" : "low";
  return `<div class="health" title="Health ${health} of 100"><div class="bar ${cls}">${Array.from({ length: 10 }, (_, i) => `<i class="${i < on ? "on" : ""}"></i>`).join("")}</div><b>${health}/100</b></div>`;
}

function ticket(p) {
  const extra = p.reply
    ? `<div class="reply"><b>${esc(p.reply.label)}</b>${esc(p.reply.snippet)}</div>`
    : p.billing
      ? `<div class="paid"><span>${esc(p.billing.plan)}, $${p.billing.monthly}/mo</span><span class="ok">Stripe active</span></div>`
      : p.blocked
        ? `<div class="blocked">${esc(p.blocked)}</div>`
        : "";
  const approved = p.draft && p.draft.status === "approved" ? `<div class="blocked" style="color:var(--pass)">Approved, queued to send</div>` : "";
  return `<button class="ticket ${p.rank.tier}" data-open="${p.id}">
    <h3>${esc(p.name)}</h3>
    <div class="where">${esc(TRADE[p.trade])} in ${esc(p.city)}, ${esc(p.state)}</div>
    ${healthBar(p.rank.health)}
    <div class="gaps">${(p.gaps || []).slice(0, 3).map((g) => `<span class="gap">${esc(GAP[g] || g)}</span>`).join("")}</div>
    ${extra}${approved}
  </button>`;
}

function meter(counts) {
  const items = [
    [counts.found, "listings found"], [counts.kept, "kept after checks"], [counts.verified, "emails verified"],
    [counts.audited, "audited"], [counts.drafts, "drafts to approve"],
  ];
  return `<div class="meter">${items.map(([n, l]) => `<div><b>${n}</b><span>${l}</span></div>`).join("")}</div>`;
}

function spark(values, color) {
  const w = 160, h = 44, max = Math.max(...values), min = Math.min(...values);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * w},${h - 4 - ((v - min) / (max - min || 1)) * (h - 10)}`).join(" ");
  const last = pts.split(" ").pop().split(",");
  return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${last[0]}" cy="${last[1]}" r="3.5" fill="${color}"/></svg>`;
}

/* ---------------- views ---------------- */
async function viewBoard() {
  const [cols, run] = await Promise.all([api.board(), api.run()]);
  const enriched = {};
  for (const [k, list] of Object.entries(cols)) {
    enriched[k] = await Promise.all(list.map(async (c) => ({ ...c, draft: (await api.prospect(c.id)).draft })));
  }
  app.innerHTML = `
    <div class="view-head">
      <div><h1>Today's prospects</h1><p>Local service businesses found this morning, audited on their Google profile and website, and sorted by how much there is to fix. Click a ticket for the full audit.</p></div>
      ${meter(run.counts)}
    </div>
    <div class="board">${LANES.map(([key, title, note]) => `
      <section class="lane" aria-label="${title}">
        <div class="sign"><h2>${title}</h2><span class="count">${enriched[key].length}</span></div>
        <p class="lane-note">${note}</p>
        ${enriched[key].map(ticket).join("")}
      </section>`).join("")}
    </div>`;
}

async function openDrawer(id) {
  const p = await api.prospect(id);
  const f = p.findings;
  const row = (x) => `<div class="check"><span class="mark ${x.passed ? "pass" : "fail"}" aria-label="${x.passed ? "Pass" : "Fail"}">${x.passed ? "✓" : "✕"}</span><span class="label">${esc(x.label)}</span><span class="pts">${x.passed ? x.weight : 0}/${x.weight}</span><span class="evidence">${esc(x.evidence)}</span>${x.passed ? "" : `<span class="fix">Fix: ${esc(x.fix)}</span>`}</div>`;
  const maxRev = Math.max(p.gbp.reviews, ...p.competitors.map((c) => c.reviews));
  const comp = [{ name: p.name, rating: p.gbp.rating, reviews: p.gbp.reviews, you: true }, ...p.competitors];
  let outreach = "";
  if (p.draft) {
    outreach = `<p><b>${esc(p.draft.subject)}</b></p><p style="white-space:pre-wrap;font-size:14px;color:#39414a">${esc(p.draft.body.split("\n").slice(0, 7).join("\n"))}…</p><a class="btn primary" href="#approvals" data-pick="${p.draft.id}">Review in approvals</a>`;
  } else if (p.reply) {
    outreach = `<div class="reply"><b>${esc(p.reply.label)}</b>${esc(p.reply.snippet)}</div>`;
  } else if (p.billing) {
    outreach = `<p>Client on <b>${esc(p.billing.plan)}</b>, $${p.billing.monthly} a month, billed through ${esc(p.billing.provider)}.</p>`;
  } else if (p.blocked) {
    outreach = `<p>No email written: ${esc(p.blocked)}.</p>`;
  } else {
    outreach = `<p>Contacted before. No new email.</p>`;
  }
  layer.innerHTML = `<div class="scrim" data-close></div>
  <aside class="drawer" role="dialog" aria-modal="true" aria-label="Audit for ${esc(p.name)}">
    <header><h2>${esc(p.name)}</h2><button class="close" data-close aria-label="Close">✕</button>
      <div class="facts"><span>${esc(TRADE[p.trade])} in ${esc(p.city)}, ${esc(p.state)}</span><span>${esc(p.phone)}</span><span>${esc(p.website.replace("https://", ""))}</span><span>Owner: ${esc(p.owner.first_name || "unknown")} (${esc(p.owner.email_status || "no email")})</span></div>
    </header>
    <div class="scorebox"><div class="big">${p.rank.health}<small> /100</small></div>
      <div class="split"><div><b>${p.rank.gbp}/50</b>Google profile</div><div><b>${p.rank.site}/50</b>Website</div></div>
      <span class="tier ${p.rank.tier}">${p.rank.tier === "hot" ? "Hot lead" : p.rank.tier === "warm" ? "Warm lead" : "Low gap"}</span></div>
    <div class="section"><h3>Google Business Profile</h3>${f.filter((x) => x.area === "gbp").map(row).join("")}</div>
    <div class="section"><h3>Website</h3>${f.filter((x) => x.area === "site").map(row).join("")}</div>
    <div class="section"><h3>Map-pack leaders nearby</h3>
      <table class="comp"><thead><tr><th>Business</th><th>Rating</th><th>Reviews</th><th style="width:34%"></th></tr></thead><tbody>
      ${comp.map((c) => `<tr class="${c.you ? "you" : ""}"><td>${esc(c.name)}</td><td>${c.rating}</td><td>${c.reviews}</td><td><div class="revbar ${c.you ? "you" : ""}" style="width:${Math.max(4, (c.reviews / maxRev) * 100)}%"></div></td></tr>`).join("")}
      </tbody></table></div>
    <div class="section"><h3>Outreach</h3>${outreach}</div>
  </aside>`;
  $(".drawer .close").focus();
}

function markEvidence(body, prospect) {
  const nums = new Map();
  for (const f of prospect.findings) for (const n of f.evidence.match(/\d+(?:\.\d+)?/g) || []) if (!nums.has(n)) nums.set(n, f.evidence);
  return esc(body).replace(/\d+(?:\.\d+)?/g, (n, at, all) => {
    const listNo = (at === 0 || all[at - 1] === "\n") && all[at + n.length] === ".";
    return nums.has(n) && !listNo ? `<mark class="num" title="From the audit: ${esc(nums.get(n))}">${n}</mark>` : n;
  });
}

function sendNote(prospect) {
  const now = new Date();
  const local = (now.getUTCHours() + prospect.tz_offset + 24) % 24;
  const city = prospect.city;
  if (local >= 8 && local < 18) return `Sends in the next 15-minute run (it's ${((local + 11) % 12) + 1}${local < 12 ? "am" : "pm"} in ${city}).`;
  return `Queued for 8am in ${city}, inside their business hours.`;
}

async function viewApprovals() {
  approvalsCache = await api.approvals();
  if (!selected || !approvalsCache.find((d) => d.id === selected)) selected = approvalsCache[0]?.id;
  const d = approvalsCache.find((x) => x.id === selected);
  const p = d ? await api.prospect(d.prospect_id) : null;
  const left = approvalsCache.filter((x) => x.status === "pending").length;
  $("#badge").textContent = left;
  app.innerHTML = `
    <div class="view-head"><div><h1>Approvals</h1><p>Every email is written from the audit and waits here. You approve, edit or skip each one. Numbers highlighted in yellow come straight from the audit.</p></div></div>
    <div class="approvals">
      <div class="queue" role="listbox" aria-label="Drafts">${approvalsCache.map((x) => `
        <button role="option" aria-selected="${x.id === selected}" data-pick="${x.id}">
          <span class="state ${x.status}">${x.status === "pending" ? "" : x.status === "approved" ? "Approved" : "Skipped"}</span>
          <span class="n">${esc(x.subject.split(", ").slice(1).join(", ") || x.subject)}</span>
          <span class="s">To ${esc(x.subject.split(",")[0])}</span>
        </button>`).join("")}
      </div>
      ${d ? letter(d, p) : "<p>No drafts waiting.</p>"}
    </div>
    <div class="rules"><span class="rule">Nothing sends without your OK</span><span class="rule">40 emails a day at most</span><span class="rule">Only 8am to 6pm their time</span><span class="rule">Opt-out line in every email</span><span class="rule">Numbers checked against the audit</span></div>`;
}

function letter(d, p, editing = false) {
  const stamp = d.status === "approved" ? `<div class="stamp ${d.fresh ? "fresh" : ""}">APPROVED</div>` : d.status === "skipped" ? `<div class="stamp skipped">SKIPPED</div>` : "";
  return `<article class="letter" data-draft="${d.id}">
    ${stamp}
    <div class="meta"><span>To</span><b>${esc(p.owner.first_name)} &lt;${esc(p.owner.email)}&gt;</b>
      <span>Subject</span>${editing ? `<input id="subj" value="${esc(d.subject)}">` : `<b>${esc(d.subject)}</b>`}</div>
    ${editing ? `<textarea id="body" aria-label="Email body">${esc(d.body)}</textarea>` : `<pre>${markEvidence(d.body, p)}</pre>`}
    <div class="actions">
      ${d.status === "pending" && !editing ? `<button class="btn primary" data-act="approved">Approve and queue</button><button class="btn" data-act="edit">Edit</button><button class="btn link" data-act="skipped">Skip</button>` : ""}
      ${editing ? `<button class="btn primary" data-act="save">Save changes</button><button class="btn link" data-act="cancel">Cancel</button>` : ""}
      ${d.status === "approved" ? `<span class="sendnote">${esc(sendNote(p))}</span>` : ""}
      ${d.edited ? `<span class="pts">Edited by you</span>` : ""}
    </div>
  </article>`;
}

async function viewClients() {
  const list = await api.clients();
  app.innerHTML = `
    <div class="view-head"><div><h1>Client reports</h1><p>Sent on the 1st of each month. Numbers come from the Google Business Profile and Search Console APIs (made up here).</p></div>
    <button class="btn" onclick="print()">Print reports</button></div>
    <div class="clients">${list.map((c) => {
      const last = (a) => a[a.length - 1];
      const tiles = [["calls", "Calls from Google", "#237a4b"], ["directions", "Direction requests", "#1f56c4"], ["site_clicks", "Website clicks", "#c98510"]];
      return `<article class="report">
        <h2>${esc(c.name)}</h2><div class="where" style="color:var(--muted)">${esc(TRADE[c.trade])} in ${esc(c.city)}, ${esc(c.state)}. December report</div>
        <p class="head">${esc(c.headline)}</p>
        <div class="spark">${tiles.map(([k, label, color]) => `<div><b>${last(c[k])}</b><span>${label}</span>${spark(c[k], color)}</div>`).join("")}</div>
        <div class="ranks">${Object.entries(c.map_pack).map(([q, r]) => `<div><span>"${esc(q)}"</span><span>Map position ${r[0]} → <span class="move">${last(r)}</span></span></div>`).join("")}</div>
        <ul class="done">${c.done.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
        <div class="bill"><span>${esc(c.billing.plan)}, $${c.billing.monthly}/mo</span><span class="ok" style="color:var(--pass);font-weight:600">Stripe subscription active</span></div>
      </article>`;
    }).join("")}</div>`;
}

function flowSvg(wf) {
  const xs = wf.nodes.map((n) => n.position[0]), ys = wf.nodes.map((n) => n.position[1]);
  const minX = Math.min(...xs), minY = Math.min(...ys);
  const W = 160, H = 52, sx = 0.78, sy = 0.62, pad = 10;
  const pos = Object.fromEntries(wf.nodes.map((n) => [n.name, [(n.position[0] - minX) * sx + pad, (n.position[1] - minY) * sy + pad]]));
  const width = Math.max(...Object.values(pos).map((p) => p[0])) + W + pad;
  const height = Math.max(...Object.values(pos).map((p) => p[1])) + H + pad;
  const wrap = (t) => { const w = t.split(" "); const a = []; let l = ""; for (const x of w) { if ((l + " " + x).trim().length > 20) { a.push(l.trim()); l = x; } else l += " " + x; } a.push(l.trim()); return a.slice(0, 2); };
  const edges = [];
  for (const [from, c] of Object.entries(wf.connections)) for (const out of c.main) for (const e of out) {
    const [x1, y1] = pos[from], [x2, y2] = pos[e.node];
    edges.push(`<path d="M${x1 + W},${y1 + H / 2} C${x1 + W + 20},${y1 + H / 2} ${x2 - 20},${y2 + H / 2} ${x2},${y2 + H / 2}" fill="none" stroke="#8b95a1" stroke-width="1.6"/>`);
  }
  const boxes = wf.nodes.map((n) => {
    const [x, y] = pos[n.name];
    const trig = n.type.includes("Trigger");
    const lines = wrap(n.name);
    return `<g><rect x="${x}" y="${y}" width="${W}" height="${H}" rx="8" fill="${trig ? "#17663a" : "#fff"}" stroke="${trig ? "#17663a" : "#c3cad2"}"/>${lines.map((t, i) => `<text x="${x + W / 2}" y="${y + H / 2 + (i - (lines.length - 1) / 2) * 14 + 4}" text-anchor="middle" font-size="12" font-family="Plex, sans-serif" fill="${trig ? "#fff" : "#1d2126"}">${esc(t)}</text>`).join("")}</g>`;
  });
  return `<svg class="flow" viewBox="0 0 ${width} ${height}" role="img" aria-label="n8n workflow">${edges.join("")}${boxes.join("")}</svg>`;
}

async function viewLog() {
  const [run, wf] = await Promise.all([api.run(), api.n8n()]);
  const when = new Date(run.started_at);
  app.innerHTML = `
    <div class="view-head"><div><h1>Run log</h1><p>Started ${when.toUTCString().replace(" GMT", " UTC")} by the n8n schedule. Slow sites are retried with backoff; anything that still fails raises an alert.</p></div>${meter(run.counts)}</div>
    <div class="card wide"><h3>n8n workflow</h3>${flowSvg(wf)}<p style="font-size:13px;color:var(--muted);margin:10px 0 0">Green boxes are schedules. Import the JSON into n8n, then set LEAD_ENGINE_URL and OWNER_EMAIL. <a href="n8n/lead-engine.workflow.json" download>Download workflow</a></p></div>
    <div class="log">
      <div class="steps">${run.events.map((e) => `<div class="ev ${e.level}"><span class="step">${esc(e.step)}</span><span><span class="lvl">${esc(e.level)}</span>${esc(e.message)}</span></div>`).join("")}</div>
      <div class="side">
        <div class="card costs"><h3>API use this run</h3>
          <div><span>Google Places lookups</span><b>${run.api_calls.places}</b></div>
          <div><span>Website fetches (with retries)</span><b>${run.api_calls.site_fetch}</b></div>
          <div><span>AI drafts</span><b>${run.api_calls.ai_drafts} <span style="font-weight:400;color:var(--muted)">(template mode)</span></b></div>
        </div>
        <div class="card"><h3>Safety rules in code</h3><ul class="done" style="margin:0">
          <li>Drafts need your approval before n8n can send them</li><li>No more than 40 emails a day</li><li>Only 8am to 6pm in the prospect's time zone</li><li>Risky or invalid emails, chains and opt-outs are skipped</li><li>AI drafts that quote numbers the audit never saw are thrown away</li></ul></div>
      </div>
    </div>`;
}

/* ---------------- routing and events ---------------- */
const VIEWS = { board: viewBoard, approvals: viewApprovals, clients: viewClients, log: viewLog };

async function route() {
  const view = (location.hash.slice(1) || "board").split("/")[0];
  const fn = VIEWS[view] || viewBoard;
  document.querySelectorAll("nav a").forEach((a) => a.setAttribute("aria-current", a.dataset.view === view ? "page" : "false"));
  layer.innerHTML = "";
  await fn();
  if (!approvalsCache) approvalsCache = await api.approvals();
  $("#badge").textContent = approvalsCache.filter((x) => x.status === "pending").length;
}

document.addEventListener("click", async (e) => {
  const open = e.target.closest("[data-open]");
  if (open) return openDrawer(open.dataset.open);
  if (e.target.closest("[data-close]")) { layer.innerHTML = ""; return; }
  const pick = e.target.closest("[data-pick]");
  if (pick) {
    selected = pick.dataset.pick;
    if (location.hash !== "#approvals") return; // the link will route there
    e.preventDefault();
    return viewApprovals();
  }
  const act = e.target.closest("[data-act]");
  if (act) {
    const card = act.closest("[data-draft]");
    const id = card.dataset.draft;
    const d = approvalsCache.find((x) => x.id === id);
    const p = await api.prospect(d.prospect_id);
    if (act.dataset.act === "edit") { card.outerHTML = letter(d, p, true); $("#body").focus(); return; }
    if (act.dataset.act === "cancel") return viewApprovals();
    if (act.dataset.act === "save") {
      const subject = $("#subj").value.trim(), body = $("#body").value;
      const allowed = new Set(p.findings.flatMap((f) => [...(f.evidence + " " + f.fix).matchAll(/\d+(?:\.\d+)?/g)].map((m) => m[0])).concat(["1", "2", "3"], (p.phone.match(/\d+/g) || [])));
      const bad = (body.match(/\d+(?:\.\d+)?/g) || []).filter((n) => !allowed.has(n));
      if (bad.length) return toast(`Not saved: ${bad.join(", ")} isn't in the audit. Only quote numbers the audit found.`);
      await api.edit(id, subject, body);
      toast("Saved. The draft still waits for your approval.");
      return viewApprovals();
    }
    const updated = await api.decide(id, act.dataset.act);
    Object.assign(d, updated, { fresh: true });
    await viewApprovals();
    d.fresh = false;
    toast(act.dataset.act === "approved" ? "Approved. n8n sends it in the next send window." : "Skipped. This business won't be emailed.");
  }
});

document.addEventListener("keydown", (e) => { if (e.key === "Escape") layer.innerHTML = ""; });
$("#run").addEventListener("click", async () => {
  if (STATIC) return toast("In the live app this calls POST /api/runs. n8n runs it every weekday at 6am.");
  await api.newRun();
  approvalsCache = null;
  toast("Pipeline finished. Board updated.");
  route();
});
window.addEventListener("hashchange", route);
route();
