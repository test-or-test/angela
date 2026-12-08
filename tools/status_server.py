# -*- coding: utf-8 -*-
"""Локальная статус-страница Анжелы.

http://127.0.0.1:8099 — read-only: мозг, бот, мост, игра, настроение,
последняя мысль, shadow. Ничего не меняет и не отдаёт наружу.
"""
from __future__ import annotations

import json
import socket
import subprocess
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    from modules.no_window import install as _install_no_window
    _install_no_window()
except Exception:
    pass


ROOT = Path(__file__).resolve().parent.parent
PORT = 8099
START = time.time()
AVATAR = ROOT / "creative" / "refs" / "angela" / "Angela_orig.png"

HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Анжела — статус</title>
<style>
body{margin:0;background:#0d0d10;color:#e8e4dc;font:15px/1.5 system-ui,Segoe UI,Arial;display:flex;justify-content:center}
.wrap{width:min(720px,94vw);padding:26px 0 40px}
.hero{display:flex;gap:18px;align-items:center;margin-bottom:18px}
.avatar{width:104px;height:104px;border-radius:22px;object-fit:cover;border:1px solid #3a2a33;box-shadow:0 0 0 4px #ff3b5c14}
h1{font-size:22px;margin:0 0 3px;color:#ff3b5c;letter-spacing:.6px}
.sub{color:#77737d;font-size:13px}
.label{color:#f3d7df;font-size:17px;font-weight:650;margin-top:3px}
.card{background:#15151a;border:1px solid #262630;border-radius:14px;padding:15px 18px;margin-bottom:12px}
.row{display:flex;justify-content:space-between;gap:16px;padding:6px 0;border-bottom:1px solid #202028}
.row:last-child{border:0}
.k{color:#9a95a3}.v{text-align:right;font-weight:600}
.on{color:#4ade80}.off{color:#f87171}.warn{color:#fbbf24}
.muted{color:#6f6a78;font-size:13px}
pre{white-space:pre-wrap;word-break:break-word;margin:8px 0 0;color:#cfc9d8;font:13px/1.5 ui-monospace,Consolas,monospace}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:7px;vertical-align:1px}
table{width:100%;border-collapse:collapse;font:13px/1.5 ui-monospace,Consolas,monospace}
th{color:#77737d;font-weight:500;text-align:right;padding:4px 0;border-bottom:1px solid #262630}
th:first-child,td:first-child{text-align:left}
td{padding:5px 0;border-bottom:1px solid #1d1d24}
td:last-child,th:last-child{text-align:right}
.bar{height:5px;border-radius:3px;background:#ff3b5c;min-width:2px;display:inline-block;vertical-align:middle;margin-right:8px;opacity:.75}
.pos{color:#4ade80}.neg{color:#f87171}.zero{color:#77737d}
.drift{color:#cfc9d8;font-size:13px;margin-top:4px}
details{margin-top:2px}
summary{cursor:pointer;color:#9a95a3;font-size:13px;list-style:none;user-select:none}
summary::-webkit-details-marker{display:none}
summary::before{content:'▸ ';color:#ff3b5c}
details[open] summary::before{content:'▾ '}
.axes{display:grid;grid-template-columns:1fr 92px 78px;gap:0;margin-top:8px;font:13px/1.5 ui-monospace,Consolas,monospace}
.axes .h{color:#77737d;font-weight:500;text-align:center;padding:4px 0;border-bottom:1px solid #262630}
.axes .h:first-child{text-align:left}
.ax{display:contents}
.ax .name{color:#9a95a3;padding:6px 0;border-bottom:1px solid #1d1d24;display:flex;align-items:center;gap:8px}
.ax .track{display:inline-block;width:96px;height:5px;background:#262630;border-radius:3px;overflow:hidden;flex:0 0 auto}
.ax .fill{display:block;height:100%;background:linear-gradient(90deg,#ff3b5c,#ff7a8f);border-radius:3px}
.ax .num{text-align:center;padding:6px 0;border-bottom:1px solid #1d1d24;font-variant-numeric:tabular-nums}
.ax .delta{text-align:center;padding:6px 0;border-bottom:1px solid #1d1d24;font-variant-numeric:tabular-nums}
</style></head><body><div class="wrap">
<div class="hero">
  <img class="avatar" src="/avatar" alt="Анжела" onerror="this.style.display='none'">
  <div>
    <h1>АНЖЕЛА // STATUS</h1>
    <div class="sub">локально · обновление каждые 5 секунд</div>
    <div class="label" id="mood_label">—</div>
  </div>
</div>
<div class="card" id="core"></div>
<div class="card" id="mood"></div>
<div class="card" id="drift"></div>
<div class="card" id="thought"></div>
<div class="sub" id="ts"></div>
</div>
<script>
const esc=s=>String(s??'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const row=(k,v,cls='')=>`<div class="row"><span class="k">${k}</span><span class="v ${cls}">${v}</span></div>`;
const dot=on=>`<span class="dot" style="background:${on?'#4ade80':'#f87171'}"></span>`;
const sign=n=>n>0?'+'+n:(n<0?String(n):'0');
const cls=n=>n>0?'pos':(n<0?'neg':'zero');
function render(d){
  document.getElementById('mood_label').textContent = d.mood_ru || '—';
  document.getElementById('core').innerHTML =
    row('Мозг ('+(d.brain_port||'—')+')', dot(d.brain)+ (d.brain?'в сети':'нет'), d.brain?'on':'off')+
    row('Бот', dot(d.bot)+ (d.bot?'работает':'нет'), d.bot?'on':'off')+
    row('Мост Telegram', dot(d.bridge)+ (d.bridge?'подключён':'нет'), d.bridge?'on':'off')+
    row('Игра', dot(d.game)+ (d.game?'запущена':'выключена'), d.game?'warn':'off')+
    row('Shadow', esc(d.shadow)+' событий')+
    row('Uptime страницы', esc(d.uptime));
  const axes = d.axes || {};
  const daily = d.daily || {};
  let html = '<details open><summary>Оси настроения</summary><div class="axes">'+
    '<div class="h">ось</div><div class="h">сейчас</div><div class="h">за день</div>';
  for (const [k,v] of Object.entries(axes)) {
    const delta = (daily[k] ?? 0);
    const w = Math.max(2, Math.min(100, Number(v)||0));
    html += `<div class="ax"><div class="name"><span class="track"><span class="fill" style="width:${w}%"></span></span>${k}</div>`+
            `<div class="num">${sign(v)}</div><div class="delta ${cls(delta)}">${sign(delta)}</div></div>`;
  }
  html += '</div></details>';
  document.getElementById('mood').innerHTML = html;
  document.getElementById('drift').innerHTML =
    `<div class="k">Последний дрейф</div><div class="drift">${esc(d.drift||'—')}</div>`+
    row('Игра / сессия', esc(d.game_session))+
    row('Близость', esc(d.intimacy));
  document.getElementById('thought').innerHTML =
    `<div class="k">Последняя мысль</div><pre>${esc(d.thought||'—')}</pre>`;
  document.getElementById('ts').textContent = 'обновлено ' + d.at;
}
async function tick(){
  try{ const r=await fetch('/api/status',{cache:'no-store'}); render(await r.json()); }
  catch(e){ document.getElementById('ts').textContent='нет связи со статус-сервером'; }
}
tick(); setInterval(tick,5000);
</script></body></html>"""


def _http_ok(url: str, timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return 200 <= r.status < 300
    except Exception:
        return False


def _brain_port() -> int | None:
    for p in (8080, 8088):
        if _http_ok(f"http://127.0.0.1:{p}/v1/models"):
            return p
    return None


def _tcp_ok(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.7):
            return True
    except Exception:
        return False


def _proc_running(name: str) -> bool:
    try:
        import psutil
        for p in psutil.process_iter(["name"]):
            if (p.info.get("name") or "").lower() == name.lower():
                return True
        return False
    except Exception:
        pass
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", f"IMAGENAME eq {name}"],
            encoding="cp866", errors="replace", timeout=3,
            creationflags=0x08000000,
        )
        return name.lower() in out.lower()
    except Exception:
        return False


def _bot_running() -> bool:
    try:
        import psutil
        for p in psutil.process_iter(["cmdline"]):
            cmd = " ".join(p.info.get("cmdline") or [])
            if "telegram.main" in cmd:
                return True
    except Exception:
        pass
    return False


def _mood_ru(a: dict, intimacy: float) -> str:
    v = float(a.get("valence", 0))
    ar = float(a.get("arousal", 0))
    d = float(a.get("dominance", 0))
    c = float(a.get("curiosity", 0))
    if v >= 25 and ar >= 50:
        base = "возбуждённая, весёлая"
    elif v >= 25:
        base = "тёплая, спокойная"
    elif v <= -20 and ar >= 50:
        base = "на взводе"
    elif v <= -20:
        base = "подавленная"
    elif ar >= 60:
        base = "дёрганая"
    else:
        base = "ровная"
    if c >= 55:
        base += ", любопытная"
    if d >= 55:
        base += ", уверенная"
    elif d <= 15:
        base += ", мягкая"
    if intimacy >= 70:
        base += ", близкая"
    return base


def _mood_data() -> dict:
    try:
        d = json.loads((ROOT / "angela_mood.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    cube = d.get("emotion") or {}
    keys = ("valence", "arousal", "dominance", "curiosity", "intimacy")
    axes = {k: round(float(cube.get(k, 0) or 0), 1) for k in keys}
    daily = ((d.get("global_daily_changes") or {}).get("axes") or {})
    daily = {k: round(float(v or 0), 1) for k, v in daily.items() if k in keys}
    drift = ""
    try:
        w = (d.get("mood_wind") or {}).get("history") or []
        if w:
            last = w[-1]
            bits = [str(last.get("description") or last.get("type") or "ветер")]
            for k in ("valence_delta", "arousal_delta", "dominance_delta"):
                val = last.get(k)
                if val:
                    bits.append(f"{k.split('_')[0]} {val:+}")
            drift = ", ".join(bits)
    except Exception:
        pass
    if not drift:
        try:
            h = d.get("mood_history") or []
            if h:
                last = h[-1]
                drift = f"{last.get('reason','')} {float(last.get('change',0)):+}"
        except Exception:
            pass
    return {
        "axes": axes,
        "daily": daily,
        "mood_ru": _mood_ru(axes, axes.get("intimacy", 0)),
        "drift": drift or "—",
        "intimacy": f"{axes.get('intimacy', 0):.0f}/100",
    }


def _is_service_thought(text: str) -> bool:
    low = (text or "").lower()
    return ("intimacy=" in low or "контекст переписки учтён" in low
            or "решила показать создателю" in low)


def _last_thought() -> str:
    for rel in ("telegram/inner_thoughts/thoughts.json", "telegram/thoughts.json"):
        try:
            d = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            thoughts = d.get("thoughts") or []
            for t in reversed(thoughts):
                text = str(t.get("text") or t)
                if not _is_service_thought(text):
                    return text[:500]
        except Exception:
            continue
    return ""


def _last_thought_visibility() -> str:
    for rel in ("telegram/inner_thoughts/thoughts.json", "telegram/thoughts.json"):
        try:
            d = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            for t in reversed(d.get("thoughts") or []):
                text = str(t.get("text") or t)
                if not _is_service_thought(text):
                    return str(t.get("visibility") or "private").lower()
        except Exception:
            continue
    return ""


def _last_thought_at() -> str:
    for rel in ("telegram/inner_thoughts/thoughts.json", "telegram/thoughts.json"):
        try:
            d = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            thoughts = d.get("thoughts") or []
            for t in reversed(thoughts):
                text = str(t.get("text") or t)
                if not _is_service_thought(text):
                    return str(t.get("timestamp") or "")[:19].replace("T", " ")
        except Exception:
            continue
    return ""


def _shadow_count() -> int:
    try:
        with open(ROOT / "logs" / "state_shadow.jsonl", encoding="utf-8") as f:
            return sum(1 for _ in f)
    except Exception:
        return 0


def _uptime() -> str:
    sec = int(time.time() - START)
    h, m = divmod(sec // 60, 60)
    return f"{h} ч {m} мин"


def status() -> dict:
    game = _proc_running("fallout2-ce.exe")
    mood = _mood_data()
    activity = {}
    try:
        from modules.activity_state import current as _activity
        activity = _activity()
    except Exception:
        pass
    _bp = _brain_port()
    return {
        "brain": _bp is not None,
        "brain_port": _bp,
        "bot": _bot_running(),
        "bridge": _tcp_ok(8765),
        "game": game,
        "game_session": "идёт" if game else "нет",
        "shadow": _shadow_count(),
        "uptime": _uptime(),
        "thought": _last_thought(),
        "thought_at": _last_thought_at(),
        "thought_visibility": _last_thought_visibility(),
        "at": time.strftime("%H:%M:%S"),
        "activity": activity,
        **mood,
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/status"):
            body = json.dumps(status(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/avatar"):
            try:
                body = AVATAR.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "max-age=3600")
                self.end_headers()
                self.wfile.write(body)
            except Exception:
                self.send_response(404)
                self.end_headers()
            return
        body = HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"status: http://127.0.0.1:{PORT}")
    srv.serve_forever()
