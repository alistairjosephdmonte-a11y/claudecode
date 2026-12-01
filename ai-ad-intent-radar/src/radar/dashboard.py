"""Static, self-contained lead dashboard (one HTML file, no server, works offline).

Status changes are made with the CLI (`python main.py status <id> <status>`); the page shows
the exact command for each lead so it can be copied.
"""
from __future__ import annotations

import json
from html import escape

from . import config
from .db import Database
from .models import utcnow
from .reporting import local

TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Intent Radar</title>
<style>
:root{--bg:#fbfaf7;--fg:#1c1b19;--muted:#5c5a55;--line:#d9d5cc;--card:#fff;--hot:#a4161a;--high:#9a4a00;--ok:#1d5e3a;--nurture:#3a4f7a;--focus:#1a56db}
@media (prefers-color-scheme:dark){:root{--bg:#161513;--fg:#f2efe9;--muted:#b4afa6;--line:#3a3833;--card:#1f1e1b;--hot:#ff8a8a;--high:#ffb366;--ok:#7fd4a2;--nurture:#9fb6ea;--focus:#8ab4ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
header,main{max-width:1200px;margin:0 auto;padding:16px}h1{font-size:1.4rem;margin:0 0 4px}.meta{color:var(--muted);margin:0}
.skip{position:absolute;left:-9999px}.skip:focus{left:16px;top:8px;background:var(--card);padding:8px;z-index:9}
nav[role=tablist]{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
button,select,input{font:inherit;color:var(--fg);background:var(--card);border:1px solid var(--line);border-radius:6px;padding:6px 10px}
button[aria-selected=true]{background:var(--fg);color:var(--bg);border-color:var(--fg)}
:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
fieldset{border:1px solid var(--line);border-radius:8px;display:flex;flex-wrap:wrap;gap:10px;padding:10px}
legend{padding:0 4px;color:var(--muted)}label{display:flex;flex-direction:column;font-size:.85rem;color:var(--muted)}
.count{margin:10px 0;color:var(--muted)}
.lead{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:10px 0}
.lead h3{margin:0 0 4px;font-size:1rem}.lead a{color:inherit}.tags{display:flex;flex-wrap:wrap;gap:6px;font-size:.8rem;margin:6px 0}
.tag{border:1px solid var(--line);border-radius:99px;padding:1px 8px}
.p-HOT{color:var(--hot);border-color:currentColor;font-weight:700}.p-HIGH{color:var(--high);border-color:currentColor;font-weight:700}
.p-QUALIFIED{color:var(--ok);border-color:currentColor}.p-NURTURE{color:var(--nurture);border-color:currentColor}
details summary{cursor:pointer;color:var(--muted)}pre{white-space:pre-wrap;background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:8px}
code{font-size:.85rem}.empty{padding:24px;text-align:center;color:var(--muted)}
</style>
</head>
<body>
<a class="skip" href="#results">Skip to results</a>
<header>
<h1>AI Advertising Buyer Intent Radar</h1>
<p class="meta">Updated __UPDATED__ · __TOTAL__ stored leads · scores are rules-based (see config/scoring.yaml)</p>
</header>
<main>
<nav role="tablist" aria-label="Views" id="tabs"></nav>
<fieldset><legend>Filters</legend>
<label>Platform<select id="f-platform"><option value="">All</option></select></label>
<label>Geography<select id="f-country"><option value="">All</option></select></label>
<label>Industry<select id="f-industry"><option value="">All</option></select></label>
<label>Status<select id="f-status"><option value="">All</option></select></label>
<label>Recency<select id="f-recency"><option value="">All</option></select></label>
<label>Contact<select id="f-contact"><option value="">All</option></select></label>
<label>Min score<input id="f-score" type="number" min="0" max="100" value="0" inputmode="numeric"></label>
<label>Budget<select id="f-budget"><option value="">Any</option><option value="yes">Disclosed</option><option value="no">Undisclosed</option></select></label>
<label>Search<input id="f-q" type="search" placeholder="requirement, title…"></label>
<button id="export" type="button">Export CSV</button>
</fieldset>
<p class="count" id="count" role="status" aria-live="polite"></p>
<section id="results" tabindex="-1" aria-label="Leads"></section>
</main>
<script>
const LEADS = __DATA__;
const VIEWS = [
 ["today","Today's opportunities",l=>l.age_disc<24&&l.active],
 ["hot","Hot leads",l=>l.priority==="HOT"&&l.active],
 ["agency","Agency partnerships",l=>l.agency&&l.active],
 ["brand","Direct brand opportunities",l=>!l.agency&&l.active&&l.score>=50],
 ["budget","Leads with budgets",l=>!!l.budget_text&&l.active],
 ["queue","Approval queue",l=>l.status==="Awaiting approval"],
 ["conv","Active conversations",l=>["Contacted","Replied","Meeting booked","Negotiation"].includes(l.status)],
 ["proposal","Proposals sent",l=>l.status==="Proposal sent"],
 ["won","Won",l=>l.status==="Won"],["lost","Lost",l=>l.status==="Lost"],
 ["archive","Archived / excluded",l=>["Archived","Excluded","Rejected"].includes(l.status)],
 ["all","All",l=>true]];
let view="today";
const $=id=>document.getElementById(id);
const tabs=$("tabs");
VIEWS.forEach(([id,label],i)=>{const b=document.createElement("button");b.type="button";b.role="tab";b.id="tab-"+id;
 b.textContent=label;b.setAttribute("aria-selected",id===view);b.tabIndex=id===view?0:-1;b.onclick=()=>select(id);
 b.onkeydown=e=>{const k=e.key;if(k!=="ArrowRight"&&k!=="ArrowLeft")return;const n=(i+(k==="ArrowRight"?1:-1)+VIEWS.length)%VIEWS.length;select(VIEWS[n][0]);$("tab-"+VIEWS[n][0]).focus();};
 tabs.appendChild(b);});
function select(id){view=id;tabs.querySelectorAll("button").forEach(b=>{const on=b.id==="tab-"+id;b.setAttribute("aria-selected",on);b.tabIndex=on?0:-1;});render();}
const FIELDS={platform:"platform",country:"country",industry:"industry",status:"status",recency:"recency_class",contact:"contact_status"};
for(const [f,key] of Object.entries(FIELDS)){const vals=[...new Set(LEADS.map(l=>l[key]||"unknown"))].sort();
 vals.forEach(v=>{const o=document.createElement("option");o.value=v;o.textContent=v;$("f-"+f).appendChild(o);});}
document.querySelectorAll("fieldset select, fieldset input").forEach(el=>el.addEventListener("input",render));
function filtered(){const vf=VIEWS.find(v=>v[0]===view)[2];const q=$("f-q").value.toLowerCase();const min=+$("f-score").value||0;
 return LEADS.filter(l=>vf(l)&&l.score>=min&&Object.entries(FIELDS).every(([f,k])=>!$("f-"+f).value||(l[k]||"unknown")===$("f-"+f).value)
  &&(!$("f-budget").value||($("f-budget").value==="yes")===!!l.budget_text)
  &&(!q||(l.title+" "+(l.summary||"")+" "+(l.excerpt||"")).toLowerCase().includes(q)));}
function esc(s){return String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));}
function render(){const rows=filtered();$("count").textContent=rows.length+" lead"+(rows.length===1?"":"s")+" shown";
 $("results").innerHTML=rows.length?rows.map(l=>`<article class="lead" aria-labelledby="h-${l.lead_id}">
 <h3 id="h-${l.lead_id}"><a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.title)}</a></h3>
 <div class="tags"><span class="tag p-${esc(l.priority.split(" ")[0])}">${l.score} · ${esc(l.priority)}</span>
 <span class="tag">${esc(l.status)}</span><span class="tag">${esc(l.recency_class)} · ${Math.round(l.post_age_hours)}h old</span>
 <span class="tag">${esc(l.platform)} · ${esc(l.source)}</span>${l.business_name?`<span class="tag">${esc(l.business_name)}</span>`:""}
 ${l.budget_text?`<span class="tag">Budget ${esc(l.budget_text)}</span>`:""}${l.country?`<span class="tag">${esc(l.country)}</span>`:""}</div>
 <p>${esc(l.summary)}${l.exclusion_reason?` <strong>Excluded:</strong> ${esc(l.exclusion_reason)}`:""}</p>
 <details><summary>Details, outreach and status commands</summary>
 <p><strong>Excerpt:</strong> ${esc(l.excerpt)}</p><p><strong>Contact:</strong> ${esc(l.outreach_channel)} (${esc(l.contact_status)})</p>
 <p><strong>Portfolio:</strong> ${esc(l.portfolio_match)}</p><p><strong>Found by:</strong> <code>${esc(l.query)}</code></p>
 ${l.outreach_draft?`<pre>${esc(l.outreach_draft)}</pre>`:""}
 <p><code>python main.py approve ${l.lead_id}</code> · <code>python main.py status ${l.lead_id} "Contacted"</code></p></details>
 </article>`).join(""):'<p class="empty">No leads match. Nothing is invented to fill this view.</p>';}
$("export").onclick=()=>{const rows=filtered();const cols=["lead_id","priority","score","status","platform","source","title","url","published_at","business_name","country","industry","summary","budget_text","deadline","outreach_channel","contact_status"];
 const csv=[cols.join(",")].concat(rows.map(r=>cols.map(c=>'"'+String(r[c]??"").replace(/"/g,'""')+'"').join(","))).join("\n");
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));a.download="radar-leads.csv";a.click();};
render();
</script>
</body>
</html>"""


def build(db: Database) -> str:
    now = utcnow()
    rows = []
    for lead in db.all_leads():
        d = json.loads(lead.model_dump_json())
        d["status"] = lead.status.value
        d["age_disc"] = (now - lead.discovered_at).total_seconds() / 3600
        d["active"] = lead.status.value not in ("Excluded", "Archived", "Rejected", "Lost")
        d["agency"] = lead.engagement == "recurring" and "agency" in f"{lead.title} {lead.excerpt}".lower()
        d.pop("score_breakdown", None)
        rows.append(d)
    data = json.dumps(rows).replace("</", "<\\/")
    html = (TEMPLATE.replace("__DATA__", data).replace("__UPDATED__", escape(local(now)))
            .replace("__TOTAL__", str(len(rows))))
    out = config.ROOT / "dashboard" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return str(out)
