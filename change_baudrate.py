import codecs
import sys
import time
import modbus_manager
from database_manager import DatabaseHandler

data_buff = modbus_manager.data_buffer_manager()
modbusfunction = modbus_manager.Sensor_function()


def main():
    for sensor in sensors_on_channel:
        request_string = data_buff.makeByteBuff(
            modbusfunction.write_single_register(
                f"{sensor:02X}", baudrate_reg, baudrate_data)
        )
        print(f"{sensor}: {codecs.encode(request_string, 'hex')}")
        channel.serial_send(request_string)

        time.sleep(0.004)

        channel.serial.flushInput()
        recv_data = channel.serial_receive(10, True)
        print("Reply:", recv_data)

    time.sleep(0.5)


if __name__ == "__main__":
    baudrate_map = {
        1: (230400, "0001"),
        2: (115200, "0003"),
        3: (76800, "0005"),
        4: (57600, "0007"),
        5: (38400, "0011"),
        6: (28800, "0015")
    }

    CHANNEL_ID = int(sys.argv[1])
    BAUD_OPTION = int(sys.argv[2])
    set_baudrate, baudrate_data = baudrate_map[BAUD_OPTION]

    # Database Connection to get channel configuration and sensors
    db = DatabaseHandler('master.db')
    
    # Get channel configuration
    opposite_master = db.to_dict(
        "SELECT * FROM master WHERE channel_id = ?", (CHANNEL_ID,))
    
    # Get all sensor IDs for this channel from sensor_config table
    sensors_on_channel = db.get_sensors_by_channel(CHANNEL_ID)
    
    # Get the serial port from the database
    serial_port = opposite_master["serial_port"]
    db.close_connection()

    baudrate_reg = "8080"

    # Initialize modbus connection
    channel = modbus_manager.RS_485_Handler(
        com_port=serial_port, 
        baudrate=opposite_master["baudrate"], 
        bytesize=opposite_master["bytesize"], 
        parity=opposite_master["parity"],  # Fixed typo from "parity"
        stopbits=opposite_master["stopbits"]
    )
    channel.serial_connect()

    # Change baudrate on physical sensors
    main()

    # Update baudrate in database for each sensor
    db = DatabaseHandler('master.db')
    try:
        conn = db.conn
        cur = conn.cursor()

        for sensor_id in sensors_on_channel:
            try:
                # Update baudrate in sensor_config table
                cur.execute(
                    "UPDATE sensor_config SET baudrate = ? WHERE sensor_id = ? AND channel_id = ?",
                    (set_baudrate, sensor_id, CHANNEL_ID)
                )
                print(f"✓ Updated baudrate to {set_baudrate} for sensor {sensor_id}")
            except Exception as e:
                print(f"✗ Failed to update sensor {sensor_id}: {e}")

        conn.commit()
        print("✓ All baudrate updates committed to database")
    except Exception as e:
        print(f"⚠ Database error: {e}")
        if conn:
            conn.rollback()
            print("⚠ Changes rolled back due to error")
    finally:
        db.close_connection()