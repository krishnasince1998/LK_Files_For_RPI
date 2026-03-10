import serial
import codecs
import time
import sys

old_start_id = int(sys.argv[1])
old_end_id = int(sys.argv[2])

start_id = int(sys.argv[3])
end_id = int(sys.argv[4])

if start_id < end_id:
	print("Total Sensor Entered Count : {}".format(end_id-start_id+1))

elif end_id == "":
	end_id = start_id

else:
	print("Entered the Proper range")

if (end_id-start_id) != (old_end_id-old_start_id):
	print("lenght did not matched")
	assert False
else:
	print("Done")
	assert True

#select port
select_port = sys.argv[5]

if select_port == "1":
	_port = '/dev/ttyAMA3'
else:
	_port = '/dev/ttyAMA4'

#select baudrate
select_baudrate = sys.argv[6]

if select_baudrate == "1":
	_baud = 230400

elif select_baudrate == "3":
	_baud = 115200
	
	

serial_conn = serial.Serial(_port,_baud,bytesize=8, stopbits=2, timeout=.2)

def crc16(ptrToArray): #//A standard CRC algorithm

    out=0xffff
    carry = 0
    inputSize = len(ptrToArray)
    inputSize+=1
    for l in range(0,inputSize-1):

        out ^= ptrToArray[l]
        for n in range(0,8):
        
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


def ModbusUnicast(DataToWrite,Chartoread):
	serial_conn.flush()

	RxData = ""
	serial_conn.write(DataToWrite)
	RxData = serial_conn.read(Chartoread)
	if RxData == "":
		print("No Data Received")
	return RxData


def makeByteBuff(string): #returns tx buffer after adding crc to byte array
	
	# string with encoding 'utf-8'
	#print("string length -> " + str(len(string)))

	arr = bytearray(string, 'utf-8')
	for i in range(0,len(arr)):
		if arr[i] <= 57:
			arr[i] = arr[i]-48
		elif arr[i] >= 65 and  arr[i] <= 70:
			arr[i] = arr[i]-55			
	pos = 0
	for i in range(0,len(arr)):
		arr[i] = arr[pos]<<4|arr[pos+1]
		if pos+2 == len(arr):
			pos = i+1
			break
		pos += 2
	#if pos == 2:
		#pos = 4
	crc = crc16(arr[:pos])
	arr[pos] = crc%256
	arr[pos+1] = crc//256
	#print("Data length -> " + str(len(arr[:pos+2])))
	#print("Data With CRC -> ")
	print(codecs.encode(arr[:pos+2],"HEX"))
	return arr[:pos+2]

def get_UID(idx):
	sensor_id = str(hex(idx))[2:].zfill(2)
	function_code = "11"
	return sensor_id + function_code

def change_id(idx_old,idx_new):
	sensor_id = str(hex(idx_old))[2:].zfill(2)
	function_code = "06"
	address = "9000"
	sens_new_id = str(hex(idx_new))[2:].zfill(4)
	return sensor_id+function_code+address+sens_new_id

#generate the lists of old ids
old_sensorids = []

for idx in range(old_start_id,old_end_id+1):
	old_sensorids.append(idx)
	response = codecs.encode(ModbusUnicast(makeByteBuff(get_UID(idx).upper()),20),"HEX")
	print(response)
	
print("Old IDs",old_sensorids)
#generate the lists od new ids
new_sensorids = []

for idx in range(start_id,end_id+1):
	new_sensorids.append(idx)

print("New IDs",new_sensorids)

results = []
if True:
	for element in range(len(new_sensorids)):
		check = codecs.encode(ModbusUnicast(makeByteBuff(get_UID(new_sensorids[element]).upper()),20),"HEX")
		print(check)
		if check == b'':
			print('No sensors ID found with this id:',new_sensorids[element])
			response = codecs.encode(ModbusUnicast(makeByteBuff(change_id(old_sensorids[element],new_sensorids[element]).upper()),20),"HEX")
			results.append(f"Changed ID {old_sensorids[element]} to {new_sensorids[element]}")
			print(response)
		else:
			results.append(f"Skipping This sensor,{new_sensorids[element]}. ID already exists")
			continue
		
else:
	print("Thanks again")


serial_conn.close()
	








































