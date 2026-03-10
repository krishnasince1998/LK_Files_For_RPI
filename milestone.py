import os
import threading
from cryptography.fernet import Fernet
from mqtt_manager import MQTT_Handler
from database_manager import DatabaseHandler
import socket
import random
import string
import json
import time

KEY_FOLDER = os.path.expanduser('~/.key')
KEY_PATH = os.path.join(KEY_FOLDER, 'fernet_key')


def load_key():
    if not os.path.exists(KEY_PATH):
        raise ValueError(
            f"Encryption key not found in {KEY_PATH}. Please generate the key first.")

    with open(KEY_PATH, 'rb') as key_file:
        key = key_file.read()
    return key


def decrypt_data(encrypted_data):
    key = load_key()
    fernet = Fernet(key)
    decrypted_data = fernet.decrypt(encrypted_data).decode()
    return decrypted_data


def get_config():
    db = DatabaseHandler('master.db')
    my_config = db.to_dict("SELECT * FROM my_config")

    channel1_config = db.to_dict(
        "SELECT * FROM master WHERE channel_id=1")
    channel2_config = db.to_dict(
        "SELECT * FROM master WHERE channel_id=2")

    milestone = db.to_dict(
        "SELECT * FROM vmsconfiguration WHERE integration='milestone.service'")

    if not milestone:
        raise ValueError("milestone is not added")

    db.close_connection()

    return my_config, milestone, channel1_config, channel2_config


def validate_milestone(milestone):
    missing = [field for field, value in {
        "ip_address": milestone.get("ip_address"),
        "port": milestone.get("port"),
    }.items() if value is None]

    if missing:
        raise ValueError(
            f"Milestone configuration is incomplete. Missing fields: {', '.join(missing)}")


def send_milestone_event(channel_id, sensor_id):
    """
    Sends an event to the Milestone server for a specific sensor.
    """
    event_name = "Sensor"
    expression_type = "Search"
    data_source = "Compatible"
    priority = 1
    expression = f"{fc_id}-{channel_id}-{sensor_id}"

    to_send = (f"Name: {event_name}\r\n"
               f"Enabled: true\r\n"
               f"Expression: {expression}\r\n"
               f"ExpressionType: {expression_type}\r\n"
               f"DataSource: {data_source}\r\n"
               f"Priority: {priority}")

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((milestone_ip, milestone_port))
            data = to_send.encode('ascii')
            s.sendall(data)
            print(f"Sent Alarm to Milestone sensor-{expression}")
    except Exception as e:
        print(f"Error sending to Milestone: {e}")


def send_milestone_chain_cut(channel_id):
    """
    Sends a chain cut event to the Milestone server.
    """
    event_name = "ChainCut"
    expression_type = "Search"
    data_source = "Compatible"
    priority = 1

    opposite_fc_id = channel1_fc_id if channel_id == 1 else channel2_fc_id
    smaller_id, larger_id = (
        opposite_fc_id, fc_id) if opposite_fc_id < fc_id else (fc_id, opposite_fc_id)

    expression = f"cut-{smaller_id}-{larger_id}"

    to_send = (f"Name: {event_name}\r\n"
               f"Enabled: true\r\n"
               f"Expression: {expression}\r\n"
               f"ExpressionType: {expression_type}\r\n"
               f"DataSource: {data_source}\r\n"
               f"Priority: {priority}")

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((milestone_ip, milestone_port))
            data = to_send.encode('ascii')
            s.sendall(data)
            print(f"Sent Chain Cut to Milestone: {expression}")
    except Exception as e:
        print(f"Error sending to Milestone: {e}")


def send_milestone_network_down(channel_id):
    """
    Sends a network down event to the Milestone server.
    """
    event_name = "NetworkDown"
    expression_type = "Search"
    data_source = "Compatible"
    priority = 1

    opposite_fc_id = channel1_fc_id if channel_id == 1 else channel2_fc_id
    expression = f"FC-{opposite_fc_id}-Network"

    to_send = (f"Name: {event_name}\r\n"
               f"Enabled: true\r\n"
               f"Expression: {expression}\r\n"
               f"ExpressionType: {expression_type}\r\n"
               f"DataSource: {data_source}\r\n"
               f"Priority: {priority}")

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((milestone_ip, milestone_port))
            data = to_send.encode('ascii')
            s.sendall(data)
            print(f"Sent Network Down to Milestone: {expression}")
    except Exception as e:
        print(f"Error sending to Milestone: {e}")


def send_milestone_master_down(channel_id):
    """
    Sends a master down event to the Milestone server.
    """
    event_name = "MasterDown"
    expression_type = "Search"
    data_source = "Compatible"
    priority = 1

    opposite_fc_id = channel1_fc_id if channel_id == 1 else channel2_fc_id
    expression = f"FC-{opposite_fc_id}"

    to_send = (f"Name: {event_name}\r\n"
               f"Enabled: true\r\n"
               f"Expression: {expression}\r\n"
               f"ExpressionType: {expression_type}\r\n"
               f"DataSource: {data_source}\r\n"
               f"Priority: {priority}")

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((milestone_ip, milestone_port))
            data = to_send.encode('ascii')
            s.sendall(data)
            print(f"Sent Master Down to Milestone: {expression}")
    except Exception as e:
        print(f"Error sending to Milestone: {e}")


def process_sensor_data(channel_id, data):
    sensor_data = data.get('sensor_data')

    for sensor_id, sensor_info in sensor_data.items():
        if sensor_info != 0:
            alarm_status = sensor_info.get('alarm_status')
            if alarm_status:
                print(
                    f"Alarm Detected for sensor {fc_id}-{channel_id}-{sensor_id}")
                send_milestone_event(channel_id, sensor_id)


def process_flag(channel_id, data):
    global channel1_flag, channel2_flag

    if channel_id == 1:
        current_flag = channel1_flag
    elif channel_id == 2:
        print("channel2_flag")
        current_flag = channel2_flag
    else:
        print("Invalid channel_id")
        return

    cut = data.get('cut')
    network = data.get('network')
    master_down = data.get('master_down')

    if cut:
        if current_flag['cut'] == False:
            current_flag['cut'] = True
            print("CUT DETECTED")
            send_milestone_chain_cut(channel_id)
    else:
        current_flag['cut'] = False

    if not network:
        if current_flag['network'] == True:
            current_flag['network'] = False
            print("NETWORK DOWN DETECTED")
            send_milestone_network_down(channel_id)
    else:
        current_flag['network'] = True

    if master_down:
        if current_flag['master_down'] == False:
            current_flag['master_down'] = True
            print("FC DOWN DETECTED")
            send_milestone_master_down(channel_id)
    else:
        current_flag['master_down'] = False


def on_message(topic, value):
    try:
        if topic == 'Master/Data/1/Data':
            data = json.loads(value)
            sensor_data_1.update(data)
            process_sensor_data_thread = threading.Thread(
                target=process_sensor_data, args=(1, sensor_data_1,))
            process_sensor_data_thread.start()

        elif topic == 'Master/Data/2/Data':
            data = json.loads(value)
            sensor_data_2.update(data)
            process_sensor_data_thread = threading.Thread(
                target=process_sensor_data, args=(2, sensor_data_2,))
            process_sensor_data_thread.start()

        elif topic == 'Master/Data/1/Flags':
            data = json.loads(value)
            flags_1.update(data)
            process_flag_thread = threading.Thread(
                target=process_flag, args=(1, flags_1,))
            process_flag_thread.start()

        elif topic == 'Master/Data/2/Flags':
            data = json.loads(value)
            flags_2.update(data)
            process_flag_thread = threading.Thread(
                target=process_flag, args=(2, flags_2,))
            process_flag_thread.start()

    except json.JSONDecodeError as e:
        print(f"JSONDecodeError: {e} for value: {value}")
    except Exception as e:
        print(f"Exception: {e} for topic: {topic}, value: {value}")


if __name__ == "__main__":
    try:
        # Get configuration
        my_config, milestone, channel1_config, channel2_config = get_config()

        channel1_flag = {
            "cut": False,
            "network": True,
            "master_down": False,
        }

        channel2_flag = {
            "cut": False,
            "network": True,
            "master_down": False,
        }

        ip_address = "0.0.0.0"
        fc_id = my_config.get("id")

        channel1_fc_id = channel1_config.get("id")
        channel2_fc_id = channel2_config.get("id")

        mqtt_port = my_config.get("mqtt_port")
        milestone_ip = milestone.get("ip_address")
        milestone_port = milestone.get("port")

        # Validate Milestone configuration
        validate_milestone(milestone)
        print("Validated Milestone configuration")

        # Create MQTT client
        client_id = f"milestone-{''.join(random.choices(string.ascii_letters, k=6))}"
        mqtt_client = MQTT_Handler(ip_address, mqtt_port, client_id=client_id,
                                   username="a1fence", password="A1Fence@123")

        # Initialize global variables
        sensor_data_1 = {}
        sensor_data_2 = {}
        flags_1 = {}
        flags_2 = {}

        # Set up MQTT message callback and connect
        mqtt_client.set_message_callback(on_message)
        mqtt_client.connect()
        time.sleep(1)
        mqtt_client.subscribe("#")

        # Keep the script running
        while True:
            time.sleep(1)

    except Exception as e:
        print(f"An error occurred: {e}")
