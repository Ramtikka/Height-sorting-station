"""Small Modbus TCP client: just the two functions the SCADA needs."""
import socket
import struct


class ModbusError(Exception):
    """The server answered with an error, or not as expected."""


class ModbusClient:
    def __init__(self, host, port=502, unit=1, timeout=2.0):
        self._address = (host, port)
        self._unit = unit
        self._timeout = timeout
        self._socket = None
        self._transaction = 0

    def close(self):
        if self._socket:
            self._socket.close()
            self._socket = None

    def read_input_registers(self, address, count):
        """Function 4. Returns a list of 16-bit values."""
        reply = self._request(struct.pack(">BHH", 4, address, count))
        if len(reply) != 2 + 2 * count or reply[1] != 2 * count:
            raise ModbusError("Unexpected length of the register reply")
        return list(struct.unpack(f">{count}H", reply[2:]))

    def write_coil(self, address, value):
        """Function 5."""
        request = struct.pack(">BHH", 5, address, 0xFF00 if value else 0)
        if self._request(request) != request:
            raise ModbusError("The coil was not written")

    def _request(self, pdu):
        try:
            if self._socket is None:
                self._socket = socket.create_connection(self._address, self._timeout)
            self._transaction = (self._transaction + 1) & 0xFFFF
            header = struct.pack(">HHHB", self._transaction, 0, len(pdu) + 1, self._unit)
            self._socket.sendall(header + pdu)

            transaction, _, length, _ = struct.unpack(">HHHB", self._receive(7))
            reply = self._receive(length - 1)
        except (OSError, struct.error):
            self.close()
            raise
        if transaction != self._transaction:
            self.close()
            raise ModbusError("Reply does not belong to this request")
        if reply[0] & 0x80:
            raise ModbusError(f"Modbus exception {reply[1]}")
        return reply

    def _receive(self, size):
        data = b""
        while len(data) < size:
            part = self._socket.recv(size - len(data))
            if not part:
                raise ConnectionError("Connection closed by the PLC")
            data += part
        return data
