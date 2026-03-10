import os
import struct


class Convert:

    @staticmethod
    def to_int(data, byteorder="big", signed=False):
        """Converts bytes to an integer."""
        return int.from_bytes(data, byteorder=byteorder, signed=signed)

    @staticmethod
    def to_float(data, round_value=0):
        """
        Converts bytes to a floating-point number.
        """
        val = struct.unpack(">f", data)[0]
        return val if round_value == 0 else round(val, round_value)

    @staticmethod
    def hex_to_int(hex_string):
        """Converts a hexadecimal string to an integer."""
        return int(hex_string, 16)


class Network:
    @staticmethod
    def ping_sm(ip_address):
        command = f"ping -c 1 -W 0.15 {ip_address} > /dev/null 2>&1"
        return os.system(command) == 0
