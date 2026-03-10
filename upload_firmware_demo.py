from upload_firmware import *
import time
import sys

start_sensor_id = sys.argv[2]
end_sensor_id = sys.argv[3]

start_time = time.time()

for i in range(int(start_sensor_id),int(end_sensor_id)+1):
    upload_File(sys.argv[1],"/dev/ttyAMA3",str(i))
    time.sleep(0.1)

end_time = start_time-time.time()
print(end_time)