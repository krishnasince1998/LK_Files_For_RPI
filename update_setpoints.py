import struct
import time

import modbus_manager
# from variables import *
# import hardware_control
# import time

channel = modbus_manager.RS_485_Handler(com_port="/dev/ttyAMA3", baudrate=115200, bytesize=8, parity='N', stopbits=2)

channel.serial_connect()
data_buff = modbus_manager.data_buffer_manager()
modbusfunction = modbus_manager.Sensor_function()

#stdd
stdr_reg_address = "8400"
reg_quantity_stdr = "0002"
stdr_no_bytes = "04"

# range
rtdr_reg_address = "8402"
reg_quantity_rtdr = "0002"
rstdr_no_bytes = "04"

# maxrate
maxrate_reg_address = "8404"
reg_quantity_maxrate = "0001"
maxrate_no_bytes = "02"

print("Powering Up Channel Kindly Wait for 7 secs")


def float_to_hex(a):
    return str(hex(struct.unpack('<I', struct.pack('<f', a))[0]))[2:].upper()


def update_setpoints(sensor_id, reg_address, reg_quantity, no_bytes, val, isMaxRate):
    if isMaxRate:
        val_to_upate = str(hex(val))[2:].upper().zfill(4)
    else:
        val_to_upate = float_to_hex(val)

    try:
        request_string = data_buff.makeByteBuff(
            modbusfunction.write_multiple_register(sensor_id, reg_address, reg_quantity, no_bytes, val_to_upate))
        channel.serial_send(request_string)
        recv_data = channel.serial_receive(10, True)
        print("Updated setpoints for {}: {}".format(sensor_id, recv_data))
    except Exception as ex:
        print("Error occurred while updating setpoints for {}: {}".format(sensor_id, ex))


def set_all_setpoints():
    setpoints_str = input("Enter the setpoints for all sensors (3 setpoints separated by space): ")
    setpoints = setpoints_str.split()

    if len(setpoints) != 3:
        print("Please enter 3 setpoints separated by space.")
        return set_all_setpoints()
    else:
        setpoints = [float(sp) for sp in setpoints]
        for idx in [format(id, '02X') for id in range(1, 2)]:
            # WRITE STDR
            time.sleep(0.5)
            update_setpoints(idx, stdr_reg_address, reg_quantity_stdr, stdr_no_bytes, float(setpoints[0]), False)
            time.sleep(0.5)
            # WRITE RSTDR
            update_setpoints(idx, rtdr_reg_address, reg_quantity_rtdr, rstdr_no_bytes, float(setpoints[1]), False)
            time.sleep(0.5)
            # WRITE MAXRATE
            update_setpoints(idx, maxrate_reg_address, reg_quantity_maxrate, maxrate_no_bytes, int(setpoints[2]), True)
            time.sleep(0.5)

def set_individual_setpoint(sensor):
    setpoints_str = input("Enter the setpoints for sensor (3 setpoints separated by space): ")
    setpoints = setpoints_str.split()

    if len(setpoints) != 3:
        print("Please enter 3 setpoints separated by space.")
        return set_individual_setpoint(sensor)
    else:
        # WRITE STDR
        update_setpoints(sensor, stdr_reg_address, reg_quantity_stdr, stdr_no_bytes, float(setpoints[0]), False)

        # WRITE RSTDR
        update_setpoints(sensor, rtdr_reg_address, reg_quantity_rtdr, rstdr_no_bytes, float(setpoints[1]), False)

        # WRITE MAXRATE
        update_setpoints(sensor, maxrate_reg_address, reg_quantity_maxrate, maxrate_no_bytes, int(setpoints[2]), True)
        print("Setpoints for sensor {} have been updated.".format(sensor))


def main():
    change_all = input("Do you want to change setpoints for all sensors? (Y/N): ").upper()
    if change_all == 'Y':
        set_all_setpoints()
    elif change_all == 'N':
        sensor_id = input("Enter the sensor ID you want to change:")
        set_individual_setpoint(sensor_id.zfill(2))
    else:
        print("Invalid input. Please enter Y or N.")


if __name__ == "__main__":
    main()
