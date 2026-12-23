"""YueRoute 本地 HTTP 服务。不读写用户历史，默认只绑定回环地址。"""
import argparse
import json
import threading
import webbrowser
from urllib.parse import urlsplit, parse_qs
from demo import frame, player
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from linker import load_model, interpret
from router import ROOT, NAMES, STOPS, LINES, plan

WEB = ROOT / "web"
MODEL = load_model()
PAGES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/app.js": ("app.js", "text/javascript")}


def ask(body):
    if not isinstance(body, dict):
        raise ValueError("请输入问句")
    query, penalty = body.get("query"), body.get("penalty", 3)
    closed = body.get("closed") or None
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 128:
        raise ValueError("问句长度应在 1 到 128 个字符之间。")
    if type(penalty) is not int or penalty not in (0, 3, 8):
        raise ValueError("换接权重应为 0、3 或 8")
    if closed is not None and (not isinstance(closed, str) or closed not in NAMES):
        raise ValueError("确认要模拟关闭的站名")
    d = interpret(query, MODEL)
    if not d["accepted"]:
        return dict(status="clarify", link=d)
    route = plan(d["from"]["name"], d["to"]["name"], penalty, closed)
    return dict(status="ok" if route else "blocked", link=d, route=route)


class Handler(BaseHTTPRequestHandler):
    def send(self, code, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in PAGES:
            file, mime = PAGES[path]
            self.send(200, (WEB/file).read_bytes(), mime)
        elif path == "/demo":
            self.send(200, player().encode("utf8"), "text/html")
        elif path == "/api/demo":
            try:
                t = float(parse_qs(urlsplit(self.path).query).get("time", [0])[0])
                if not 0 <= t <= 49:
                    raise ValueError()
                self.send(200, frame(ask, t).encode("utf8"), "image/svg+xml")
            except ValueError:
                self.send(400, {"error":"请输入 0 到 49 之间的秒数"})
        elif path == "/api/stations":
            self.send(200, dict(names=NAMES, stations=STOPS, lines=LINES))
        elif path == "/api/results":
            records = {}
            for key in ("summary", "validation"):
                file = ROOT/"results"/(key+".json")
                if not file.exists():
                    return self.send(404, {"error":"请先运行 experiment.py 和 validate.py"})
                records[key] = json.loads(file.read_text(encoding="utf8"))
            self.send(200, records)
        elif path == "/favicon.ico":
            self.send(204, b"")
        else:
            self.send(404, {"error":"页面不存在"})

    def do_POST(self):
        if self.path != "/api/ask":
            return self.send(404, {"error":"接口不存在"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 4096:
                raise ValueError("请求长度无效")
            self.send(200, ask(json.loads(self.rfile.read(size).decode("utf8"))))
        except (ValueError, UnicodeError) as err:
            self.send(400, {"error":str(err)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="YueRoute 粤语问路")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--open", action="store_true", help="启动后打开浏览器")
    options = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", options.port), Handler) as server:
        url = "http://127.0.0.1:%d/" % server.server_port
        print("YueRoute", url, "· Ctrl+C 退出", flush=True)
        if options.open:
            threading.Timer(0.3, webbrowser.open, args=(url,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
