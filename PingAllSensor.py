import serial
import codecs
import time
import sys

# initialize channel 1
Channel1Port = serial.Serial('/dev/ttyAMA3', 115200, bytesize=8,
                             stopbits=2, timeout=.02)

Channel2Port = serial.Serial('/dev/ttyAMA4', 115200, bytesize=8,
                             stopbits=2, timeout=.02)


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
    Channel1Port.write(DataToWrite)

    time.sleep(0.002)
    Channel1Port.flushInput()

    RxData = Channel1Port.read(Chartoread)
    if RxData == b'':
        print("No Data Received on channel 1")
        return RxData
    elif crc_check(RxData) == True:
        return RxData
    else:
        print("Crc not matching, received data is - ",
              codecs.encode(RxData, "HEX"))
        return ""


def ModbusUnicastch2(DataToWrite, Chartoread):
    RxData = ""
    Channel2Port.write(DataToWrite)
    time.sleep(0.002)
    Channel2Port.flushInput()

    RxData = Channel2Port.read(Chartoread)
    if RxData == b'':
        print("No Data Received on channel 2")
        return RxData

    elif crc_check(RxData) == True:
        return RxData
    else:
        print("Crc not matching, received data is - ",
              codecs.encode(RxData, "HEX"))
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
    # Channel 1
    if (sys.argv[1]) == "1":

        if sys.argv[2].upper() == "L":  # Command for ping all sensors Channel 1

            time.sleep(1)
            print("waiting for 7 seconds to power the sensors on channel 1")
            time.sleep(0.002)

            listof_sensorch1 = []
            for i in range(1, 110):
                command = format(i, '02X')
                UID = "11"
                pingcmd = command + UID
                resp = codecs.encode(ModbusUnicastch1(
                    makeByteBuff(pingcmd), 45), "HEX")
                time.sleep(0.1)
                print(resp)

                if resp != b'':
                    listof_sensorch1.append(i)

            print("Total number of sensors found on Channel 1 ",
                  len(listof_sensorch1))
            print(listof_sensorch1)

        # Command for ping a particular sensor on Channel 1 for n number of times
        elif sys.argv[2].upper() == "P":

            j = int(sys.argv[4])
            id = int(sys.argv[3])

            command = format(id, '02X')
            command += "038500000F"

            time.sleep(1)
            time.sleep(6)

            reponse = []
            while True:

                command = format(id, '02X')
                command += "038500000F"

                time.sleep(0.00175)
                resp = codecs.encode(ModbusUnicastch1(
                    makeByteBuff(command), 35), "HEX")
                print(resp)
                print(len(resp))

                id = id + 1
                if id == 31:
                    break

        else:
            print(codecs.encode(ModbusUnicastch1(
                makeByteBuff(sys.argv[2].upper()), 255), "HEX"))

    # Channel 2
    elif (sys.argv[1]) == "2":

        if sys.argv[2].upper() == "L":  # Command for ping all sensors Channel 2
            #             time.sleep(1)
            #             print("waiting for 7 seconds to power the sensors on channel 2")
            #
            #             time.sleep(7)

            listof_sensorch2 = []
            for i in range(1, 110):
                command = format(i, '02X')
                UID = "11"
                pingcmd = command + UID
                resp = codecs.encode(ModbusUnicastch2(
                    makeByteBuff(pingcmd), 45), "HEX")
                time.sleep(0.5)
                print(resp)

                if resp != b'':
                    listof_sensorch2.append(i)

            print("Total number of sensors found on Channel 2 ",
                  len(listof_sensorch2))
            print(listof_sensorch2)

        # Command for ping a particular sensor on Channel 2 for n number of times
        elif sys.argv[2].upper() == "P":

            j = int(sys.argv[4])
            id = int(sys.argv[3])

            command = format(id, '02X')
            command += "11"
            time.sleep(1)

            reponse = []
            for i in range(j):

                resp = codecs.encode(ModbusUnicastch2(
                    makeByteBuff(command), 17), "HEX")
                time.sleep(0.05)
                print(resp)

                if resp != "":
                    reponse.append(resp)

            print(reponse)

        else:
            print(codecs.encode(ModbusUnicastch2(
                makeByteBuff(sys.argv[2].upper()), 255), "HEX"))

    else:
        print("Invalid Channel ID, valid channel options are 1/2")


else:
    print("Invalid command. Valid command format is \n python PingAllSensor.py <channel ID(1/2)> L")


Channel1Port.close()
Channel2Port.close()
