import os
import threading
from cryptography.fernet import Fernet
from mqtt_manager import MQTT_Handler
from database_manager import DatabaseHandler
import urllib3
import requests
import random
import string
import json
import time

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

KEY_FOLDER = os.path.expanduser('~/.key')
KEY_PATH = os.path.join(KEY_FOLDER, 'fernet_key')


def load_key():
    if not os.path.exists(KEY_PATH):
        raise ValueError(
            f"Encryption key not found in {KEY_PATH}. Please generate the key first.")

    with open(KEY_PATH, 'rb') as key_file:
        key = key_file.read()  # Load the key as bytes
    return key


def decrypt_data(encrypted_data):
    key = load_key()
    fernet = Fernet(key)
    decrypted_data = fernet.decrypt(
        encrypted_data).decode()  # Decrypt the data to string
    return decrypted_data


# Function to get configuration from the database
def get_config():
    db = DatabaseHandler('master.db')
    my_config = db.to_dict("SELECT * FROM my_config")

    channel1_config = db.to_dict(
        "SELECT * FROM master WHERE channel_id=1")
    channel2_config = db.to_dict(
        "SELECT * FROM master WHERE channel_id=2")

    vms = db.to_dict(
        "SELECT * FROM vmsconfiguration WHERE integration='geutebruck.service'")

    if not vms:
        raise ValueError("geutebruck is not added")

    db.close_connection()

    if not vms:
        raise ValueError("VMS configuration not found")

    return my_config, vms, channel1_config, channel2_config


# Function to validate VMS configuration
def validate_vms(vms):
    missing = [field for field, value in {
        "ip_address": vms.get("ip_address"),
        "port": vms.get("port"),
        "username": vms.get("username"),
        "password": vms.get("password")
    }.items() if value is None]

    if missing:
        raise ValueError(
            f"VMS configuration for 'geutebruck' is incomplete. Missing fields: {', '.join(missing)}")


# Function to get access token by login
def get_access_token(base_url):
    headers = {
        'accept': 'text/plain',
        'Content-Type': 'application/json'
    }

    username = vms.get("username")
    password = decrypt_data(vms.get("password"))

    json_body = {"username": username, "password": password}

    response = requests.post(f"{base_url}/Login", headers=headers,
                             json=json_body, verify=False)

    if response.status_code == 200:
        json_response = response.json()
        return json_response.get("accessToken")

    print(
        f"Request failed with status code: {response.status_code}, Response: {response.text}")
    return None


def send_pp_device_alarm(channel_id, sensor_id):
    url = f"{base_url}/Media/PLC/Actions/PP/PPDeviceAlarm"

    headers = {
        'accept': 'text/plain',
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {token}"
    }

    # Define the payload data directly
    data = {
        "interfaceID": f"{fc_id}-{channel_id}-{sensor_id}",
        "deviceAddress": 0,
        "sensor": "sensor",
        "state": "alarm"
    }

    # Send the POST request
    try:
        response = requests.post(url, headers=headers, json=data, verify=False)
        response.raise_for_status()

        print(
            f"Sent Alarm to geutebruck sensor-{fc_id}-{channel_id}-{sensor_id} {response.status_code}, {response.text}")
        return response.status_code, response.text
    except requests.exceptions.RequestException as e:
        return f"Error: {e}"


def send_pp_device_offline(channel_id, sensor_id):
    url = f"{base_url}/Media/PLC/Actions/PP/PPDeviceOffline"

    headers = {
        'accept': 'text/plain',
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {token}"
    }

    # Define the payload data directly
    data = {
        "interfaceID": f"{fc_id}-{channel_id}-{sensor_id}",
        "deviceAddress": 0,
    }

    # Send the POST request
    try:
        response = requests.post(url, headers=headers, json=data, verify=False)
        response.raise_for_status()

        print(
            f"Sent Sensor Offline to geutebruck sensor-{fc_id}-{channel_id}-{sensor_id} {response.status_code}, {response.text}")
        return response.status_code, response.text
    except requests.exceptions.RequestException as e:
        return f"Error: {e}"


def send_pp_chain_cut(channel_id):
    url = f"{base_url}/Media/PLC/Actions/PP/PPDeviceAlarm"

    headers = {
        'accept': 'text/plain',
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {token}"
    }

    # Define the payload data directly

    opposite_fc_id = channel1_fc_id if channel_id == 1 else channel2_fc_id

    smaller_id, larger_id = (
        opposite_fc_id, fc_id) if opposite_fc_id < fc_id else (fc_id, opposite_fc_id)

    sensor_desc = "CableAFault" if channel_id == 1 else "CableBFault"

    print(f"Chain Cut for FC-{smaller_id}-{larger_id}")

    data = {
        "interfaceID": f"cut-{smaller_id}-{larger_id}",
        "deviceAddress": 0,
        "sensor": sensor_desc,
        "state": "alarm"
    }

    print(data)

    # Send the POST request
    try:
        response = requests.post(url, headers=headers, json=data, verify=False)
        response.raise_for_status()

        print(
            f"Sent Alarm to geutebruck cut-{smaller_id}-{larger_id} {response.status_code}, {response.text}")
        return response.status_code, response.text
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        return f"Error: {e}"


def send_pp_network_down(channel_id):
    url = f"{base_url}/Media/PLC/Actions/PP/PPDeviceOffline"

    headers = {
        'accept': 'text/plain',
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {token}"
    }

    opposite_fc_id = channel1_fc_id if channel_id == 1 else channel2_fc_id

    # Define the payload data directly
    print(f"Network Down for FC-{opposite_fc_id}")
    data = {
        "interfaceID": f"FC-{opposite_fc_id}-Network",
        "deviceAddress": 0,
    }

    # Send the POST request
    try:
        response = requests.post(url, headers=headers, json=data, verify=False)
        response.raise_for_status()

        print(
            f"Sent Network Down for FC-{opposite_fc_id}-Network {response.status_code}, {response.text}")
        return response.status_code, response.text
    except requests.exceptions.RequestException as e:
        return f"Error: {e}"


def send_pp_master_down(channel_id):
    url = f"{base_url}/Media/PLC/Actions/PP/PPDeviceOffline"

    headers = {
        'accept': 'text/plain',
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {token}"
    }

    opposite_fc_id = channel1_fc_id if channel_id == 1 else channel2_fc_id

    print(f"Network Down for FC-{opposite_fc_id}")
    # Define the payload data directly
    data = {
        "interfaceID": f"FC-{opposite_fc_id}",
        "deviceAddress": 0,
    }

    # Send the POST request
    try:
        response = requests.post(url, headers=headers, json=data, verify=False)
        response.raise_for_status()

        print(
            f"Sent Master Down for FC-{opposite_fc_id}-Network {response.status_code}, {response.text}")
        return response.status_code, response.text
    except requests.exceptions.RequestException as e:
        return f"Error: {e}"


def process_sensor_data(channel_id, data):
    sensor_data = data.get('sensor_data')

    for sensor_id, sensor_info in sensor_data.items():
        if sensor_info != 0:
            alarm_status = sensor_info.get('alarm_status')
            if alarm_status:
                print(
                    f"Alarm Detetected for sensor {fc_id}-{channel_id}-{sensor_id}")
                send_pp_device_alarm(channel_id, sensor_id)
        # else:
            # send_pp_device_offline(channel_id, sensor_id)


def process_flag(channel_id, data):
    # Determine which flag dictionary to use based on channel_id
    if channel_id == 1:
        current_flag = channel1_flag
    elif channel_id == 2:
        current_flag = channel2_flag
    else:
        print("Invalid channel_id")
        return

    # Check if all three specific conditions are met before sending
    cut = data.get('cut')
    network = data.get('network')
    master_down = data.get('master_down')

    if cut and cut != current_flag['cut']:
        current_flag['cut'] = cut
        print("CUT DETECTED")
        send_pp_chain_cut(channel_id)
    else:
        current_flag['cut'] = False

    if not network and network != current_flag['network']:
        current_flag['network'] = network
        print("NETWORK DOWN DETECTED")
        send_pp_network_down(channel_id)
    else:
        current_flag['network'] = True

    if master_down and master_down != current_flag['master_down']:
        current_flag['master_down'] = master_down
        print("FC DOWN DETECTED")
        send_pp_master_down(channel_id)
    else:
        current_flag['master_down'] = False


# MQTT message handler
def on_message(topic, value):
    global sensor_data_1, sensor_data_2, stats, flags_1, flags_2, log_info, log_error, log_fatal, log_warn, total_sensors, last_message_time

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

        # elif topic in {'Master/Stats', 'Master/Stats/Total_Sensors',
        #                'Master/Logs/INFO', 'Master/Logs/WARN', 'Master/Logs/ERROR', 'Master/Logs/FATAL'}:
        #     # Map topic to corresponding variable
        #     globals()[topic.split('/')[-1].lower()] = data

    except json.JSONDecodeError as e:
        print(f"JSONDecodeError: {e} for value: {value}")

    except Exception as e:
        print(f"Exception: {e} for topic: {topic}, value: {value}")


# Main execution
if __name__ == "__main__":
    try:
        # Get configuration
        my_config, vms, channel1_config, channel2_config = get_config()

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
        vms_ip_address = "192.168.5.217"
        vms_port = 13333

        # Validate VMS configuration
        validate_vms(vms)
        print("validated geutebruck")

        base_url = f"https://{vms_ip_address}:{vms_port}/api/1"

        # Getting token
        token = get_access_token(base_url)
        print("token", token)

        if not token:
            raise RuntimeError("Failed to obtain access token.")

        # Create MQTT client
        client_id = f"geutebruck-{''.join(random.choices(string.ascii_letters, k=6))}"
        mqtt_client = MQTT_Handler(ip_address, mqtt_port, client_id=client_id, username="a1fence",
                                   password="A1Fence@123")

        # Initialize global variables
        sensor_data_1 = {}
        sensor_data_2 = {}
        stats = {}
        flags_1 = {}
        flags_2 = {}
        total_sensors = {}
        log_info = {}
        log_error = {}
        log_fatal = {}
        log_warn = {}
        last_message_time = 0

        # Set the MQTT message callback and connect
        mqtt_client.set_message_callback(on_message)
        mqtt_client.connect()
        time.sleep(1)
        mqtt_client.subscribe("#")

        # Keep the script running to listen for messages
        while True:
            time.sleep(1)

    except Exception as e:
        print(f"An error occurred: {e}")
