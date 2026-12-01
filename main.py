"""Serve the PhotoMeta interface exclusively over the IPv4 loopback address."""

import argparse
import json
import subprocess
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from core.metadata import InvalidPhoto, MAX_BYTES, extract_metadata
from core.recognition import RecognitionUnavailable, recognize_photo

UI = Path(__file__).resolve().parent / "ui"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class PhotoServer(ThreadingHTTPServer):
    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(8)
        return connection, address

    @property
    def authority(self):
        return f"127.0.0.1:{self.server_port}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # File names can contain personal information.
        pass

    def _respond(self, status, body, media_type):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src data:; object-src 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, value):
        self._respond(status, json.dumps(value, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _validate_host(self):
        if self.headers.get("Host") != self.server.authority:
            self._json(403, {"error": "Откройте локальный адрес из терминала."})
            return False
        return True

    def do_GET(self):
        if not self._validate_host():
            return
        asset = ASSETS.get(urlsplit(self.path).path)
        if asset is None:
            self._json(404, {"error": "Страница не найдена."})
            return
        name, media_type = asset
        self._respond(200, (UI / name).read_bytes(), media_type)

    def do_POST(self):
        if not self._validate_host():
            return
        request = urlsplit(self.path)
        if request.path not in ("/api/metadata", "/api/recognize", "/api/palette"):
            self._json(404, {"error": "Команда не найдена."})
            return
        if (
            self.headers.get("Origin") != f"http://{self.server.authority}"
            or self.headers.get("X-PhotoMeta") != "1"
        ):
            self._json(403, {"error": "Запрос отклонён."})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if length < 0 or self.headers.get("Transfer-Encoding") is not None:
            self._json(400, {"error": "Некорректная длина запроса."})
            return
        if request.path == "/api/palette" and length != 96 * 96 * 3:
            self._json(400, {"error": "Нужен образец RGB размером 96 × 96."})
            return
        if length > MAX_BYTES:
            self._json(413, {"error": "Размер файла превышает 24 МиБ."})
            return
        name = parse_qs(request.query).get("name", ["фотография"])[0]
        name = name.replace("\\", "/").split("/")[-1]
        name = "".join(char for char in name if char.isprintable())[:255] or "фотография"
        try:
            data = self.rfile.read(length)
            if len(data) != length:
                raise InvalidPhoto("Файл получен не полностью.")
            if request.path == "/api/palette":
                try:
                    module = UI.parent / "java" / "PhotoPalette.java"
                    process = subprocess.run(["java", str(module)], input=data,
                                             capture_output=True, check=True, timeout=15)
                    result = {"colors": process.stdout.decode("ascii").splitlines()}
                except (OSError, subprocess.SubprocessError):
                    self._json(503, {"error": "Не удалось запустить палитру. Проверьте OpenJDK 11+ командой java --version и наличие java/PhotoPalette.java."})
                    return
            elif request.path == "/api/recognize":
                result = recognize_photo(data)
            else:
                result = extract_metadata(data, name)
        except InvalidPhoto as exc:
            self._json(422, {"error": str(exc)})
            return
        except RecognitionUnavailable as exc:
            self._json(503, {"error": str(exc)})
            return
        except TimeoutError:
            self._json(408, {"error": "Истекло время передачи файла."})
            return
        self._json(200, result)


def main():
    parser = argparse.ArgumentParser(description="Локальный просмотр свойств фотографий")
    parser.add_argument("--port", type=int, default=0, help="порт (0 — выбрать свободный)")
    parser.add_argument("--no-browser", action="store_true", help="не открывать браузер автоматически")
    options = parser.parse_args()
    with PhotoServer(("127.0.0.1", options.port), Handler) as server:
        address = f"http://{server.authority}"
        print(f"PhotoMeta: {address} (Ctrl+C — остановить)", flush=True)
        if not options.no_browser:
            webbrowser.open(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
