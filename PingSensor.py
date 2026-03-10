from database_manager import DatabaseHandler
import serial
import codecs
import time
import sys

CHANNEL_ID = int(sys.argv[1])
# Database Connection
db = DatabaseHandler('master.db')
opposite_master = db.to_dict("SELECT * FROM master WHERE channel_id = ?", (CHANNEL_ID,))
sensors_on_channel = db.get_sensors_by_channel(CHANNEL_ID)
db.close_connection()

# initialize channel
ChannelPort = serial.Serial(opposite_master["serial_port"], opposite_master["baudrate"], bytesize=opposite_master["bytesize"],stopbits=opposite_master["stopbits"], timeout=.02)

'''
baud settings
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
    for l in range(0, inputSize-1):

        out ^= ptrToArray[l]
        for n in range(0, 8):

            carry = out & 1
            out >>= 1
            if (carry):
                out ^= 0xA001
    return out

# To check CRC on received data


def crc_check(data):
    inbuff = int.from_bytes(data[-2:], byteorder='little', signed=False)
    outbuff = crc16(data[:-2])
    return inbuff == outbuff


def convertSTRtoBytearray(data):
    buff = '\x00'
    for n in range(0, len(data)):

        buff[n] = ord(data[n])

    return buff


def ModbusUnicastch1(DataToWrite, Chartoread):
    RxData = ""
    ChannelPort.write(DataToWrite)

    time.sleep(0.002)
    ChannelPort.flushInput()

    RxData = ChannelPort.read(Chartoread)
    if RxData == b'':
        print(f"No Data Received on channel {CHANNEL_ID}")
        return RxData
    elif crc_check(RxData) == True:
        return RxData
    else:
        print("Crc not matching, received data is - ",codecs.encode(RxData, "HEX"))
        return ""

def makeByteBuff(string):  # returns tx buffer after adding crc to byte array

    # string with encoding 'utf-8'
    # print("string length -> " + str(len(string)))

    arr = bytearray(string, 'utf-8')
    for i in range(0, len(arr)):
        if arr[i] <= 57:
            arr[i] = arr[i]-48
        elif arr[i] >= 65 and arr[i] <= 70:
            arr[i] = arr[i]-55
    pos = 0
    for i in range(0, len(arr)):
        arr[i] = arr[pos] << 4 | arr[pos+1]
        if pos+2 == len(arr):
            pos = i+1
            break
        pos += 2
    # if pos == 2:
        # pos = 4
    crc = crc16(arr[:pos])
    arr[pos] = crc % 256
    arr[pos+1] = crc//256
    # print("Data length -> " + str(len(arr[:pos+2])))
    # print("Data With CRC -> ")
    print(codecs.encode(arr[:pos+2], "HEX"))
    return arr[:pos+2]


if len(sys.argv) == 3:

    if CHANNEL_ID == 1 or CHANNEL_ID == 2:

        if sys.argv[2].upper() == "L":  # Command for ping all sensors Channel 1

            time.sleep(1)
            print(f"waiting for 7 seconds to power the sensors on channel {CHANNEL_ID}")
            time.sleep(0.002)

            listof_sensorch1 = []
            for i in range(1, 110):
                command = format(i, '02X')
                UID = "11"
                pingcmd = command + UID
                resp = codecs.encode(ModbusUnicastch1(makeByteBuff(pingcmd), 45), "HEX")
                time.sleep(0.1)
                print(resp)

                if resp != b'':
                    listof_sensorch1.append(i)

            print(f"Total number of sensors found on Channel {CHANNEL_ID} ",len(listof_sensorch1))
            print(listof_sensorch1)

        else:
            print(codecs.encode(ModbusUnicastch1(makeByteBuff(sys.argv[2].upper()), 255), "HEX"))

    else:
        print("Invalid Channel ID, valid channel options are 1/2")


else:
    print("Invalid command. Valid command format is \n python PingSensor.py <channel ID(1/2)> L")

ChannelPort.close()
