import serial
import codecs
import time
import sys
import RPi.GPIO as GPIO

# initialize serial, ttymxc4 is channel 1 ttymxc1 is channel 2, ttymxc2 is channel 3(relay board)
channel1 = serial.Serial('/dev/ttyAMA3', 76800,
                         bytesize=8, stopbits=2, timeout=.2)
channel2 = serial.Serial('/dev/ttyAMA4', 76800,
                         bytesize=8, stopbits=2, timeout=.2)
channel3 = serial.Serial('/dev/ttyAMA5', 115200,
                         bytesize=8, stopbits=2, timeout=.2)

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)

'''
baud settings option in sensor. Listed Baud rates are possible setting in uC.
1 -> 230400 
3 -> 115200
5 -> 76800
7 ->  57600
11 -> 38400
15 -> 28800
xx -> 28800
'''

def crc16(ptrToArray):  # //A standard CRC algorithm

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


def convertSTRtoBytearray(data):
    buff = '\x00'
    for n in range(0, len(data)):
        buff[n] = ord(data[n])

    return buff


def ModbusUnicastCH1(DataToWrite, Chartoread):
    """
        Send Modbus data to chanel 1
        """
    channel1.flushOutput()
    RxData = ""
    GPIO.output(GPIO.LOW)
    channel1.write(DataToWrite)
    
    time.sleep(0.002)
    channel1.flushInput()
    GPIO.output(GPIO.HIGH)
    RxData = channel1.read(Chartoread)
    
    if RxData == "":
        print("No Data Received channel1")
    return RxData


def ModbusUnicastCH2(DataToWrite, Chartoread):
    """
        Send Modbus data to chanel 2
        """
    channel2.flushOutput()
    RxData = ""
    GPIO.output(GPIO.LOW)
    channel2.write(DataToWrite)
    
    time.sleep(0.002)
    channel2.flushInput()
        
    GPIO.output(GPIO.HIGH)
    RxData = channel2.read(Chartoread)

    if RxData == "":
        print("No Data Received channel2")
    return RxData


def ModbusUnicastCH3(DataToWrite, Chartoread):
    """
        Send Modbus data to chanel 3
        """
    channel3.flushOutput()
    RxData = ""
    channel3.write(DataToWrite)
    time.sleep(0.001)
    channel3.flushInput()
    RxData = channel3.read(Chartoread)

    if RxData == "":
        print("No Data Received channel3")
    return RxData


def makeByteBuff(string):  # returns tx buffer after adding crc to byte array
    """
        Converts string to hex coded bytes and append CRC
        """
    # string with encoding 'utf-8'
    # print("string length -> " + str(len(string)))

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
    # if pos == 2:
    # pos = 4
    crc = crc16(arr[:pos])
    arr[pos] = crc % 256
    arr[pos + 1] = crc // 256
    # print("Data length -> " + str(len(arr[:pos+2])))
    # print("Data With CRC -> ")
    print(codecs.encode(arr[:pos + 2], "HEX"))
    return arr[:pos + 2]


"""
#
Example command to get sensor UID from channel 1 sensor 1.
PingSingleSensor.py 01 0111
"""
if len(sys.argv) == 3:
    if sys.argv[1].upper() == '1':
        print(codecs.encode(ModbusUnicastCH1(
            makeByteBuff(sys.argv[2].upper()), 50), "HEX"))
    elif sys.argv[1].upper() == '2':
        print(codecs.encode(ModbusUnicastCH2(
            makeByteBuff(sys.argv[2].upper()), 50), "HEX"))
    elif sys.argv[1].upper() == '3':
        print(codecs.encode(ModbusUnicastCH3(
            makeByteBuff(sys.argv[2].upper()), 50), "HEX"))
    else:
        print("Invalid Channel ID, valid channel options are 1/2/3")
else:
    print(
        "Invalid command. Valid command format is \n python PingSingleSensor.py <channel ID(1/2/3)> <Valid Modbus Command>")
channel1.close()
channel2.close()
channel3.close()
