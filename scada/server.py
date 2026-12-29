"""SCADA for the height sorting station.

    python server.py                 then open http://127.0.0.1:8080

Needs Python 3.9 or newer and no further packages. Settings are in config.json.
"""
import csv
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from historian import Historian
from modbus_client import ModbusClient, ModbusError
from register_map import COMMAND_COILS, REGISTER_COUNT, decode

FOLDER = Path(__file__).resolve().parent
COMMAND_NAMES = {"start": "Start", "stop": "Stop", "reset": "Reset alarms", "clear": "Clear tracking"}


class Station:
    """Polls the PLC in the background and keeps the latest values."""

    def __init__(self, config, historian):
        self._config = config
        self._historian = historian
        self._client = ModbusClient(config["plc_host"], config["plc_port"], config["plc_unit"])
        self._lock = threading.Lock()       # One Modbus request at a time
        self._values = None
        self._connected = None              # None = never tried
        self._heartbeat = None
        self._heartbeat_time = 0.0
        self._alarms = {}

    def run(self):
        while True:
            self.poll()
            time.sleep(self._config["poll_seconds"])

    def poll(self):
        try:
            with self._lock:
                registers = self._client.read_input_registers(
                    self._config["address_offset"], REGISTER_COUNT)
        except (OSError, ModbusError):
            self._set_connected(False)
            return

        values = decode(registers)
        if values["heartbeat"] != self._heartbeat:
            self._heartbeat = values["heartbeat"]
            self._heartbeat_time = time.monotonic()
        # The Modbus server still answers when the PLC program has stopped
        alive = time.monotonic() - self._heartbeat_time < 3
        self._set_connected(alive)
        if not alive:
            return

        self._historian.store_deliveries(values["delivered_total"], values["deliveries"])
        self._log_changes(values)
        self._values = values

    def snapshot(self):
        return {"connected": bool(self._connected), "time": time.time(), "values": self._values}

    def command(self, name):
        with self._lock:
            self._client.write_coil(self._config["address_offset"] + COMMAND_COILS[name], True)
        self._historian.add_event("operator", COMMAND_NAMES[name])

    def _set_connected(self, connected):
        if connected != self._connected:
            self._connected = connected
            self._historian.add_event(
                "system", "PLC connected" if connected else "No connection to the PLC")

    def _log_changes(self, values):
        alarms = {alarm["number"]: alarm["text"] for alarm in values["alarms"]}
        for number, text in alarms.items():
            if number not in self._alarms:
                self._historian.add_event("alarm", text)
        for number, text in self._alarms.items():
            if number not in alarms:
                self._historian.add_event("cleared", text)
        self._alarms = alarms

        if self._values and values["state"] != self._values["state"]:
            self._historian.add_event("state", f"Station: {values['state']}")


def make_handler(station, historian):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                self._send((FOLDER / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif path == "/api/state":
                self._send_json(station.snapshot())
            elif path == "/api/history":
                self._send_json({
                    "per_minute": historian.per_minute(),
                    "deliveries": historian.deliveries(limit=50),
                    "events": historian.events(),
                })
            elif path == "/api/deliveries.csv":
                self._send(self._csv(), "text/csv; charset=utf-8",
                           {"Content-Disposition": 'attachment; filename="deliveries.csv"'})
            else:
                self.send_error(404)

        def do_POST(self):
            # Browsers cannot send this content type from another website without asking first
            if self.headers.get("Content-Type") != "application/json":
                self.send_error(415)
                return
            if self.path != "/api/command":
                self.send_error(404)
                return
            try:
                name = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))["command"]
                if name not in COMMAND_COILS:
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                self.send_error(400, "Unknown command")
                return
            try:
                station.command(name)
            except (OSError, ModbusError) as error:
                self._send_json({"ok": False, "error": str(error)}, 502)
                return
            self._send_json({"ok": True})

        def _csv(self):
            text = io.StringIO()
            writer = csv.writer(text)
            writer.writerow(["time", "package", "height", "cycle_seconds"])
            for row in historian.deliveries():
                stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(row["time"]))
                writer.writerow([stamp, row["package_id"], row["height"], row["cycle_s"]])
            return text.getvalue().encode()

        def _send_json(self, data, status=200):
            self._send(json.dumps(data).encode(), "application/json", status=status)

        def _send(self, body, content_type, headers=None, status=200):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass                            # Keep the console readable

    return Handler


def main():
    config = json.loads((FOLDER / "config.json").read_text())
    historian = Historian(FOLDER / "history.db")
    station = Station(config, historian)
    threading.Thread(target=station.run, daemon=True).start()

    # Only reachable from this computer. There is no login, so do not open it to a network.
    server = ThreadingHTTPServer(("127.0.0.1", config["web_port"]), make_handler(station, historian))
    print(f"SCADA running at http://127.0.0.1:{config['web_port']}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
