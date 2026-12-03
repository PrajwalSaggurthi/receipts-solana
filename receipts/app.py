"""Small FastAPI app: one HTML page (server-rendered, no JS) plus a JSON endpoint."""
from __future__ import annotations

import html
import json

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from .http import Http
from .validate import InvalidInput
from .report import Report, build_report

app = FastAPI(title="Receipts")

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Receipts</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#111;background:#fff}}
input[type=text]{{width:100%;max-width:36rem;padding:.5rem;font-size:1rem}}button{{padding:.5rem 1rem;font-size:1rem}}
.pass{{color:#0a5c0a}}.warn{{color:#7a4b00}}.fail{{color:#a00}}.unknown{{color:#555}}
details{{margin:.25rem 0}}pre{{white-space:pre-wrap;word-break:break-all;background:#f3f3f3;padding:.5rem}}
code{{background:#f3f3f3;padding:0 .2rem}}:focus-visible{{outline:3px solid #06c}}</style></head><body>
<main><h1>Receipts</h1><p>Solana token due diligence where every number has a receipt.</p>
<form method="get" action="/"><label for="q">Solana mint address or CoinGecko coin id</label><br>
<input id="q" name="q" type="text" value="{q}" required autocomplete="off">
<button type="submit">Check token</button></form>
<div aria-live="polite">{body}</div></main></body></html>"""


def _e(x) -> str:
    return html.escape(str(x))


def render(rep: Report) -> str:
    ev = {e.key: e for e in rep.evidence}
    o = [f"<h2>{_e(rep.mint or rep.query)}</h2>",
         f"<p><strong>Score: {_e(rep.score if rep.score is not None else 'n/a')}/100</strong> ({_e(rep.assessed)} checks assessed)</p>",
         f"<p>{_e(rep.narrative)} <small>(narrative: {_e(rep.narrative_source)})</small></p>",
         "<h3>Checks</h3><ul>"]
    for c in rep.checks:
        o.append(f'<li><strong class="{_e(c.status)}">{_e(c.status.upper())}</strong> {_e(c.title)}: '
                 f"{_e(c.detail)}")
        for k in c.evidence_keys:
            e = ev.get(k)
            if e is None:
                o.append(f"<div>Receipt <code>{_e(k)}</code>: not available</div>")
                continue
            o.append(f"<details><summary>Receipt <code>{_e(k)}</code> = {_e(e.value)} {_e(e.unit)}</summary>"
                     f"<p>Source: {_e(e.source)}<br>Endpoint: <code>{_e(e.endpoint)}</code><br>"
                     f"Params: <code>{_e(json.dumps(e.params))}</code><br>Fetched: {_e(e.fetched_at)}</p>"
                     f"<pre>{_e(e.raw_excerpt)}</pre></details>")
        o.append("</li>")
    o.append("</ul>")
    return "".join(o)


@app.get("/", response_class=HTMLResponse)
def index(q: str = Query("", max_length=100)) -> HTMLResponse:
    q = q.strip()
    body = ""
    if q:
        try:
            body = render(build_report(q, Http()))
        except InvalidInput as e:
            return HTMLResponse(PAGE.format(q=_e(q), body=f'<p role="alert" class="fail">{_e(e)}</p>'),
                                status_code=400)
        except ValueError as e:
            body = f'<p role="alert" class="fail">{_e(e)}</p>'
    return HTMLResponse(PAGE.format(q=_e(q), body=body))


@app.get("/api/report")
def api_report(q: str = Query(..., max_length=100)) -> dict:
    try:
        return build_report(q.strip(), Http()).to_dict()
    except InvalidInput as e:
        raise HTTPException(400, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
