import http.server
import socketserver
import json
import socket
import os
import time
import threading
import webbrowser

PORT = 8080
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

state_lock = threading.Lock()
app_state = {
    "isGrand": False,
    "isDrawing": False,
    "isCompleted": False,
    "currentPrizeNum": 100,
    "prizeTitle": "Hadiah No. 100",
    "prizeCategory": "Hadiah",
    "lastWinner": None,
    "totalWinners": 0,
    "prizeSystemActive": True,
    "updatedAt": 0
}
trigger_counter = 0
last_vip_ping = 0.0


def get_local_ip():
    """Cari alamat IP LAN tempatan bagi membolehkan telefon VIP menyambung melalui Wi-Fi/Hotspot."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass

    try:
        hostname = socket.gethostname()
        for ip in socket.gethostbyname_ex(hostname)[2]:
            if not ip.startswith("127."):
                return ip
    except Exception:
        pass

    return "127.0.0.1"


class LuckyDrawHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Senyapkan log HTTP biasa supaya paparan konsol kekal kemas
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, filename, content_type):
        filepath = os.path.join(BASE_DIR, filename)
        if not os.path.isfile(filepath):
            self.send_error(404, "Fail tidak dijumpai")
            return
        with open(filepath, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global last_vip_ping
        path = self.path.split("?")[0]
        query = self.path.split("?")[1] if "?" in self.path else ""

        if path in ("/", "/index.html"):
            self._send_file("index.html", "text/html; charset=utf-8")
        elif path in ("/vip", "/vip.html"):
            self._send_file("vip.html", "text/html; charset=utf-8")
        elif path == "/api/info":
            ip = get_local_ip()
            with state_lock:
                vip_connected = (time.time() - last_vip_ping) < 5.0
            self._send_json({
                "ip": ip,
                "port": PORT,
                "vipUrl": f"http://{ip}:{PORT}/vip",
                "vipConnected": vip_connected
            })
        elif path == "/api/state":
            with state_lock:
                if "role=vip" in query:
                    last_vip_ping = time.time()
                vip_connected = (time.time() - last_vip_ping) < 5.0
                data = dict(app_state)
                data["vipConnected"] = vip_connected
            self._send_json(data)
        elif path == "/api/poll-trigger":
            with state_lock:
                vip_connected = (time.time() - last_vip_ping) < 5.0
                data = {
                    "triggerId": trigger_counter,
                    "vipConnected": vip_connected
                }
            self._send_json(data)
        else:
            self.send_error(404, "Tidak dijumpai")

    def do_POST(self):
        global trigger_counter, last_vip_ping
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            payload = {}

        if path == "/api/state":
            with state_lock:
                for key in (
                    "isGrand", "isDrawing", "isCompleted", "currentPrizeNum",
                    "prizeTitle", "prizeCategory", "lastWinner", "totalWinners",
                    "prizeSystemActive"
                ):
                    if key in payload:
                        app_state[key] = payload[key]
                app_state["updatedAt"] = time.time()
            self._send_json({"ok": True})

        elif path == "/api/vip-draw":
            force_test = bool(payload.get("forceTest", False))
            with state_lock:
                last_vip_ping = time.time()
                if app_state.get("isCompleted"):
                    self._send_json({"ok": False, "reason": "Cabutan telah selesai sepenuhnya."}, 409)
                    return
                if app_state.get("isDrawing"):
                    self._send_json({"ok": False, "reason": "Cabutan sedang berjalan."}, 409)
                    return
                if not app_state.get("isGrand") and not force_test:
                    self._send_json({"ok": False, "reason": "Butang VIP hanya aktif untuk Top 10 (Hadiah Utama)."}, 403)
                    return
                trigger_counter += 1
                tid = trigger_counter
            self._send_json({"ok": True, "triggerId": tid})
        else:
            self.send_error(404, "Tidak dijumpai")


class ReusableThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ip = get_local_ip()
    print("=" * 60)
    print("   APLIKASI CABUTAN BERTUAH PRO - PELAYAN MOD VIP")
    print("=" * 60)
    print(f"  Paparan Pentas (Laptop) : http://localhost:{PORT}")
    print(f"  Panel VIP (Telefon)     : http://{ip}:{PORT}/vip")
    print("-" * 60)
    print("  ARAHAN:")
    print("  1. Pastikan Laptop & Telefon VIP berada pada Wi-Fi / Hotspot yang sama.")
    print(f"  2. Buka pautan http://{ip}:{PORT}/vip di telefon VIP.")
    print("  3. JANGAN tutup tetingkap hitam ini sepanjang acara berlangsung.")
    print("=" * 60)

    server = ReusableThreadingHTTPServer(("0.0.0.0", PORT), LuckyDrawHandler)
    threading.Timer(1.0, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nPelayan Mod VIP dihentikan.")
        server.shutdown()


if __name__ == "__main__":
    main()
