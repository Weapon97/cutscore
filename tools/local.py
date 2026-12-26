"""Serve the static gallery on loopback; only explicit saves touch the shared folder."""
from threading import Lock
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "web/dist"
sys.path.insert(0, str(ROOT / "skills/jianying-otio/scripts"))
from fields import boolean, fields, require
from otio import decode
from score import matching_files, resolve, shared_folder


class Gallery(SimpleHTTPRequestHandler):
    save_lock = Lock()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def reply(self, code, text):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        host = "127.0.0.1:" + str(self.server.server_port)
        if (self.headers.get("Host") != host or self.headers.get("Origin") != "http://" + host
                or self.path != "/api/scores" or self.headers.get_content_type() != "application/json"):
            return self.reply(403, "请从本地版页面保存")
        with self.save_lock:
            self.save_score()

    def save_score(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            require(0 < size <= 1024**2, "剪谱", "请提交 1 MiB 以内的 JSON")
            data = fields(decode(self.rfile.read(size)), "请求", "score replace", "score replace")
            score = data["score"]
            resolve(score)
            replace = boolean(data["replace"], "replace")
            name = score["name"]
            root = shared_folder()
            matches = matching_files(root, name)
            require(len(matches) <= 1, name, "共享目录中存在多个同名文件，请先重命名")
            if matches and not replace:
                return self.reply(409, f"共享目录中已有「{name}」，确认替换？")
            target = matches[0][0] if matches else root / f"{uuid4()}.cutscore.json"
            payload = json.dumps(score, ensure_ascii=False, indent=2) + "\n"
            with NamedTemporaryFile(dir=root, delete=False) as f:
                temp = Path(f.name)
            try:
                temp.write_text(payload, encoding="utf-8")
                temp.replace(target)
            finally:
                temp.unlink(missing_ok=True)
            self.reply(200, f"已写入共享目录：{name}")
        except (OSError, ValueError) as exc:
            self.reply(400, str(exc))


if __name__ == "__main__":
    try:
        require((STATIC / "index.html").is_file(), STATIC, "请先在 web 中运行 npm run build")
        print("共享目录：", shared_folder())
        with ThreadingHTTPServer(("127.0.0.1", 4178), Gallery) as server:
            print(f"http://127.0.0.1:{server.server_port}/?local", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
