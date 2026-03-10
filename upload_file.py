# test.py
import os
import serial
import time
import codecs
import RPi.GPIO as GPIO
#est command
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)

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

def upload_File(file_path, Serport, ByteSize, Frm, to):
    flashed = []
    unflashed = []
    chunksize = 16

    print("Requested Serial Port is " + Serport)
    print("Requested File Path is " + file_path)
    print("Requested Byte Size is " + ByteSize)
    print("Starting ID " + str(Frm))
    print("Ending ID " + str(to))

    if os.path.splitext(file_path)[1] == ".bin":
        if serial.Serial(port=Serport, baudrate=76800, bytesize=8, parity='N', stopbits=2, timeout=0.1):
            x = serial.Serial(port=Serport, baudrate=76800, bytesize=8, parity='N', stopbits=2, timeout=0.1)
            if open(file_path, "rb"):
                for Sensor_ID in range(int(Frm), int(to) + 1):
                    begin = time.time()
                    print("flashing started")
                    file = open(file_path, "rb")
                    SID = Sensor_ID
                    print(SID)
                    print("INFO : Flashing:" + " " + str(SID) + '\n')
                    bootbuff = SID.to_bytes(1, 'big')
                    bootbuff += b'\x03\x80\x60\x00\x01'
                    crc = crc16(bootbuff)
                    bootbuff += crc.to_bytes(2, 'little')
                    print("Check for availability of the sensor on port " + Serport)
                    # print("TX -> ", end= ' ')
                    print(codecs.encode(bootbuff, "HEX"))

#                     GPIO.output(GPIO.LOW)
                    x.write(bootbuff)
#                     time.sleep(0.0015)
#                     x.flushInput()
#                     GPIO.output(GPIO.HIGH)
                    rx = x.read(15)

                    # print("RX -> ", end=' ')
                    print(codecs.encode(rx, "HEX"))
                    if rx != b'':
                        print("Sensor is Present")
                        # Check BOB byte if not DE then change it to DE
                        if rx[1] == 3 and rx[4] != 222:
                            # Jump to boot section first
                            bootbuff = SID.to_bytes(1, 'big')
                            bootbuff += b'\x06\x80\x60\x00\xDE'
                            crc = crc16(bootbuff)
                            bootbuff += crc.to_bytes(2, 'little')
                            print("Writng BOB 0xDE")
                            # ("TX -> ", end=' ')
                            # print(codecs.encode(bootbuff, "HEX"))
#                             GPIO.output(GPIO.LOW)
                            x.write(bootbuff)
#                             time.sleep(0.0015)
#                             x.flushInput()
#                             GPIO.output(GPIO.HIGH)
                            rx = x.read(15)
                            print("RX -> ", end=' ')
                            print(codecs.encode(rx, "HEX"))

                        # reset uC to ensure it is on BOOT Mode
                        if rx[1] == 3 or rx[1] == 6:
                            # RESET uC
                            bootbuff = SID.to_bytes(1, 'big')
                            bootbuff += b'\x06\x90\x60\x00\x40'
                            crc = crc16(bootbuff)
                            bootbuff += crc.to_bytes(2, 'little')
                            print("Reseting Sensor")
                            # print("TX -> ", end=' ')
                            # print(codecs.encode(bootbuff, "HEX"))

#                             GPIO.output(GPIO.LOW)
                            x.write(bootbuff)
#                             time.sleep(0.0015)
#                             x.flushInput()
#                             GPIO.output(GPIO.HIGH)
                            rx = x.read(15)

                            # print("RX -> ", end=' ')
                            # prit(codecs.encode(rx, "HEX"))
                        
                        if rx[1] == 6:
                            time.sleep(0.1)
                            size = os.path.getsize(file_path)
                            print(size)
                            idx = 0
                            Pageaddress = idx * chunksize  # page address info
                            if chunksize == 16:
                                flashLimit = 0x6600
                            else:
                                flashLimit = 0x6FF0

                            while Pageaddress <= flashLimit:
                                serbuff = SID.to_bytes(1, 'big')
                                serbuff += b'\x10'
                                serbuff += Pageaddress.to_bytes(2, 'big')

                                Quantity_of_bytes = int(chunksize / 2)
                                # print(codecs.encode(Quantity_of_bytes.to_bytes(2, 'big'), "HEX"))
                                serbuff += Quantity_of_bytes.to_bytes(2, 'big')
                                serbuff += chunksize.to_bytes(1, 'big')
                                byte = file.read(chunksize)
                                if len(byte) != chunksize:
                                    while len(byte) < chunksize:
                                        byte += b'\xFF'
                                serbuff += byte

                                crc = crc16(serbuff)
                                serbuff += crc.to_bytes(2, 'little')
#                                 print(serbuff)
                                retry = 0
                                while retry <= 5:

#                                     GPIO.output(GPIO.LOW)
                                    x.write(serbuff)
                                    print("TX ->",end=' ')
                                    print(codecs.encode(serbuff, "HEX"))
#                                     time.sleep(0.018)
#                                     x.flushInput()
#                                     GPIO.output(GPIO.HIGH)
                                    rx = x.read(10)

                                    if rx == b'':
                                        print("Retrying, No data Received")
                                        retry += 1
                                    else:
                                        print("RX ->", end=' ')
                                        print(codecs.encode(rx, "HEX"))
                                        if rx[1] == 0x10:
                                            retry = 11
                                        elif rx[1] == 0x90 and rx[2] == 0x11:
                                            print("Low voltage error occurred, Voltage Value is ->", end=' ')
                                            print((rx[3] << 8 | rx[4]) * 0.01539713542, end=' ')
                                            print("V")
                                            print("ERROR: Low voltage error occurred" + "\n")
                                            retry = 11
                                            idx = 2000
                                        else:
                                            print("retrying, Exception received RX ->", end=' ')
                                            print(rx)
                                            retry += 1
                                    time.sleep(0.003)

                                idx += 1
                                Pageaddress = idx * chunksize  # page address info

                            if idx == 2000:
                                print("Program upload Fail please check log")
                                print("ERROR: Program upload Fail please check log" + "\n")
                            else:
                                end = time.time()
                                print("Program Uploaded Successfully in ", end='')
                                print((end - begin), end=' ')
                                print("Seconds")
                                flashed.append(Sensor_ID)
                                print("INFO : BIN file Uploaded Successfully in: " + str(end - begin) + '\n')

                            time.sleep(0.1)
                            # Jump to App section after flash
                            bootbuff = SID.to_bytes(1, 'big')
                            bootbuff += b'\x06\x80\x60\x00\xCA'
                            crc = crc16(bootbuff)
                            bootbuff += crc.to_bytes(2, 'little')
                            print("Writng BOB 0xCA")
                            # print("TX -> ", end=' ')
                            # print(codecs.encode(bootbuff, "HEX"))

#                             GPIO.output(GPIO.LOW)
                            x.write(bootbuff)
#                             time.sleep(0.0015)
#                             x.flushInput()
#                             GPIO.output(GPIO.HIGH)
                            rx = x.read(15)

                            # print("RX -> ", end=' ')
                            # print(codecs.encode(rx, "HEX"))
                            print("       Jumped to App Section Successfully" + '\n')

                            # RESET uC
                            bootbuff = SID.to_bytes(1, 'big')
                            bootbuff += b'\x06\x90\x60\x00\x40'
                            crc = crc16(bootbuff)
                            bootbuff += crc.to_bytes(2, 'little')
                            print("Reseting Sensor")
                            # print("TX -> ", end=' ')
                            # print(codecs.encode(bootbuff, "HEX"))
#                             GPIO.output(GPIO.LOW)
                            x.write(bootbuff)
#                             time.sleep(0.0015)
#                             x.flushInput()
#                             GPIO.output(GPIO.HIGH)
                            rx = x.read(15)
                            # print("RX -> ", end=' ')
                            # print(codecs.encode(rx, "HEX"))
                            print("       Sensor Resetted Successfully" + '\n')
                        else:
                            print("Something went wrong")
                            print("ERROR : Something went wrong" + '\n')
                    else:
                        print("Sensor Not available on given Port " + Serport)
                        print("ERROR : Sensor Not available on given Port:" + "  " + Serport + '\n')
                        unflashed.append(Sensor_ID)

                    print("Flashing Complete")
                    print("INFO : Flashing Complete" + '\n')
                    print("Firmware flashed Successfully :" + "  " + str(flashed) + '\n')
                    print("ERROR : FIRMWARE FLASHING FAILED:" + "  " + str(unflashed) + '\n')
                    print('Flashing Complete', 'The Required Operation has Completed')

                else:
                    print("Unable to Open file please check the path and try again.")
                    print(" ERROR : Unable to Open file please check the path and try again." + '\n')
                    print('Flashing error', 'Unable to Open file please check the path and try again.')

        else:
            print(
                "Port is unavailable, Please make sure port is available. Also Port name entry is CaSe Sensitive so check for that also.")
            print(
                " ERROR : Port is unavailable, Please make sure port is available. Also Port name entry is CaSe Sensitive so check for that also." + '\n')
            print('Flashing error',
                  'Port is unavailable, Please make sure port is available. Also Port name entry is CaSe Sensitive so check for that also.')

    else:
        print("Bin file expected!!!")
        print(" ERROR : Bin file expected!!!" + "\n")
        print('Flashing error', "Bin file expected!!!")

    x.close()