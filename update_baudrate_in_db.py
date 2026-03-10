import codecs
import time
import modbus_manager
from database_manager import DatabaseHandler

data_buff = modbus_manager.data_buffer_manager()
modbusfunction = modbus_manager.Sensor_function()

# Mapping from baudrate values to option numbers
BAUDRATE_TO_OPTION = {
    230400: 1,
    115200: 2,
    76800: 3,
    57600: 4,
    38400: 5,
    28800: 6
}

# Mapping from option numbers to (baudrate, register_data)
OPTION_TO_BAUDRATE = {
    1: (230400, "0001"),
    2: (115200, "0003"),
    3: (76800, "0005"),
    4: (57600, "0007"),
    5: (38400, "0011"),
    6: (28800, "0015")
}

def is_valid_response(response):
    """Check if the response is valid (not empty or just b'')"""
    return response and response != b''

def update_baudrate(channel_id, baud_option=None):
    """Main function to update baudrate that can be called from other modules"""
    # Database Connection to get channel configuration
    db = DatabaseHandler('master.db')
    opposite_master = db.to_dict(
        "SELECT * FROM master WHERE channel_id = ?", (channel_id,))
    sensors_on_channel = db.get_sensors_by_channel(channel_id)
    
    # Get the current baudrate and determine the option
    current_baudrate = opposite_master["baudrate"]
    BAUD_OPTION = BAUDRATE_TO_OPTION.get(current_baudrate, 2)  # Default to 2 (115200) if not found
    
    # Use provided baud_option if available
    if baud_option is not None:
        BAUD_OPTION = baud_option
    
    set_baudrate, baudrate_data = OPTION_TO_BAUDRATE[BAUD_OPTION]

    print(f"Selected baudrate option {BAUD_OPTION} ({set_baudrate})")

    # Get the serial port from the database
    serial_port = opposite_master["serial_port"]
    db.close_connection()

    baudrate_reg = "8080"

    channel = modbus_manager.RS_485_Handler(
        com_port=serial_port, 
        baudrate=current_baudrate,
        bytesize=opposite_master["bytesize"], 
        parity=opposite_master["parity"], 
        stopbits=opposite_master["stopbits"]
    )
    channel.serial_connect()

    # Process sensors
    successful_sensors = []
    for sensor in sensors_on_channel:
        request_string = data_buff.makeByteBuff(
            modbusfunction.write_single_register(
                f"{sensor:02X}", baudrate_reg, baudrate_data)
        )
        print(f"{sensor}: {codecs.encode(request_string, 'hex')}")
        channel.serial_send(request_string)

        time.sleep(0.002)
        channel.serial.flushInput()
        recv_data = channel.serial_receive(10, True)
        print("Reply:", recv_data)

        if is_valid_response(recv_data):
            successful_sensors.append(sensor)
        else:
            print(f"⚠ No valid response from sensor {sensor}, skipping update")

    time.sleep(0.5)

    # Update database for successful sensors
    if successful_sensors:
        db = DatabaseHandler('master.db')
        try:
            conn = db.conn
            cur = conn.cursor()

            for sensor_id in successful_sensors:
                try:
                    cur.execute("""
                        UPDATE sensor_config 
                        SET baudrate = ? 
                        WHERE channel_id = ? AND sensor_id = ?
                        """, 
                        (set_baudrate, channel_id, sensor_id)
                    )
                    print(f"✓ Updated baudrate to {set_baudrate} for sensor {sensor_id}")
                except Exception as e:
                    print(f"✗ Failed to update sensor {sensor_id}: {e}")

            # Update master table
            cur.execute("""
                UPDATE master 
                SET baudrate = ? 
                WHERE channel_id = ?
                """,
                (set_baudrate, channel_id)
            )
            conn.commit()
            return True, f"Baudrate updated to {set_baudrate} for {len(successful_sensors)} sensors"
        except Exception as e:
            return False, f"Database error: {e}"
        finally:
            db.close_connection()
    else:
        return False, "No sensors responded successfully"

if __name__ == "__main__":
    import sys
    channel_id = int(sys.argv[1])
    baud_option = int(sys.argv[2]) if len(sys.argv) > 2 else None
    success, message = update_baudrate(channel_id, baud_option)
    print(message)