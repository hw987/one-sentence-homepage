"""一句话个人主页 v3 — 静态服务 + Nebius Token Factory 生成接口。

用法：NEBIUS_API_KEY=... python app.py
端口：读环境变量 PORT，默认 8000（Uppcoder 内部即 8000）。
API key 只从环境变量读取，绝不写进代码或仓库；未配置时 /api/generate
返回 503，前端自动回退到本地词库，页面照常可用。
"""
import json
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

INDEX = Path(__file__).with_name("index.html")
API_KEY = os.environ.get("NEBIUS_API_KEY", "").strip()
MODEL = os.environ.get(
    "NEBIUS_MODEL", "meta-llama/Meta-Llama-3.1-8B-Instruct-fast"
).strip()
BASE_URL = os.environ.get(
    "NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1"
).rstrip("/")

# 简单限流：每 IP 每分钟最多 10 次生成，防止公开链接被刷爆额度。
_hits = defaultdict(deque)


def _rate_limited(ip):
    now = time.time()
    q = _hits[ip]
    while q and q[0] < now - 60:
        q.popleft()
    if len(q) >= 10:
        return True
    q.append(now)
    return False


def _clean(value, limit):
    return str(value or "").strip()[:limit]


def generate_line(name, profession, city, skills):
    """调用 Token Factory（OpenAI 兼容）生成一句话，返回 (line, usage)。"""
    facts = [f"名字：{name}", f"职业：{profession}"]
    if city:
        facts.append(f"城市：{city}")
    if skills:
        facts.append(f"技能：{skills}")
    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你为个人主页写一句话介绍。只输出这一句话本身，不要解释、"
                    "不要引号。语言跟随职业的语言（中文职业用中文，英文职业用英文）。"
                    "具体、有画面感、像真人写的，避免空话套话，长度不超过 40 个汉字"
                    "或 18 个英文单词。"
                ),
            },
            {"role": "user", "content": "；".join(facts)},
        ],
        "temperature": 0.8,
        "max_tokens": 80,
    }
    req = urllib.request.Request(
        BASE_URL + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    line = data["choices"][0]["message"]["content"].strip().strip('"“”')
    line = line.splitlines()[0].strip()[:90]
    usage = data.get("usage") or {}
    return line, usage


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            body, ctype = INDEX.read_bytes(), "text/html; charset=utf-8"
        elif path == "/healthz":
            body, ctype = b"ok", "text/plain; charset=utf-8"
        else:
            self._send(404, b"", "text/plain")
            return
        self._send(200, body, ctype)

    def do_HEAD(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html", "/healthz"):
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/generate":
            self._send_json(404, {"error": "not found"})
            return
        if not API_KEY:
            self._send_json(503, {"error": "ai not configured"})
            return
        if _rate_limited(self.client_address[0]):
            self._send_json(429, {"error": "rate limited"})
            return
        try:
            length = min(int(self.headers.get("Content-Length") or 0), 4096)
            req = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "bad request"})
            return
        profession = _clean(req.get("profession"), 24)
        if not profession:
            self._send_json(400, {"error": "profession required"})
            return
        started = time.time()
        try:
            line, usage = generate_line(
                _clean(req.get("name"), 24), profession,
                _clean(req.get("city"), 20), _clean(req.get("skills"), 60),
            )
        except (urllib.error.URLError, KeyError, IndexError, ValueError):
            self._send_json(502, {"error": "upstream failed"})
            return
        if not line:
            self._send_json(502, {"error": "empty result"})
            return
        self._send_json(200, {
            "line": line,
            "model": MODEL,
            "latency_ms": round((time.time() - started) * 1000),
            "tokens": usage.get("total_tokens"),
        })

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
