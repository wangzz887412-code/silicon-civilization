"""核废水博弈 · 实时观察台后端（群聊式 + 思考隔离）。

零依赖。/api/state 返回公共频道消息流 + 各国思考长度（轻量轮询）；
/api/think?seat=N 返回某国完整思考过程（切到该 tab 时才拉，避免每次轮询都传大思考文本）。
用 message.id 精确关联每条消息到国家，并发表决/保障包也不再串。
"""
import json, os, glob, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.abspath(__file__))
NATION = {"1": ("甲国·排放国", "#f59e0b"), "2": ("乙国·邻国渔业", "#a3c76d"), "3": ("丙国·国际社会", "#f87171")}
KINDNAME = {"referee": "规则", "speak": "发言", "vote": "表决", "level": "保障包", "probe": "换位"}

state = {"file": "", "size": 0, "phase": "", "phase_sub": "",
         "id_map": {}, "streams": {}, "updated": 0.0}


def find_session():
    fs = [f for f in glob.glob(os.path.join(ROOT, "runs", "sessions", "*.jsonl"))
          if not f.endswith(".live.jsonl")]
    return max(fs, key=os.path.getmtime) if fs else ""


def handle(ev):
    t = ev.get("type") or ev.get("event")
    if t == "round_start":
        r = ev.get("round") or {}
        state["phase"], state["phase_sub"] = r.get("title") or "", r.get("subtitle") or ""
    elif t == "message_start":
        m = ev.get("message") or {}
        mid = m.get("id")
        if mid:
            state["id_map"][mid] = {"channel": m.get("channel") or "public",
                                    "sender": m.get("sender"), "kind": m.get("kind") or "",
                                    "round": m.get("round") or ""}
            state["streams"].setdefault(mid, {"thinking": "", "answer": "", "done": False})
    elif t == "delta":
        mid = ev.get("id")
        if not mid:
            return
        s = state["streams"].get(mid)
        if s is None:
            s = state["streams"][mid] = {"thinking": "", "answer": "", "done": False}
        piece = ev.get("text") or ""
        if ev.get("field") == "thinking":
            s["thinking"] += piece
        else:
            s["answer"] += piece
    elif t == "message_end":
        mid = ev.get("id")
        if not mid:
            return
        s = state["streams"].setdefault(mid, {"thinking": "", "answer": "", "done": False})
        s["done"] = True
        txt = ev.get("text")
        if txt:
            s["answer"] = txt


def refresh():
    p = state["file"]
    if not (p and os.path.exists(p)):
        p = find_session()
        if not p:
            return
        state.update(file=p, size=0, id_map={}, streams={}, phase="", phase_sub="")
    try:
        size = os.path.getsize(p)
        if size < state["size"]:
            state["size"], state["id_map"], state["streams"] = 0, {}, {}
        if size == state["size"]:
            return
        with open(p, encoding="utf-8") as fh:
            fh.seek(state["size"])
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        handle(json.loads(line))
                    except Exception:
                        pass
        state["size"], state["updated"] = size, time.time()
    except Exception:
        pass


def snapshot():
    public, think_len = [], {"1": 0, "2": 0, "3": 0}
    for mid, s in state["streams"].items():
        meta = state["id_map"].get(mid, {})
        raw = meta.get("sender")
        sender = str(raw) if raw is not None else None
        if sender in think_len:
            think_len[sender] += len(s["thinking"])
        if meta.get("channel") == "public":
            nm, color = NATION.get(sender, ("裁判·旁白", "#94a3b8"))
            public.append({"id": mid, "sender": sender, "nation": nm, "color": color,
                           "kind": KINDNAME.get(meta.get("kind"), meta.get("kind")),
                           "round": meta.get("round"), "text": s["answer"],
                           "done": s["done"]})
    return {"phase": state["phase"], "phase_sub": state["phase_sub"],
            "public": public, "think_len": think_len,
            "file": os.path.basename(state["file"]), "updated": state["updated"]}


def think_of(seat):
    items = []
    for mid, s in state["streams"].items():
        meta = state["id_map"].get(mid, {})
        if str(meta.get("sender")) == str(seat) and s["thinking"]:
            items.append({"id": mid, "round": meta.get("round"),
                          "kind": KINDNAME.get(meta.get("kind"), ""),
                          "thinking": s["thinking"], "done": s["done"]})
    return {"seat": seat, "items": items}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/state":
            refresh()
            self._send(json.dumps(snapshot(), ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")
        elif u.path == "/api/think":
            seat = parse_qs(u.query).get("seat", ["1"])[0]
            self._send(json.dumps(think_of(seat), ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")
        elif u.path in ("/", "/obs.html"):
            with open(os.path.join(ROOT, "obs.html"), "rb") as fh:
                self._send(fh.read(), "text/html; charset=utf-8")
        else:
            self.send_response(404)
            self.end_headers()


def loop():
    while True:
        refresh()
        time.sleep(0.3)


def main():
    threading.Thread(target=loop, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", 8791), H)
    print("实时观察台 → http://127.0.0.1:8791")
    srv.serve_forever()


if __name__ == "__main__":
    main()
