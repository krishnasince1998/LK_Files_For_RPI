import codecs
import time

import serial

from utility_manager import Convert
import RPi.GPIO as GPIO

class RS_485_Handler:
    """
    Represents a handler for RS-485 communication.

    Methods:
    --------
    __init__(com_port, baudrate, bytesize, parity, stopbits):
        Initialize the RS-485 handler with specified parameters.

        :param str `com_port`: The COM port for communication.
        :param int `baudrate`: The baud rate for communication.
        :param int `bytesize`: The number of data bits.
        :param str `parity`: The parity for error checking.
        :param int `stopbits`: The number of stop bits.

    serial_connect():
        Connect to the serial port for communication.

    serial_disconnect():
        Disconnect from the serial port.

    serial_send(data_str):
        Send data over the serial port.

        :param str `data_str`: The data to be sent.

    serial_receive(bytes_to_receive, encode_data=False):
        Receive data from the serial port.

        :param int `bytes_to_receive`: The number of bytes to receive.
        :param bool `encode_data`: Whether to encode the received data in HEX format. Defaults to False.

        :return: The received data.
        :rtype: bytes or str

    in_waiting():
        Check the number of bytes in the input buffer.

        :return: The number of bytes in the input buffer.
        :rtype: int or None
    """
    def __init__(self, com_port, baudrate, bytesize, parity, stopbits, buffer_clear_time=0.002):
        self.com_port = com_port
        self.baudrate = baudrate
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits
        self.serial = None
        self.buffer_clear_time = buffer_clear_time
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)

    def serial_connect(self):
        """
        Connect to the serial port for communication.

        :return: True if connection is successful, False otherwise.
        :rtype: bool
        """
        try:
            self.serial = serial.Serial(port=self.com_port, baudrate=self.baudrate, bytesize=self.bytesize,
                                        parity=self.parity, stopbits=self.stopbits, timeout=0.1)
            print("Communication with serial established " + self.com_port)
            self.serial.flushInput()
            return True
        except Exception as err:
            print(err)
            return False

    def serial_disconnect(self):
        """
        Disconnect from the serial port.

        If the serial port is not connected, it prints a message indicating that no serial port is connected.

        :return: None
        :rtype: None
        """
        if self.serial is not None:
            self.serial.close()
            print("Serial Port " + self.com_port + " Disconnected.")
        else:
            print("Connect Serial Port to Disconnect.")

    def serial_send(self, data_str):
        """
        Send data over the serial port.

        If the serial port is not connected, it prints a message indicating that no serial port is connected.

        :param bytearray data_str: The data to be sent.
        :return: None
        :rtype: None
        """
        if self.serial is not None:
            # print(codecs.encode(data_str,"HEX"))
            self.serial.flushOutput()

            #GPIO.output(GPIO.LOW)

            self.serial.write(data_str)
            #time.sleep(0.0012)
        else:
            print("Connect Serial Port to Disconnect.")

    def serial_receive(self, bytes_to_receive, encode_data=False):
        """
        Receive data from the serial port.

        If the serial port is not connected, it prints a message indicating that no serial port is connected.

        :param int bytes_to_receive: The number of bytes to receive.
        :param bool encode_data: Whether to encode the received data in HEX format. Defaults to False.
        :return: The received data. If encode_data is True, the data is encoded in HEX format.
        :rtype: bytes or str
        """
        if self.serial is not None:
            #time.sleep(self.buffer_clear_time)
            #self.serial.flushInput()

            #GPIO.output(GPIO.HIGH)

            self.receive_data = self.serial.read(bytes_to_receive)
            if encode_data:
                self.encoded_data = codecs.encode(self.receive_data, "HEX")
                return self.encoded_data
            else:
                return self.receive_data
        else:
            print("Connect Serial Port to Disconnect.")

    def in_waiting(self):
        """
        Check the number of bytes in the input buffer.

        If the serial port is not connected, it prints a message indicating that no serial port is connected.

        :return: The number of bytes in the input buffer, or None if the serial port is not connected.
        :rtype: int or None
        """
        if self.serial is not None:
            return self.serial.in_waiting
        else:
            print("Connect Serial Port to check in_waiting.")
            return None


class data_buffer_manager:
    """
    Manages data buffers and provides methods for CRC calculation and validation.

    Methods:
    --------
    crc16(ptrToArray)
        Calculate CRC-16 checksum for the given data.

        :param list ptrToArray: The input data as a list of bytes.
        :return: The CRC-16 checksum.
        :rtype: int

    makeByteBuff(string)
        Generate a byte buffer with CRC checksum appended.

        :param str string: The input string.
        :return: The byte buffer with CRC checksum.
        :rtype: bytearray

    crc_check(data)
        Check if the CRC checksum of the given data is valid.

        :param bytearray data: The data with CRC checksum.
        :return: True if CRC checksum is valid, False otherwise.
        :rtype: bool
    """

    def crc16(self, ptrToArray):  # //A standard CRC algorithm
        """
        Calculate CRC-16 checksum for the given data using a standard CRC algorithm.

        :param list ptrToArray: The input data as a list of bytes.
        :return: The CRC-16 checksum.
        :rtype: int
        """
        out = 0xffff
        carry = 0
        inputSize = len(ptrToArray)
        inputSize += 1
        for l in range(0, inputSize - 1):
            out ^= ptrToArray[l]
            for n in range(0, 8):
                carry = out & 1
                out >>= 1
                if (carry):
                    out ^= 0xA001
        return out

    def makeByteBuff(self, string):  # returns tx buffer after adding crc to byte array
        """
        Generate a byte buffer with CRC checksum appended.

        This method takes a string as input, converts it to a byte array, calculates the CRC-16 checksum
        using the `crc16` method, appends the checksum to the byte array, and returns the resulting byte buffer.

        :param str string: The input string.
        :return: The byte buffer with CRC checksum.
        :rtype: bytearray
        """
        arr = bytearray(string, 'utf-8')
        for i in range(0, len(arr)):

            if arr[i] <= 57:
                arr[i] = arr[i] - 48
            elif arr[i] >= 65 and arr[i] <= 70:
                arr[i] = arr[i] - 55
        pos = 0
        for i in range(0, len(arr)):
            arr[i] = arr[pos] << 4 | arr[pos + 1]
            if pos + 2 == len(arr):
                pos = i + 1
                break
            pos += 2

        crc = self.crc16(arr[:pos])
        arr[pos] = crc % 256
        arr[pos + 1] = crc // 256

        return arr[:pos + 2]

    def crc_check(self, data):
        """
        Check if the CRC checksum of the given data is valid.

        This method takes a byte buffer with CRC checksum appended, extracts the CRC checksum from the data,
        calculates the CRC-16 checksum for the remaining data using the `crc16` method, and compares it with
        the extracted CRC checksum. It returns True if the CRC checksum is valid, False otherwise.

        :param bytearray data: The data with CRC checksum.
        :return: True if CRC checksum is valid, False otherwise.
        :rtype: bool
        """
        inbuff = Convert.to_int(data[-2:], byteorder='little')
        outbuff = self.crc16(data[:-2])
        return inbuff == outbuff


class Sensor_function:
    """
        Provides methods for interacting with sensors.

        Methods:
        --------
        get_sensor_UID(sensor_id)
            Read the UID data of the sensor.

            :param str sensor_id: The ID of the sensor.
            :return: The command to read the UID data.
            :rtype: str

        read_sensor_data(sensor_id, reg_address, quantity_to_read)
            Read sensor data from a specified register.

            :param str sensor_id: The ID of the sensor.
            :param str reg_address: The register address to read from.
            :param str quantity_to_read: The quantity of data to read.
            :return: The command to read sensor data.
            :rtype: str

        write_single_register(sensor_id, reg_address, data_to_write)
            Write data to a single register of the sensor.

            :param str sensor_id: The ID of the sensor.
            :param str reg_address: The register address to write to.
            :param str data_to_write: The data to write (2 bytes).
            :return: The command to write data to a single register.
            :rtype: str

        write_multiple_register(sensor_id, reg_address, quantity_of_reg, no_of_byte, data_to_write)
            Write data to multiple registers of the sensor.

            :param str sensor_id: The ID of the sensor.
            :param str reg_address: The starting register address to write to.
            :param str quantity_of_reg: The quantity of registers to write to.
            :param str no_of_byte: The number of bytes of data to write.
            :param str data_to_write: The data to write.
            :return: The command to write data to multiple registers.
            :rtype: str
        """
    def get_sensor_UID(self, sensor_id):  # function to Read UID data pass(sensor_id)
        """
         Read the UID data of the sensor.

         :param str sensor_id: The ID of the sensor.
         :return: The command to read the UID data.
         :rtype: str
         """
        sensor_id = sensor_id
        function_code = "11"
        return sensor_id + function_code

    def read_sensor_data(self, sensor_id, reg_address, quantity_to_read):
        """
        Read sensor data from a specified register.

        :param str sensor_id: The ID of the sensor.
        :param str reg_address: The register address to read from.
        :param str quantity_to_read: The quantity of data to read.
        :return: The command to read sensor data.
        :rtype: str
        """
        sensor_id = sensor_id
        function_code = "03"
        reg_address = reg_address
        quantity_to_read = quantity_to_read
        return sensor_id + function_code + reg_address + quantity_to_read

    def write_single_register(self, sensor_id, reg_address, data_to_write):  # data to write is of 2 byte
        """
        Write data to a single register of the sensor.

        :param str sensor_id: The ID of the sensor.
        :param str reg_address: The register address to write to.
        :param str data_to_write: The data to write (2 bytes).
        :return: The command to write data to a single register.
        :rtype: str
        """
        sensor_id = sensor_id
        function_code = "06"
        reg_address = reg_address
        data_to_write = data_to_write
        return sensor_id + function_code + reg_address + data_to_write

    def write_multiple_register(self, sensor_id, reg_address, quantity_of_reg, no_of_byte, data_to_write):
        """
        Write data to multiple registers of the sensor.

        :param str sensor_id: The ID of the sensor.
        :param str reg_address: The starting register address to write to.
        :param str quantity_of_reg: The quantity of registers to write to.
        :param str no_of_byte: The number of bytes of data to write.
        :param str data_to_write: The data to write.
        :return: The command to write data to multiple registers.
        :rtype: str
        """
        sensor_id = sensor_id
        function_code = "10"
        reg_address = reg_address
        quantity_of_reg = quantity_of_reg
        no_of_byte = no_of_byte
        data_to_write = data_to_write
        return sensor_id + function_code + reg_address + quantity_of_reg + no_of_byte + data_to_write
