import csv
import os
import socket
import sys
import time
from datetime import datetime
import json
import threading
from tqdm import tqdm

from mqtt_manager import MQTT_Handler, MQTT_Topic
import modbus_manager as manager
from database_manager import DatabaseHandler
from utility_manager import Convert, Network
from logger import Logger
from config import DB_PATH


def find_cut(no_res_ids):
    """
    Find if there's a cut in sensor IDs.

    Args:
        no_res_ids (list): List of sensor IDs with no response.

    Returns:
        None. Modifies global variables if a cut is detected.
    """

    global continuous_cut_count, is_cut, global_alarm_status, cut_sensors_length, did_master_responded

    if len(no_res_ids) > 0:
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
                    f"No Response at Channel Id: {CHANNEL_ID}",
                    f"The sensor did not respond during cycle {cycle}.",
                    "Sensor",
                    no_res_ids_after_cdc,
                ),
            )

        print(no_res_ids_after_cdc)

        if not did_master_responded and len(no_res_ids_after_cdc) > 0:
            print("------->CHECKING CUT DETECTION<---------")

            if (
                no_res_ids_after_cdc[0] == list(sensor_flags.keys())[0]
                or no_res_ids_after_cdc[-1] == list(sensor_flags.keys())[-1]
            ):
                if len(no_res_ids_after_cdc) > 1:  # CHECK SEQUENCE IF GREATER THAN 1
                    for no_res_id in no_res_ids_after_cdc:
                        if no_res_id != list(sensor_flags.keys())[-1]:
                            if no_res_id != list(sensor_flags.keys())[-1]:
                                if (
                                    sensor_flags[no_res_id]["cdc"]
                                    <= 0
                                    != sensor_flags[no_res_id + 1]["cdc"]
                                    <= 0
                                ):
                                    return

                if len(no_res_ids_after_cdc) != cut_sensors_length:
                    print("------->CUT DETECTION - RESET<---------")
                    is_cut = False
                    global_alarm_status = False
                    cut_sensors_length = len(no_res_ids_after_cdc)

                # continuous_cut_count -= 1

                # if continuous_cut_count == 0 and not is_cut:
                if not is_cut:
                    print("------->CUT DETECTED<---------")
                    is_cut = True
                    global_alarm_status = True
                    mqtt_client.publish(
                        WARN_LOGS_TOPIC,
                        Logger.log(
                            "Cut detected",
                            f"Cut detected at sensor.",
                            "Sensor",
                            [
                                (
                                    no_res_ids_after_cdc[0]
                                    if CHANNEL_ID == 1
                                    else no_res_ids_after_cdc[-1]
                                )
                            ],
                        ),
                    )

                    # continuous_cut_count = my_config["continuous_disconnect_count"]
            else:
                return
        # else:
        #     continuous_cut_count = my_config["continuous_disconnect_count"]
        #     return

    elif len(no_res_ids) != cut_sensors_length and (
        did_master_responded or not socket_connected
    ):
        is_cut = False
        cut_sensors_length = 0
        mqtt_client.publish(
            WARN_LOGS_TOPIC,
            Logger.log(
                "Cut Resolved",
                f"Resolution of cut is detected at sensor.",
                "Master Channel",
                [CHANNEL_ID],
            ),
        )
        # continuous_cut_count = my_config["continuous_disconnect_count"]
        print("------->CUT RESOLVED<---------")

    else:
        is_cut = False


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
        args=(
            CHANNEL_ID,
            Convert.to_int(data[0:1]),
            extracted_data,
        ),
    )
    logging_thread.start()

    return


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
    global cycle, nores_total, crcs_total, receive_bytes

    crc_ids = []
    no_res_ids = []

    serial.serial.flushInput()
    serial.serial.flushOutput()

    start_time = time.time()
    cycle += 1

    time.sleep(TIMEOUT)

    for sensor_id in list(sensor_flags.keys()):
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
            print("No response received for sensor:", sensor_id_hex, sensor_id)
            no_res_ids.append(sensor_id)

        elif data_buffer.crc_check(serial.receive_data):
            extract = threading.Thread(
                target=extract_sensor_information,
                args=[
                    serial.receive_data,
                ],
            )
            extract.start()
            print("Response received for sensor:", recv_data, sensor_id_hex, sensor_id)

        else:
            print("CRC Error for sensor:", recv_data, sensor_id_hex, sensor_id)
            crc_ids.append(sensor_id)

        time.sleep(TIMEOUT)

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

    if not opp_master_down:
        send_query()

    check_cut = threading.Thread(target=find_cut, args=(no_res_ids,))
    check_cut.start()


def send_query():
    """
    Perform a query operation and check synchronization.

    This function sends a query and checks synchronization. It sends a request to check synchronization
    using the `check_sync` function and receives a response. If the socket is not connected and the received
    data matches the expected response, it resets the out-of-sync and master-down counters. If the received
    data does not match, it decrements the out-of-sync and master-down counters and logs the retries. If the
    out-of-sync counter reaches 0, it sets the out-of-sync flag. If the master-down counter reaches 0, it
    sets the opposite-master-down flag. If the socket is connected, the function breaks the loop.

    :return: None
    :rtype: None
    """

    global sync_register_data, opp_master_down, socket_connected, out_of_sync, out_of_sync_counter, master_down_counter, did_master_responded

    def check_sync():
        """
        Check synchronization with the master device.

        This function sends a request to check synchronization with the master device. It constructs a request
        string using the OP_SERIAL_MASTER_ID, "6000", and "0001" parameters and sends it over the serial port.
        It then waits for a response of length 8 bytes and returns the received data.

        :return: The received data.
        :rtype: bytes
        """

        request_string = data_buffer.makeByteBuff(
            modbus_function.write_single_register(OP_SERIAL_MASTER_ID, "6000", "0001")
        )
        print("Request:", request_string)
        # serial.serial.flushOutput()

        serial.serial_send(request_string)

        time.sleep(0.002)

        serial.serial.flushInput()

        return serial.serial_receive(8, False)

    time.sleep(TIMEOUT)

    while True:
        recv_data = check_sync()
        print("Resp:", recv_data)

        if recv_data == data_buffer.makeByteBuff(
            modbus_function.write_single_register(OP_SERIAL_MASTER_ID, "6000", "0001")
        ):
            out_of_sync_counter = int(my_config["out_of_sync"])
            master_down_counter = int(my_config["master_down"])

            out_of_sync = False
            opp_master_down = False
            did_master_responded = True

            print("query:break")
            break

        elif out_of_sync_counter == 0:
            out_of_sync = True
            print("Out of Sync:break")
            out_of_sync_counter = 0
            break

        elif not socket_connected and master_down_counter == 0:
            if not opp_master_down:
                mqtt_client.publish(
                    FATAL_LOGS_TOPIC,
                    Logger.log(
                        "Master Down",
                        "Peer master stopped responding",
                        "Master",
                        [opposite_master["id"]],
                    ),
                )
            opp_master_down = True
            print("Opposite master down:break")

            master_down_counter = 0
            out_of_sync_counter = 0
            break

        else:
            out_of_sync_counter -= 1
            master_down_counter -= 1
            did_master_responded = False
            print(
                f"--------------> {out_of_sync_counter} | {master_down_counter} <--------------"
            )


def read_with_timeout(serial_port, timeout):
    """
    Read data from the serial port with a timeout.

    This function reads data from the specified serial port with a timeout. It continuously checks for
    incoming data within the specified timeout period. If data is available within the timeout, it reads
    and returns the data. If no data is available within the timeout, it returns an empty byte string.

    :param serial_port: The serial port object to read from.
    :type serial_port: Serial
    :param timeout: The timeout value in seconds.
    :type timeout: float
    :return: The received data, or an empty byte string if no data is received within the timeout.
    :rtype: bytes
    """

    start_time = time.time()
    while time.time() - start_time < timeout:
        if serial_port.in_waiting():
            return serial_port.serial_receive(serial_port.in_waiting())
    return b""  # Return an empty byte string if no data is available within the timeout


def serial_reader():
    """
    Continuously read data from the serial port and handle synchronization.

    This function continuously reads data from the serial port and handles synchronization logic
    based on the received data. If the socket is not connected, it reads data from the serial port
    and buffers it until a complete response is received. It then checks for synchronization based
    on the received response. If synchronization is achieved, it updates the `sync_register_data`
    variable and breaks the loop. If the listener timeout is exceeded, it logs a timeout error and
    sets the `opp_master_down` flag.

    :return: None
    :rtype: None
    """

    global sync_register_data, opp_master_down

    buffer = bytearray()  # Initialize an empty buffer

    listener_time = time.time()

    while True:
        data = read_with_timeout(serial, 0.002)
        if data:
            buffer += data
            start_time = time.time()
            while time.time() - start_time < 0.002:  # Wait for the response to complete
                if serial.in_waiting():
                    buffer += serial.serial_receive(serial.in_waiting())
                    start_time = time.time()  # Reset the timeout

            # At this point, buffer should contain a complete response
            if buffer:
                if len(buffer) == 8 or len(buffer) == 45:
                    print("y:", buffer.hex())
                    if data_buffer.crc_check(buffer):
                        if buffer == (
                            data_buffer.makeByteBuff(
                                modbus_function.write_single_register(
                                    MY_SERIAL_MASTER_ID, "6000", "0001"
                                )
                            )
                        ):
                            if buffer[0] == Convert.hex_to_int(MY_SERIAL_MASTER_ID):
                                if buffer[1] == 6:
                                    if buffer[2:4].hex() == "6000":
                                        sync_register_data = Convert.to_int(buffer[4:6])

                                        serial.serial_send(
                                            data_buffer.makeByteBuff(
                                                modbus_function.write_single_register(
                                                    MY_SERIAL_MASTER_ID, "6000", "0001"
                                                )
                                            )
                                        )
                                        time.sleep(0.0015)
                                        print("listener:break")
                                        break
                else:
                    print("x:", buffer.hex())
                    pass
            buffer = bytearray()  # Reset the buffer for the next message

        elif time.time() - listener_time > 2.1:
            print("--------------> Listener Timeout <--------------")
            if not socket_connected:
                opp_master_down = True
            break

        else:
            start_time = time.time()
            while time.time() - start_time < TIMEOUT:  # Wait for the next query
                if serial.in_waiting():
                    break


def establish_tcp_connection():
    """
    Re-establish TCP connection with the server.

    This function attempts to re-establish a TCP connection with the server. It creates a new server socket
    and listens for incoming connections. Once a client connection is established, it sends a restart
    signal to the client and closes the connection. It then closes the server socket and sets the `socket_connected`
    flag to True.

    :return: None
    :rtype: None
    """

    global socket_connected, opp_master_down

    print("Re-establishing connection")
    server = socket.create_server((host_address, tcp_port))
    server.listen(1)
    time.sleep(1.5)

    while True:
        if not socket_connected:
            try:
                print("Reconnecting to server")
                client = socket.create_connection((client_address, port))
                connection, connection_address = server.accept()
                print("Connection from", connection_address)

                client.send("restart:communication".encode("utf-8"))
                print(
                    "\t\t\tmessage sent to server:",
                    "restart:communication",
                    datetime.now(),
                )

                mqtt_client.publish(
                    WARN_LOGS_TOPIC,
                    Logger.log(
                        "Restarted TCP Communication",
                        "Sent action to restart communication to peer master",
                        "Master",
                        [my_config["id"]],
                    ),
                )

                threading.Thread(target=check_network).start()  # NETWORK CHECK

                client.close()
                connection.close()
                server.close()

                socket_connected = True
                opp_master_down = False

                break

            except Exception as e:
                print("Error while reconnecting to TCP server:", e)
                time.sleep(0.25)
                continue

    return None


def check_network():
    if Network.ping_sm(vms_address):
        mqtt_client.publish(
            REDUNDANCY_FLAGS_TOPIC,
            Logger.flag(
                cut=is_cut,
                network=Network.ping_sm(client_address),
                master_down=opp_master_down,
            ),
        )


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

    global sync_register_data, socket_connected, out_of_sync, global_alarm_status, out_of_sync_counter, master_down_counter, opp_master_down, did_master_responded

    mqtt_client.publish(
        INFO_LOGS_TOPIC,
        Logger.log(
            "Redundant Mode",
            "System is running in Redundant Mode",
            "Master Channel",
            [CHANNEL_ID],
        ),
    )

    server, client, connection = None, None, None

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM):
        conn_wait_time = time.time()

        while True:
            print("--------------> Starting Communication <--------------")
            server = socket.create_server((host_address, tcp_port))
            server.listen(1)
            server.settimeout(1.5)

            try:
                if time.time() - conn_wait_time > 5:
                    raise socket.timeout

                client = socket.create_connection((client_address, port))
                connection, connection_address = server.accept()
                print("Connection from", connection_address)
                connection.settimeout(2)

                socket_process = False

                # serial.serial.flushInput()
                # serial.serial.flushOutput()

                print("--------------> TCP PROCESS STARTED <--------------")

                mqtt_client.publish(
                    INFO_LOGS_TOPIC,
                    Logger.log(
                        "Master Online",
                        "Master is ready to communicate",
                        "Master Channel",
                        [CHANNEL_ID],
                    ),
                )

                mqtt_client.publish(
                    INFO_LOGS_TOPIC,
                    Logger.log(
                        "TCP Process",
                        "Communication started using TCP Socket",
                        "Master Channel",
                        [CHANNEL_ID],
                    ),
                )

                out_of_sync_counter = int(my_config["out_of_sync"])
                master_down_counter = int(my_config["master_down"])
                LISTENER_TIMEOUT = int(my_config["listener_timeout"])

                out_of_sync = False
                opp_master_down = False
                socket_connected = True

                while True:
                    if not socket_process:
                        if CHANNEL_ID == 1:
                            socket_process = True
                            query_task()
                            client.send("query:ended".encode("utf-8"))
                            print(
                                "\t\t\tmessage sent to server:",
                                "query:ended",
                                datetime.now(),
                            )
                        else:
                            socket_process = True
                            print("Started Listener")
                            serial_reader()

                    data = connection.recv(1024).decode("utf-8")

                    if data:
                        print("\t\t\tmessage from client:", data, datetime.now())

                        if data == "restart:communication":
                            print(
                                "--------------> Restarting Communication <--------------"
                            )

                            mqtt_client.publish(
                                WARN_LOGS_TOPIC,
                                Logger.log(
                                    "Restarted TCP Communication",
                                    "Communication restarted by peer Master",
                                    "Master",
                                    [opposite_master["id"]],
                                ),
                            )

                            connection.close()
                            client.close()
                            server.close()
                            break

                        elif data == "listener:start":
                            print("Started Listener")
                            serial.serial.flushInput()
                            serial.serial.flushOutput()
                            serial_reader()

                        elif data == "query:ended":
                            # if not is_cut:
                            client.send("listener:start".encode("utf-8"))
                            print(
                                "\t\t\tmessage sent to server:",
                                "listener:start",
                                datetime.now(),
                            )

                            global_alarm_status = False
                            intruded_sensors.clear()
                            query_task()

                            mqtt_client.publish(
                                SENSOR_DATA_TOPIC, json.dumps(sensor_query_data)
                            )

                            # NETWORK CHECK
                            threading.Thread(target=check_network).start()

                            if len(intruded_sensors) > 0:
                                global_alarm_status = True
                                mqtt_client.publish(
                                    FATAL_LOGS_TOPIC,
                                    Logger.log(
                                        f"Intrusion at Channel Id: {CHANNEL_ID}",
                                        "Intrusion occurred at sensors",
                                        "Sensor",
                                        intruded_sensors,
                                    ),
                                )

                            process_audio_alarm()

                            client.send("query:ended".encode("utf-8"))
                            print(
                                "\t\t\tmessage sent to server:",
                                "query:ended",
                                datetime.now(),
                            )

                    else:
                        print("CLIENT DISCONNECTED")
                        mqtt_client.publish(
                            WARN_LOGS_TOPIC,
                            Logger.log(
                                "Peer Master Disconnected",
                                "TCP Communication failed with peer master",
                                "Master",
                                [opposite_master["id"]],
                            ),
                        )
                        time.sleep(0.5)
                        raise socket.timeout

            except socket.timeout:
                socket_connected = False

                if server:
                    server.close()

                if client:
                    client.close()

                if connection:
                    connection.close()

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

                mqtt_client.publish(
                    WARN_LOGS_TOPIC,
                    Logger.log(
                        "Master went offline",
                        "Peer master TCP Process stopped, switched to serial",
                        "Master",
                        [opposite_master["id"]],
                    ),
                )

                serial_process = False

                serial.serial.flushInput()
                serial.serial.flushOutput()

                check_connection = threading.Thread(target=establish_tcp_connection)
                check_connection.start()

                out_of_sync_counter = int(my_config["out_of_sync"])
                master_down_counter = int(my_config["master_down"])
                LISTENER_TIMEOUT = int(my_config["listener_timeout"])

                out_of_sync = False
                opp_master_down = False
                listener_send_opp_down = False

                while True:
                    if socket_connected:
                        print("serial:break")
                        conn_wait_time = time.time()
                        break

                    if opp_master_down:
                        print("In Opp: master down")
                        did_master_responded = False

                        if not listener_send_opp_down and CHANNEL_ID == 2:
                            mqtt_client.publish(
                                FATAL_LOGS_TOPIC,
                                Logger.log(
                                    "Master Down",
                                    "Peer master stopped responding",
                                    "Master",
                                    [opposite_master["id"]],
                                ),
                            )

                            listener_send_opp_down = True

                        global_alarm_status = False
                        intruded_sensors.clear()
                        query_task()

                        serial.serial.flushInput()
                        serial.serial.flushOutput()

                        mqtt_client.publish(
                            SENSOR_DATA_TOPIC, json.dumps(sensor_query_data)
                        )

                        # NETWORK CHECK
                        threading.Thread(target=check_network).start()

                        if len(intruded_sensors) > 0:
                            global_alarm_status = True
                            mqtt_client.publish(
                                FATAL_LOGS_TOPIC,
                                Logger.log(
                                    f"Intrusion at Channel Id: {CHANNEL_ID}",
                                    "Intrusion occurred at sensors",
                                    "Sensor",
                                    intruded_sensors,
                                ),
                            )

                        process_audio_alarm()

                        continue

                    if out_of_sync:
                        print("Got out of sync:break")
                        serial_process = False
                        out_of_sync_counter = int(my_config["out_of_sync"])
                        out_of_sync = False
                        mqtt_client.publish(
                            ERROR_LOGS_TOPIC,
                            Logger.log(
                                "Out of sync",
                                "Peer master has gotten out of sync during serial communication. Retrying again.",
                                "Sensor",
                                intruded_sensors,
                            ),
                        )
                        continue

                    if not serial_process:
                        serial_process = True

                        if CHANNEL_ID == 1:
                            query_task()
                        else:
                            print("Started Listener")
                            serial_reader()

                    else:
                        if sync_register_data == 1:
                            global_alarm_status = False
                            intruded_sensors.clear()
                            query_task()

                            sync_register_data = 0

                            mqtt_client.publish(
                                SENSOR_DATA_TOPIC, json.dumps(sensor_query_data)
                            )

                            # NETWORK CHECK
                            threading.Thread(target=check_network).start()

                            if len(intruded_sensors) > 0:
                                global_alarm_status = True
                                mqtt_client.publish(
                                    FATAL_LOGS_TOPIC,
                                    Logger.log(
                                        f"Intrusion at Channel Id: {CHANNEL_ID}",
                                        "Intrusion occurred at sensors",
                                        "Sensor",
                                        intruded_sensors,
                                    ),
                                )

                            process_audio_alarm()

                        else:
                            print("Started Listener")
                            serial_reader()

            except Exception as e:
                print("Error:", e)
                server.close()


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
    opposite_master = db.to_dict(
        "SELECT * FROM master WHERE channel_id = ?", (CHANNEL_ID,)
    )
    relay = db.to_dict("SELECT * FROM relay")

    MASTER_ID = my_config["id"]
    OPP_MASTER_ID = opposite_master["id"]
    host_address = "0.0.0.0"
    tcp_port = my_config[f"tcp_port_{CHANNEL_ID}"]
    byteoption = my_config["byteoption"]
    try:
        log_backup_days = int(my_config.get("log_backup_days", 0) or 0)
    except Exception:
        log_backup_days = 0

    continuous_disconnect_count = my_config["continuous_disconnect_count"]
    continuous_cut_count = my_config["continuous_cut_count"]
    continuous_alarm_count = my_config["continuous_alarm_count"]

    sensor_flags = db.get_sensors_by_channel(
        channel_id=CHANNEL_ID,
        cac=continuous_alarm_count,
        cdc=continuous_disconnect_count,
        flags=True,
    )

    if opposite_master["channel_status"] == False or None:
        db.close_connection()
        print("Channel is Turned OFF")
        exit(0)

    if OPP_MASTER_ID == 0 or None:
        db.close_connection()
        print("No Opposite Master Found")
        exit(0)

    if len(list(sensor_flags.keys())) == 0:
        db.close_connection()
        print("Add sensors to poll")
        exit(0)

    client_address, port = opposite_master["ip_address"], opposite_master["tcp_port"]
    vms_address = my_config["vms_address"]
    mqtt_client_id, mqtt_port = (
        f"client_{my_config['id']}_{CHANNEL_ID}",
        my_config["mqtt_port"],
    )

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

    serial_address = opposite_master["serial_port"]
    MY_SERIAL_MASTER_ID, OP_SERIAL_MASTER_ID = (
        ("79", "7A") if CHANNEL_ID == 1 else ("7A", "79")
    )

    out_of_sync_counter, master_down_counter, LISTENER_TIMEOUT = (
        int(my_config["out_of_sync"]),
        int(my_config["master_down"]),
        int(my_config["listener_timeout"]),
    )

    serial = manager.RS_485_Handler(
        serial_address,
        opposite_master["baudrate"],
        opposite_master["bytesize"],
        opposite_master["parity"],
        opposite_master["stopbits"],
        buffer_clear_time=0.002,
    )
    serial.serial_connect()

    mqtt_client = MQTT_Handler(
        host_address, mqtt_port, "a1fence", "A1Fence@123", mqtt_client_id
    )
    mqtt_client.connect()

    data_buffer = manager.data_buffer_manager()
    modbus_function = manager.Sensor_function()

    cycle = 0

    sync_register_data = 0
    socket_connected = False

    out_of_sync = False
    opp_master_down = False
    is_cut = False
    did_master_responded = False

    TIMEOUT = 0.005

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
    cut_sensors_length = 0

    is_alarm_processing = False
    global_alarm_status = False

    receive_bytes = {
        "bytes": 15 if byteoption == 1 else 45,
        "quantity_to_read": "0005" if byteoption == 1 else "0014",
    }

    print("receive_bytes: ", receive_bytes)

    db.close_connection()

    nores_total = 0
    crcs_total = 0

    print(MY_SERIAL_MASTER_ID, OP_SERIAL_MASTER_ID)

    time.sleep(2)

    main()
