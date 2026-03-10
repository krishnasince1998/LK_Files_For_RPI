import csv
import os
import sys
import time
import modbus_manager as manager

from mqtt_manager import MQTT_Handler, MQTT_Topic
import json
import threading
from database_manager import DatabaseHandler
from utility_manager import Convert
from logger import Logger
from tqdm import tqdm
from config import DB_PATH
from datetime import datetime


def check_no_responses(no_res_ids):
    """
    Find if there's a cut in sensor IDs.

    Args:
        no_res_ids (list): List of sensor IDs with no response.

    Returns:
        None. Modifies global variables if a cut is detected.
    """

    global global_alarm_status

    if len(no_res_ids) > 0:
        print("------->CHECKING NO RESPONSES<---------")

        no_res_ids_after_cdc = []

        for no_res_id in no_res_ids:
            if sensor_flags[no_res_id]["cdc"] <= 0:
                no_res_ids_after_cdc.append(no_res_id)
                sensor_flags[no_res_id]["cdc"] = continuous_disconnect_count
            else:
                sensor_flags[no_res_id]["cdc"] -= 1

        if len(no_res_ids_after_cdc) > 0:
            mqtt_client.publish(
                ERROR_LOGS_TOPIC,
                Logger.log(
                    f"No Response {CHANNEL_ID}",
                    f"The sensor did not respond during cycle {cycle}.",
                    "Sensor",
                    no_res_ids_after_cdc,
                ),
            )


def reset_audio_alarm():
    global is_alarm_processing

    mqtt_client.publish(IO_BOARD_TOPIC, f"{CHANNEL_ID + 1}-0")
    is_alarm_processing = False


def process_audio_alarm():
    global is_alarm_processing

    if not is_alarm_processing and global_alarm_status:
        is_alarm_processing = True

        timeout_timer = threading.Timer(alarm_duration, reset_audio_alarm)
        timeout_timer.start()

        mqtt_client.publish(IO_BOARD_TOPIC, f"{CHANNEL_ID + 1}-1")


def extract_sensor_information(data):
    """
    Extracts sensor information from the provided data and updates the sensor query data.

    This function parses the provided data and extracts various sensor parameters such as frame count,
    voltage, temperature, status, alarm status, orientation parameter, intrusion parameter, and
    intrusion parameter details. It updates the sensor query data with the extracted information.

    :param data: The raw data containing sensor information.
    :type data: bytes
    :return: None
    :rtype: None
    """

    global sensor_query_data, sensor_flags

    try:
        alarm_status = False

        sensor_flags[Convert.to_int(data[0:1])]["cdc"] = continuous_disconnect_count

        if data[11:13].hex() == "0000":
            alarm_status = False
            sensor_flags[Convert.to_int(data[0:1])]["cac"] = continuous_alarm_count
        else:
            sensor_flags[Convert.to_int(data[0:1])]["cac"] -= 1

            if sensor_flags[Convert.to_int(data[0:1])]["cac"] <= 0:
                alarm_status = True
                intruded_sensors.append(Convert.to_int(data[0:1]))

                sensor_flags[Convert.to_int(data[0:1])]["cac"] = continuous_alarm_count

        extracted_data = {
            "Frame_count": Convert.to_int(data[3:5]),
            "Voltage": round(Convert.to_int(data[7:9]) * 0.024, 3),
            "Temperature": Convert.to_int(data[9:11]),
            "status": data[11:13].hex(),
            "alarm_status": alarm_status,
        }

        if receive_bytes["bytes"] == 45:
            extracted_data.update(
                {
                    "Orientation_parameter": [
                        Convert.to_int(data[13:15], signed=True),
                        Convert.to_int(data[23:25], signed=True),
                        Convert.to_int(data[33:35], signed=True),
                    ],
                    "Intrusion_parameter_stdd": [
                        Convert.to_float(data[15:19], round_value=3),
                        Convert.to_float(data[25:29], round_value=3),
                        Convert.to_float(data[35:39], round_value=3),
                    ],
                    "Intrusion_parameter_rstdd": [
                        Convert.to_int(data[19:21]),
                        Convert.to_int(data[29:31]),
                        Convert.to_int(data[39:41]),
                    ],
                    "Intrusion_parameter_maxrate": [
                        Convert.to_int(data[21:23]),
                        Convert.to_int(data[31:33]),
                        Convert.to_int(data[41:43]),
                    ],
                }
            )

        sensor_query_data["sensor_data"][Convert.to_int(data[0:1])] = extracted_data

        sensor_query_data["cycle"] = cycle

        logging_thread = threading.Thread(
            target=Logger.save_raw,
            args=(CHANNEL_ID, Convert.to_int(data[0:1]), extracted_data, False),
        )
        logging_thread.start()

        return

    except Exception as e:
        print("Error extracting data:", e)


def query_task():
    """
    Perform sensor data query task.

    This function performs a sensor data query task by sending requests to sensors
    and processing the received data. It sends requests to sensors with IDs ranging
    from 11 to 50, waits for responses, and extracts sensor information if a response
    is received. If no response is received or if there is a CRC error in the received
    data, it logs the error and publishes a message. The function also ensures a minimum
    time delay between queries to avoid overwhelming the system.

    :return: None
    :rtype: None
    """

    global cycle, nores_total, crcs_total

    crc_ids = []
    no_res_ids = []

    serial.serial.flushInput()
    serial.serial.flushOutput()

    start_time = time.time()
    cycle += 1

    for sensor_id in list(sensor_flags.keys()):
        serial.serial.flushInput()
        serial.serial.flushOutput()

        time.sleep(0.005)

        sensor_id_hex = format(sensor_id, "02X")
        request_string = data_buffer.makeByteBuff(
            modbus_function.read_sensor_data(
                sensor_id_hex, "8500", receive_bytes["quantity_to_read"]
            )
        )

        serial.serial_send(request_string)

        recv_data = serial.serial_receive(receive_bytes["bytes"], True)

        if recv_data == b"" or recv_data is None:
            sensor_query_data["sensor_data"][sensor_id] = 0
            print(
                "No response received for sensor:", recv_data, sensor_id_hex, sensor_id
            )
            no_res_ids.append(sensor_id)

            logging_thread = threading.Thread(
                target=Logger.save_raw, args=(CHANNEL_ID, sensor_id, {}, True)
            )
            logging_thread.start()

        elif data_buffer.crc_check(serial.receive_data):
            try:
                extract = threading.Thread(
                    target=extract_sensor_information,
                    args=[
                        serial.receive_data,
                    ],
                )
                extract.start()
                print(
                    "Response received for sensor:", recv_data, sensor_id_hex, sensor_id
                )
            except Exception as e:
                print("Error extracting data for sensor:", sensor_id, e)
        else:
            print("CRC Error for sensor:", recv_data, sensor_id_hex, sensor_id)
            crc_ids.append(sensor_id)

    end_time = time.time() - start_time

    if end_time < 1:
        time.sleep(1 - end_time)

    print(
        "\n\n\t\t\tquery_task completed...... cycle:",
        cycle,
        "time-taken:",
        end_time,
        "nores:",
        len(no_res_ids),
        "crcs:",
        len(crc_ids),
    )

    nores_total += len(no_res_ids)
    crcs_total += len(crc_ids)

    print("\t\t\tnores_total:", nores_total, "crcs_total:", crcs_total, "\n\n")

    if len(crc_ids) > 0:
        mqtt_client.publish(
            WARN_LOGS_TOPIC,
            Logger.log(
                "CRC Warning",
                f"CRC didn't matched for sensor did not respond during cycle {cycle}.",
                "Sensor",
                crc_ids,
            ),
        )

    check_no_resp = threading.Thread(target=check_no_responses, args=(no_res_ids,))
    check_no_resp.start()


def main():
    """
    Main function to manage system communication.

    This function serves as the main entry point for managing system communication. It handles both TCP and serial
    communication modes. When TCP communication is active, it listens for incoming messages from the client and
    processes them accordingly. If the client requests a restart of communication or disconnects, the function
    switches to serial communication mode and attempts to establish a TCP connection. It continuously checks for
    synchronization with the master device and handles various system states, such as synchronization, socket
    disconnection, and master device downtime.

    :return: None
    :rtype: None
    """

    global global_alarm_status

    mqtt_client.publish(
        INFO_LOGS_TOPIC,
        Logger.log(
            "Non Redundant Mode",
            "System is running in Non Redundant Mode",
            "Master Channel",
            [CHANNEL_ID],
        ),
    )

    try:
        print("--------------> SERIAL PROCESS STARTED <--------------")
        mqtt_client.publish(
            INFO_LOGS_TOPIC,
            Logger.log(
                "Serial Process",
                "Communication started using serial",
                "Master Channel",
                [CHANNEL_ID],
            ),
        )

        while True:
            global_alarm_status = False
            intruded_sensors.clear()
            query_task()

            mqtt_client.publish(SENSOR_DATA_TOPIC, json.dumps(sensor_query_data))

            if len(intruded_sensors) > 0:
                global_alarm_status = True
                mqtt_client.publish(
                    FATAL_LOGS_TOPIC,
                    Logger.log(
                        f"Intrusion {CHANNEL_ID}",
                        "Intrusion occurred at sensors",
                        "Sensor",
                        intruded_sensors,
                    ),
                )

            process_audio_alarm()

    except Exception as e:
        print("Error:", e)


if __name__ == "__main__":
    """
    Main script entry point.

    This script initializes the necessary parameters and components for system operation. It establishes database
    connections, sets up MQTT communication, configures serial communication, and initializes logging. It then starts
    the main loop of the system, where it continually checks and manages system communication and synchronization.

    :return: None
    :rtype: None
    """

    CHANNEL_ID = int(sys.argv[1])

    if not os.path.exists(DB_PATH):
        print(f"Database file '{DB_PATH}' doesn't exists.")
        exit(0)

    db = DatabaseHandler(DB_PATH)
    my_config = db.to_dict("SELECT * FROM my_config")
    channel = db.to_dict("SELECT * FROM master WHERE channel_id = ?", (CHANNEL_ID,))

    serial_address = channel["serial_port"]

    continuous_disconnect_count = my_config["continuous_disconnect_count"]
    continuous_alarm_count = my_config["continuous_alarm_count"]

    sensor_flags = db.get_sensors_by_channel(
        channel_id=CHANNEL_ID,
        cac=continuous_alarm_count,
        cdc=continuous_disconnect_count,
        flags=True,
    )

    if channel["channel_status"] == False or None:
        db.close_connection()
        print("Channel is Turned OFF")
        exit(0)

    if len(list(sensor_flags.keys())) == 0:
        db.close_connection()
        print("Add sensors to poll")
        exit(0)

    print(f"continuous_disconnect_count: {continuous_disconnect_count}")
    print(f"continuous_alarm_count: {continuous_alarm_count}")

    relay = db.to_dict("SELECT * FROM relay")

    sensor_flags = db.get_sensors_by_channel(
        channel_id=CHANNEL_ID,
        cac=continuous_alarm_count,
        cdc=continuous_disconnect_count,
        flags=True,
    )

    MASTER_ID = my_config["id"]
    host_address = "0.0.0.0"
    tcp_port = my_config[f"tcp_port_{CHANNEL_ID}"]

    mqtt_client_id, mqtt_port = (
        f"client_{my_config['id']}_{CHANNEL_ID}",
        my_config["mqtt_port"],
    )

    try:
        log_backup_days = int(my_config.get("log_backup_days", 0) or 0)
    except Exception:
        log_backup_days = 0

    # Set topics based on channel ID
    SENSOR_DATA_TOPIC = (
        MQTT_Topic.Kore.CHANNEL1 if CHANNEL_ID == 1 else MQTT_Topic.Kore.CHANNEL2
    )
    REDUNDANCY_FLAGS_TOPIC = (
        MQTT_Topic.Kore.FLAGS1 if CHANNEL_ID == 1 else MQTT_Topic.Kore.FLAGS2
    )
    INFO_LOGS_TOPIC = MQTT_Topic.Logs.INFO
    WARN_LOGS_TOPIC = MQTT_Topic.Logs.WARNING
    ERROR_LOGS_TOPIC = MQTT_Topic.Logs.ERROR
    FATAL_LOGS_TOPIC = MQTT_Topic.Logs.FATAL

    IO_BOARD_TOPIC = MQTT_Topic.IOboard.RELAY

    serial = manager.RS_485_Handler(
        serial_address, channel["baudrate"], 8, "N", 2, 0.002
    )
    serial.serial_connect()

    mqtt_client = MQTT_Handler(
        host_address, mqtt_port, "a1fence", "A1Fence@123", mqtt_client_id
    )
    mqtt_client.connect()

    data_buffer = manager.data_buffer_manager()
    modbus_function = manager.Sensor_function()

    cycle = 0

    TIMEOUT = 0.002

    sensor_query_data = {
        "sensor_data": {idx: 0 for idx in list(sensor_flags.keys())},
        "cycle": 0,
    }

    intruded_sensors = []

    for i in tqdm(range(relay["power_down_time"]), desc="Powering Down"):
        time.sleep(1)

    mqtt_client.publish(IO_BOARD_TOPIC, f"{CHANNEL_ID - 1}-0")
    print("")

    for i in tqdm(range(relay["power_up_time"]), desc="Powering Up  "):
        time.sleep(1)

    mqtt_client.publish(IO_BOARD_TOPIC, f"{CHANNEL_ID - 1}-1")

    alarm_duration = my_config["alarm_duration"]

    is_alarm_processing = False
    global_alarm_status = False

    byteoption = my_config[f"byteoption"]

    receive_bytes = {
        "bytes": 15 if byteoption == 1 else 45,
        "quantity_to_read": "0005" if byteoption == 1 else "0014",
    }

    db.close_connection()

    nores_total = 0
    crcs_total = 0

    main()
