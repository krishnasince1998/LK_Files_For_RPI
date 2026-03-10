import modbus_manager

import utility_manager
import time
import json
from database_manager import DatabaseHandler
from mqtt_manager import MQTT_Handler, MQTT_Topic
import threading
import time
import queue
from typing import Literal
from config import DB_PATH


db = DatabaseHandler(DB_PATH)
relay = db.to_dict("SELECT * FROM relay")
my_config = db.to_dict("SELECT * FROM my_config")

# input-output relay functionality
relay_triggers = {}

for i in range(1, 9):  # input_id from 1 to 8
    row = db.to_dict("SELECT * FROM relay_trigger WHERE input_id = ?", (i,))
    if row:
        relay_triggers[i] = row

db.close_connection()

RELAY_BOARD_ID = "01"  # format(relay["id"],"02X")

ip_address = "0.0.0.0"
mqtt_port = my_config["mqtt_port"]
mqtt_client_id = f"Relay_{my_config['id']}"
input_relay = relay["input_relay"]

current_mode = "read"

print("topic", MQTT_Topic.IOboard.RELAY)
print("mqtt client id", relay["serial_port"])
print(
    "serial port",
)
print("baudrate", relay["baudrate"])
print("input_relay : ", relay["input_relay"])
print(relay_triggers)

json_old = {}  # for input
for i in range(1, 9):
    json_old[str(i)] = relay[f"in{i}"]


class Hardware_Control:
    """
    The Hardware_Control class provides methods for controlling hardware components.

    Methods
    -------
    __init__()
        Initializes a thread lock for synchronization and a queue for managing thread-safe task operations.

    turn_on_channels(relay, state ,max_retrials = 3)
        Turn on the specified relay channel.

        :param relay: The index of the relay channel to turn on.
        :type relay: int
        :param state: The desired state of the relay channel (True for on, False for off).
        :type state: bool
        :param max_retrials: Number of retries for any command failed
        :type state: int

    turn_off_channels(relay, state ,max_retrials = 3)
        Turn off the specified relay channel.

        :param relay: The index of the relay channel to turn off.
        :type relay: int
        :param state: The desired state of the relay channel (True for on, False for off).
        :type state: bool
        :param max_retrials: Number of retries for any command failed
        :type state: int

    get_input_states(self)
        To get the state of All Digital Input per second and store it in database also publish it on MQTT.

    update_variable(topic, value)
        Add the operation to the queue.
        it will call the process_queue()

        :param topic: The topic on which the message is received.
        :type topic: str
        :param value: The value received in the message.
        :type value: str

    process_queue()
        Callback function to update the variable based on received message.
        This function is called when a message is received on a specified topic.
        Also store updated value in database.
    """

    def __init__(self):
        self.lock = threading.Lock()  # for shared state updates
        self.serial_lock = threading.Lock()  # dedicated serial mutex
        self.operation_queue = queue.Queue()

        # To store relay states if needed
        self.relay_states = {i: 0 for i in range(0, 8)}
        self.digital_input_states = {i: 0 for i in range(0, 8)}

        self.jobs = []  # IMPORTANT: required for scheduling
        self._setup_jobs()
        # Start job runner thread
        threading.Thread(target=self._job_loop, daemon=True).start()

    def _publish_relay_status(self):
        """Publishes the merged relay and digital input status to MQTT"""
        try:
            merged_data = {
                "r": [self.relay_states[i] for i in range(8)],
                "i": [self.digital_input_states[i] for i in range(8)],
            }

            mqtt_client.publish(MQTT_Topic.IOboard.IO_STATUS, json.dumps(merged_data))

        except Exception as e:
            import traceback

            traceback.print_exc()

    def _setup_jobs(self):
        """Setup recurring jobs"""
        self.add_recurring_job("publish_relay_status", self._publish_relay_status, 1)

    def _job_loop(self):
        while True:
            try:
                self.run_recurring_jobs()
            except:
                pass
            time.sleep(0.1)

    def add_recurring_job(self, name, func, interval):
        """Register a repeating job"""
        self.jobs.append(
            {"name": name, "func": func, "interval": interval, "last_run": time.time()}
        )

    def run_recurring_jobs(self):
        """Execute jobs if their interval has passed"""
        now = time.time()
        for job in self.jobs:
            if now - job["last_run"] >= job["interval"]:
                job["func"]()  # run the job
                job["last_run"] = now

    def set_relay_state(self, relay_id: int, state: Literal[0, 1]) -> None:
        """Sets the relay state for the given relay ID"""
        relay_id = relay_id - 1
        self.relay_states[relay_id] = state

    def set_digital_input_state(self, input_id: int, state: Literal[0, 1]) -> None:
        """Sets the digital input state for the given input ID"""
        input_id = input_id - 1
        self.digital_input_states[input_id] = state

    def _serial_transaction(self, query_bytes, expected_len, timeout=0.35):
        """
        Atomically send a query and wait for a response (with CRC check).
        Returns the received bytes (raw) on success, or None on timeout/CRC fail.
        """
        with self.serial_lock:
            try:
                serial.serial.flushInput()
                serial.serial.flushOutput()
            except Exception:
                pass

            serial.serial_send(query_bytes)
            # small pause to allow device to respond
            start = time.time()
            while True:
                # Use the serial layer's receive function (it may block/time out internally)
                recv = serial.serial_receive(expected_len, True)
                # If serial layer returns None or b'', treat as no-data
                if recv is None or recv == b"":
                    if time.time() - start >= timeout:
                        return None
                    # short sleep then loop to let serial layer gather data
                    time.sleep(0.01)
                    continue

                # check CRC using data_buff and serial.receive_data if your library expects that
                try:
                    if data_buff.crc_check(serial.receive_data):
                        return recv
                    else:
                        # Received something but CRC corrupted
                        return None
                except Exception:
                    # If crc_check raises, treat as failure
                    return None

    def turn_on_channels(self, relay, state, max_retrials=3):
        """
        Turn on the specified relay channel with the given state.

        :param relay: The relay channel number.
        :type relay: int
        :param state: The state to set (True for ON, False for OFF).
        :type state: int
        :return: None
        :rtype: None
        """
        retries = 0
        while retries < max_retrials:
            try:
                read_query = data_buff.makeByteBuff(read_relays_state(RELAY_BOARD_ID))
                recv = self._serial_transaction(read_query, expected_len=6, timeout=0.4)
                if not recv:
                    retries += 1
                    mqtt_log_push(
                        MQTT_Topic.Logs.WARNING,
                        "Error retrying",
                        "no reply for read_relays_state",
                        "Relay",
                        relay,
                    )
                    time.sleep(0.05 * retries)
                    continue

                # extract current byte (same as before)
                current_byte = serial.receive_data[3]
                new_state_val = current_byte | (1 << relay)
                new_state_hex = hex(new_state_val).split("x")[1].zfill(2).upper()

                control_query = data_buff.makeByteBuff(
                    control_relay(RELAY_BOARD_ID, new_state_hex)
                )
                recv2 = self._serial_transaction(
                    control_query, expected_len=12, timeout=0.5
                )
                if not recv2:
                    retries += 1
                    mqtt_log_push(
                        MQTT_Topic.Logs.WARNING,
                        "Error retrying",
                        "no reply for control_relay",
                        "Relay",
                        relay,
                    )
                    time.sleep(0.05 * retries)
                    continue

                # Success — update state and return
                mqtt_log_push(
                    MQTT_Topic.Logs.INFO,
                    "Relay Update",
                    "turn on the relay channel",
                    "Relay",
                    relay,
                )
                self.set_relay_state(relay + 1, 1)
                return

            except Exception as e:
                print(f"turn_on_channels exception: {e}")
                retries += 1
                time.sleep(0.05 * retries)

        mqtt_log_push(
            MQTT_Topic.Logs.ERROR,
            "Error",
            "Max retries reached. Unable to complete the operation.",
            "Relay",
            relay,
        )
        print(
            "Max retries reached. Unable to complete the operation in turn_on_channels."
        )

    def turn_off_channels(self, relay, max_retrials=3):
        """
        Turn off the specified relay channel with the given state.

        :param int relay: The relay channel number.
        :return: None
        :rtype: None
        """
        retries = 0
        while retries < max_retrials:
            try:
                read_query = data_buff.makeByteBuff(read_relays_state(RELAY_BOARD_ID))
                recv = self._serial_transaction(read_query, expected_len=6, timeout=0.4)
                if not recv:
                    retries += 1
                    mqtt_log_push(
                        MQTT_Topic.Logs.WARNING,
                        "Error retrying",
                        "no reply for read_relays_state",
                        "Relay",
                        relay,
                    )
                    time.sleep(0.05 * retries)
                    continue

                current_byte = serial.receive_data[3]
                new_state_val = current_byte & ~(1 << relay)
                new_state_hex = hex(new_state_val).split("x")[1].zfill(2).upper()

                control_query = data_buff.makeByteBuff(
                    control_relay(RELAY_BOARD_ID, new_state_hex)
                )
                recv2 = self._serial_transaction(
                    control_query, expected_len=12, timeout=0.5
                )
                if not recv2:
                    retries += 1
                    mqtt_log_push(
                        MQTT_Topic.Logs.WARNING,
                        "Error retrying",
                        "no reply for control_relay",
                        "Relay",
                        relay,
                    )
                    time.sleep(0.05 * retries)
                    continue

                mqtt_log_push(
                    MQTT_Topic.Logs.INFO,
                    "Relay Update",
                    "turn off the relay channel",
                    "Relay",
                    relay,
                )
                self.set_relay_state(relay + 1, 0)
                return

            except Exception as e:
                print(f"turn_off_channels exception: {e}")
                retries += 1
                time.sleep(0.05 * retries)

        mqtt_log_push(
            MQTT_Topic.Logs.ERROR,
            "Error",
            "Max retries reached. Unable to complete the operation.",
            "Relay",
            relay,
        )
        print(
            "Max retries reached. Unable to complete the operation in turn_off_channels."
        )

    def get_input_states(self):
        """
        To get the state of All Digital Input per second and store it in database also publish it on MQTT.

        :param relay: The relay channel number.
        :type relay: int
        :param state: The state to set (True for ON, False for OFF).
        :type state: int
        :return: None
        :rtype: None
        """

        if not hasattr(self, "_initial_inputs_updated"):
            self._initial_inputs_updated = False

        while True:
            try:
                query_string = data_buff.makeByteBuff(read_input_state(RELAY_BOARD_ID))
                recv = self._serial_transaction(
                    query_string, expected_len=15, timeout=0.35
                )

                if recv is None:
                    print("ERROR: recv_data is empty or CRC fail")
                    mqtt_log_push(
                        MQTT_Topic.Logs.ERROR,
                        "Input Update",
                        "recv_data empty/CRC fail",
                        "Relay/Input",
                        "N/A",
                    )
                    time.sleep(0.5)
                    continue

                decimal_value = serial.receive_data[3]
                json_data = {}
                change_flag = False

                with self.lock:
                    for i in range(1, 9):
                        json_data[str(i)] = (decimal_value >> (i - 1)) & 1

                        # Initial update only ONCE
                        if not self._initial_inputs_updated:
                            self.set_digital_input_state(i, json_data[str(i)])
                            print(f"INITIAL UPDATE: Input {i} -> {json_data[str(i)]}")

                        # Change detection
                        if json_old[str(i)] != json_data[str(i)]:
                            change_flag = True
                            print(f"CHANGED: Input {i}")
                            json_old[str(i)] = json_data[str(i)]
                            update_input_db(f"in{i}", json_data[str(i)])
                            self.set_digital_input_state(i, json_data[str(i)])

                            # relay trigger logic unchanged
                            if i in relay_triggers:
                                row = relay_triggers[i]
                                expected = (
                                    1 if row["condition"].lower() == "true" else 0
                                )
                                if expected == json_data[str(i)]:
                                    process_audio_alarm(
                                        row["output_id"] - 1, row["duration"]
                                    )

                    # After first loop, block initial update forever
                    self._initial_inputs_updated = True

                # Removed separate input publishing - now handled by _publish_relay_status

            except Exception as e:
                print(f"Exception in get_input_states: {e}")

            time.sleep(0.5)

    # Define a callback function to update the variable
    def update_variable(self, topic, value):
        """
        Add the operation to the queue.
        it will call the process_queue()

         :param topic: The index of the relay channel.
         :type relay: int
         :param state: The desired state of the relay channel (True for on, False for off).
         :type state: bool
        """

        self.operation_queue.put((topic, value))

    def process_queue(self):
        """
        Callback function to update the variable based on received message.
        This function is called when a message is received on a specified topic.
        Also store updated value in database.
        """

        while True:
            # Block until an operation is available
            topic, value = self.operation_queue.get()
            with self.lock:

                # Update your variable here
                print(f"Received message on topic here '{topic}': {value}")
                time.sleep(0.05)

                if topic == MQTT_Topic.IOboard.RELAY:
                    value = value.split("-")  # Structure Relay-Status
                    if value[1] == "1":
                        if 0 <= int(value[0]) <= 7:
                            relay_board.turn_on_channels(int(value[0]), int(value[1]))
                    if value[1] == "0":
                        # relay_board.turn_off_channels(int(value[0]), int(value[1]))
                        if 0 <= int(value[0]) <= 7:
                            relay_board.turn_off_channels(int(value[0]))
                    # the channel starts with 0 and column starts with 1
                    key = int(value[0]) + 1
                    update_input_db(f"r{key}", value[1])
                    self.set_relay_state(key, int(value[1]))
                    print("updated relay state in db and mqtt")
            self.operation_queue.task_done()


def update_input_db(key, value):
    """
    Update the database column with boolean value.

        :param key: name of the column.
        :type key: str
        :param value: relay/input is On/Off represented in boolean value.
        :type value: boolean
        :return: None
        :rtype: None
    """
    # Do NOT use the global `db` instance here because it was created on the
    # main thread and has already been closed. SQLite connections are not
    # thread-safe, so each thread must use its own connection.

    local_db = DatabaseHandler(DB_PATH)
    try:
        query = f"UPDATE relay SET {key} = ?;"
        local_db.cursor.execute(query, (value,))
        local_db.conn.commit()
        print(f"{key} updated successfully with value {value} ")
    finally:
        local_db.close_connection()


def mqtt_log_push(Log_topic, title, message, device, id):
    print("here", message)
    log_data = {"title": title, "message": message, "device": device, "id": id}
    mqtt_client.publish(Log_topic, json.dumps(log_data))


def read_relays_state(idx):
    """
    Generate query string to read the state of relay channels.

    :param idx: The index of the relay board.
    :type idx: str
    :return: Query string to read the state of relay channels.
    :rtype: str
    """

    function_code = "01"
    initial_address = "0000"
    command = "0008"

    return idx + function_code + initial_address + command


def control_all_relays(idx, on_all=False):
    """
    Generate control command to turn all relays on or off.

    :param idx: The index of the relay board.
    :type idx: str
    :param on_all: Whether to turn all relays on. Defaults to False.
    :type on_all: bool
    :return: Control command to turn all relays on or off.
    :rtype: str
    """
    idx = idx
    command = "05"
    address = "00FF"
    if on_all:
        data = "FF00"
    else:
        data = "0000"
    return idx + command + address + data


def control_relay(idx, data):
    """
    Generate control command to toggle a specific relay.

    :param idx: The index of the relay board.
    :type idx: str
    :param data: The data representing the state of the relay.
    :type data: str
    :return: Control command to toggle a specific relay.
    :rtype: str
    """
    idx = idx
    command = "0F"
    add_start = "0000"
    add_end = "0008"
    sub_command = "01"
    data = data
    return idx + command + add_start + add_end + sub_command + data


def read_input_state(idx):
    """
    Generate query string to read the state of Digitalinput channels.

    :param idx: The index of the input board.
    :type idx: str
    """

    function_code = "02"
    initial_address = "0000"
    command = "0008"

    return idx + function_code + initial_address + command


def initialize_relay_states_in_db():
    serial.serial.flushInput()
    serial.serial.flushOutput()

    try:
        # update the relay DB for first time
        query_string = data_buff.makeByteBuff(read_relays_state(RELAY_BOARD_ID))
        # print("Read Relay Status Query:", codecs.encode(query_string, "HEX"))
        serial.serial_send(query_string)
        time.sleep(0.05)
        recv_data = serial.serial_receive(6, True)
        # print("Read Relay Status Reply:", recv_data)
        # print(serial.receive_data[3])
        relay_value = serial.receive_data[3]
        print(relay_value)

        for i in range(1, 9):
            value = relay_value >> (i - 1) & 1
            update_input_db(f"r{i}", value)
            relay_board.set_relay_state(i, value)

    except Exception as e:
        print(f"An exception occurred in relay initial reading: {e}")


def reset_audio_alarm(realay_id):
    # global is_alarm_processing

    print("Resetting alarm for relay ", realay_id)
    mqtt_client.publish(MQTT_Topic.IOboard.RELAY, f"{realay_id}-0")
    # is_alarm_processing = False


def process_audio_alarm(realay_id, alarm_duration):
    # global is_alarm_processing
    # print("is_alarm_processing", is_alarm_processing)

    # if not is_alarm_processing :
    #     is_alarm_processing = True

    if alarm_duration != 0:
        timeout_timer = threading.Timer(
            alarm_duration, reset_audio_alarm, args=[realay_id]
        )
        timeout_timer.start()
        # is_alarm_processing = False

    print("Starting alarm for relay ", realay_id, " for duration ", alarm_duration)
    mqtt_client.publish(MQTT_Topic.IOboard.RELAY, f"{realay_id}-1")


time.sleep(2)

# relay['baudrate']
# Connect Serial Port
serial = modbus_manager.RS_485_Handler(
    com_port=relay["serial_port"],
    baudrate=relay["baudrate"],
    bytesize=8,
    parity="N",
    stopbits=1,
)
data_buff = modbus_manager.data_buffer_manager()
utility = utility_manager.Convert()

serial.serial_connect()
serial.serial.flushInput()
serial.serial.flushOutput()

# Connect MQTT
mqtt_client = MQTT_Handler(
    ip_address,
    mqtt_port,
    client_id=mqtt_client_id,
    username="a1fence",
    password="A1Fence@123",
)
mqtt_client.connect()
time.sleep(1)

relay_board = Hardware_Control()

mqtt_client.set_message_callback(relay_board.update_variable)
mqtt_client.subscribe(MQTT_Topic.IOboard.RELAY)

initialize_relay_states_in_db()
time.sleep(3)


if input_relay == "True":
    modbus_thread = threading.Thread(target=relay_board.get_input_states)
    modbus_thread.daemon = True  # Daemon thread to close on exit
    modbus_thread.start()

queue_thread = threading.Thread(target=relay_board.process_queue)
queue_thread.daemon = True  # Daemon thread to close on exit
queue_thread.start()


while True:
    time.sleep(1)
