"""Run from the scada folder:  python -m unittest discover tests"""
import socketserver
import struct
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from historian import Historian                      # noqa: E402
from modbus_client import ModbusClient, ModbusError  # noqa: E402
from register_map import REGISTER_COUNT, decode      # noqa: E402


def delivery(sequence, height="high"):
    return {"sequence": sequence, "package_id": sequence, "height": height, "cycle_s": 30.0}


class RegisterMapTest(unittest.TestCase):
    def test_values_are_decoded(self):
        registers = [0] * REGISTER_COUNT
        registers[11] = 3
        registers[12] = 0b10000001
        registers[16:18] = [0x0005, 0x0001]                 # 65541 measured
        registers[24] = 2
        registers[40:44] = [0xFFFF, 2, 0x0004, 1]           # packages 65535 and 65540
        registers[112] = 9
        registers[80:84] = [9, 0xFFF0, 2, 345]
        values = decode(registers)

        self.assertEqual(values["state"], "Alarm")
        self.assertEqual([a["number"] for a in values["alarms"]], [1, 8])
        self.assertEqual(values["measured"], 65541)
        self.assertEqual(values["transit"], [{"id": 65535, "height": "high"}, {"id": 65540, "height": "low"}])
        self.assertEqual(values["deliveries"],
                         [{"sequence": 9, "package_id": 65520, "height": "high", "cycle_s": 34.5}])


class HistorianTest(unittest.TestCase):
    def setUp(self):
        self.historian = Historian(":memory:")
        self.addCleanup(self.historian.close)

    def test_every_delivery_is_stored_once(self):
        self.historian.store_deliveries(2, [delivery(1), delivery(2)])
        self.historian.store_deliveries(3, [delivery(1), delivery(2), delivery(3, "low")])
        self.assertEqual([d["package_id"] for d in self.historian.deliveries()], [3, 2, 1])

    def test_plc_restart_starts_a_new_run(self):
        self.historian.store_deliveries(5, [delivery(n) for n in range(1, 6)])
        self.historian.store_deliveries(1, [delivery(1)])
        self.assertEqual(len(self.historian.deliveries()), 6)

    def test_gap_is_reported(self):
        self.historian.store_deliveries(20, [delivery(n) for n in range(13, 21)])
        self.assertIn("12 deliveries", self.historian.events()[0]["text"])

    def test_deliveries_per_minute(self):
        self.historian.store_deliveries(3, [delivery(1), delivery(2, "low"), delivery(3)])
        minutes = self.historian.per_minute(30)
        self.assertEqual(len(minutes), 30)
        self.assertEqual((sum(m["high"] for m in minutes), sum(m["low"] for m in minutes)), (2, 1))


class FakePlc(socketserver.BaseRequestHandler):
    def handle(self):
        while True:
            header = self.request.recv(7)
            if len(header) < 7:
                return
            transaction, _, length, unit = struct.unpack(">HHHB", header)
            pdu = self.request.recv(length - 1)
            function, address, value = struct.unpack(">BHH", pdu)
            if address == 999:
                reply = bytes([function | 0x80, 2])
            elif function == 4:
                reply = struct.pack(f">BB{value}H", 4, 2 * value, *range(address, address + value))
            else:
                self.server.coils[address] = value == 0xFF00
                reply = pdu
            self.request.sendall(struct.pack(">HHHB", transaction, 0, len(reply) + 1, unit) + reply)


class ModbusClientTest(unittest.TestCase):
    def setUp(self):
        self.plc = socketserver.ThreadingTCPServer(("127.0.0.1", 0), FakePlc)
        self.plc.daemon_threads = True
        self.plc.coils = {}
        threading.Thread(target=self.plc.serve_forever, daemon=True).start()
        self.client = ModbusClient(*self.plc.server_address)
        self.addCleanup(self.plc.server_close)
        self.addCleanup(self.plc.shutdown)
        self.addCleanup(self.client.close)

    def test_read_registers(self):
        self.assertEqual(self.client.read_input_registers(32768, 3), [32768, 32769, 32770])

    def test_write_coil(self):
        self.client.write_coil(32868, True)
        self.assertTrue(self.plc.coils[32868])

    def test_error_reply(self):
        with self.assertRaises(ModbusError):
            self.client.read_input_registers(999, 1)


if __name__ == "__main__":
    unittest.main()
