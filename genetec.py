import os
import threading
import sys
from datetime import datetime
from mqtt_manager import MQTT_Handler, MQTT_Topic
from database_manager import DatabaseHandler
import random
import string
import json
import time
from config import DB_PATH

# Import Genetec WebSDK
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from genetec_websdk import WebSDKService


# Function to get configuration from the database
def get_config():
    db = DatabaseHandler(DB_PATH)
    my_config = db.to_dict("SELECT * FROM my_config")
    channel1_config = db.to_dict("SELECT * FROM master WHERE channel_id=1")
    channel2_config = db.to_dict("SELECT * FROM master WHERE channel_id=2")
    db.close_connection()
    return my_config, channel1_config, channel2_config


def extract_guid_from_result(result):
    """Extract GUID from Genetec search result which can be in various formats"""
    if isinstance(result, list) and result:
        # Result is a list of dicts with 'Guid' key: [{'Guid': '...'}]
        if isinstance(result[0], dict) and "Guid" in result[0]:
            return result[0]["Guid"]
        else:
            return result[0]  # Fallback for string GUIDs
    elif isinstance(result, dict) and result:
        # Genetec sometimes returns a dict keyed by index ("0": guid)
        guid_value = next(iter(result.values()))
        if isinstance(guid_value, dict) and "Guid" in guid_value:
            return guid_value["Guid"]
        else:
            return guid_value
    return None


def trigger_sensor_alarm(channel_id, sensor_id, state="Intrusion"):
    """Trigger alarm for a specific sensor with state description.

    Args:
        channel_id: Channel ID (1 or 2)
        sensor_id: Sensor ID
        state: State description - "Intrusion" or "Offline"
    """
    try:
        alarm_name = f"Sensor-{fc_id}-{channel_id}-{sensor_id}"

        # Search for the alarm
        search_result = web_sdk.search_entity_by_name(alarm_name, "Is")
        print(f"[Genetec] Alarm search result for '{alarm_name}': {search_result}")
        results = search_result.get("Rsp", {}).get("Result")
        alarm_guid = extract_guid_from_result(results)
        if not alarm_guid:
            print(
                f"[WARN] Alarm not found or unexpected format for: {alarm_name} | Raw: {search_result}"
            )
            return None

        # Get source zone
        source_name = f"Zone-{fc_id}-{channel_id}-{sensor_id}"
        source_result = web_sdk.search_entity_by_name(source_name, "Is")
        print(f"[Genetec] Source search result for '{source_name}': {source_result}")
        src_results = source_result.get("Rsp", {}).get("Result")
        source_guid = (
            extract_guid_from_result(src_results) or alarm_guid
        )  # Use alarm GUID as fallback if zone not found

        # Trigger the alarm with state in context
        context = f"Sensor {state} on LK-{fc_id} Ch-{channel_id} Sensor-{sensor_id}"
        print(
            f"[DEBUG] Triggering alarm: alarm_guid={alarm_guid} source_guid={source_guid} state={state}"
        )
        result = web_sdk.trigger_alarm_with_context(
            alarm_guid, source_guid, context, show_message=True
        )
        print(f"[DEBUG] Trigger result: {result}")

        if result and result.get("Rsp", {}).get("Status") == "Ok":
            instance_id = result.get("Rsp", {}).get("Result")
            print(
                f"[OK] Alarm triggered: {alarm_name} ({state}) | Instance: {instance_id}"
            )
            return result
        else:
            print(f"[FAIL] Failed to trigger: {alarm_name} ({state}) | Raw: {result}")
            return None

    except Exception as e:
        print(
            f"[ERROR] Error triggering alarm {fc_id}-{channel_id}-{sensor_id} ({state}): {e}"
        )
        return None


def trigger_lk_alarm(channel_id, state):
    """Trigger alarm for LK unit with state description.

    Args:
        channel_id: Channel ID (1 or 2) - determines which opposite LK unit
        state: State description - "Offline", "Cut", "Network", or "Master"
    """
    try:
        opposite_fc_id = channel1_fc_id if channel_id == 1 else channel2_fc_id
        alarm_name = f"LK-{opposite_fc_id}"

        # Search for the alarm
        search_result = web_sdk.search_entity_by_name(alarm_name, "Is")
        print(f"[Genetec] Alarm search result for '{alarm_name}': {search_result}")
        results = search_result.get("Rsp", {}).get("Result")
        alarm_guid = extract_guid_from_result(results)
        if not alarm_guid:
            print(
                f"[WARN] Alarm not found or unexpected format for: {alarm_name} | Raw: {search_result}"
            )
            return None

        # Get source zone
        source_name = f"LK-{opposite_fc_id}"
        source_result = web_sdk.search_entity_by_name(source_name, "Is")
        src_results = source_result.get("Rsp", {}).get("Result")
        source_guid = (
            extract_guid_from_result(src_results) or alarm_guid
        )  # Use alarm GUID as fallback if zone not found

        # Build context based on state
        if state == "Cut":
            cable_type = "CableA" if channel_id == 1 else "CableB"
            context = f"{cable_type} fault - {state} detected on LK-{opposite_fc_id}"
        elif state == "Network":
            context = f"Network communication lost - {state} on LK-{opposite_fc_id}"
        elif state == "Master":
            context = f"Master controller down - {state} on LK-{opposite_fc_id}"
        else:  # Offline
            context = f"LK unit {state} - LK-{opposite_fc_id}"

        print(
            f"[DEBUG] Triggering alarm: alarm_guid={alarm_guid} source_guid={source_guid} state={state}"
        )
        result = web_sdk.trigger_alarm_with_context(
            alarm_guid, source_guid, context, show_message=True
        )
        print(f"[DEBUG] Trigger result: {result}")

        if result and result.get("Rsp", {}).get("Status") == "Ok":
            instance_id = result.get("Rsp", {}).get("Result")
            print(
                f"[OK] Alarm triggered: {alarm_name} ({state}) | Instance: {instance_id}"
            )
            return result
        else:
            print(f"[FAIL] Failed to trigger: {alarm_name} ({state}) | Raw: {result}")
            return None

    except Exception as e:
        print(
            f"[ERROR] Error triggering LK alarm for channel {channel_id} ({state}): {e}"
        )
        return None


def process_sensor_data(channel_id, data):
    """Process sensor data from MQTT"""
    # The incoming payload has the shape:
    # {"sensor_data": { "8": {..., "alarm_status": true }, ... }, "cycle": 123}
    sensor_data = data.get("sensor_data") or {}

    for sensor_id, sensor_info in sensor_data.items():
        # Skip non-dict / zero entries
        if not isinstance(sensor_info, dict) or sensor_info == 0:
            continue

        alarm_status = sensor_info.get("alarm_status")

        # Check if sensor is offline (missing or empty data indicates offline)
        # You may need to adjust this logic based on your actual MQTT payload structure
        is_offline = sensor_info.get("offline", False) or not sensor_info

        # In current payload alarm_status is a boolean (true/false)
        if is_offline:
            print(f"[OFFLINE] LK-{fc_id} Channel-{channel_id} Sensor-{sensor_id}")
            trigger_sensor_alarm(channel_id, sensor_id, state="Offline")
        elif alarm_status:
            print(f"[INTRUSION] LK-{fc_id} Channel-{channel_id} Sensor-{sensor_id}")
            trigger_sensor_alarm(channel_id, sensor_id, state="Intrusion")


def process_flag(channel_id, data):
    """Process flag data from MQTT and trigger system alarms"""
    if channel_id == 1:
        current_flag = channel1_flag
    elif channel_id == 2:
        current_flag = channel2_flag
    else:
        return

    cut = data.get("cut")
    network = data.get("network")
    master_down = data.get("master_down")

    # Handle cut state
    if cut and cut != current_flag["cut"]:
        current_flag["cut"] = cut
        print(f"[ALARM] CABLE CUT: Channel-{channel_id}")
        trigger_lk_alarm(channel_id, state="Cut")
    elif not cut and current_flag["cut"]:
        current_flag["cut"] = False
        # Alarm cleared - could add clearing logic here if needed

    # Handle network state
    if not network and network != current_flag["network"]:
        current_flag["network"] = network
        print(f"[ALARM] NETWORK DOWN: Channel-{channel_id}")
        trigger_lk_alarm(channel_id, state="Network")
    elif network and not current_flag["network"]:
        current_flag["network"] = True
        # Network restored - could add clearing logic here if needed
    else:
        current_flag["network"] = network if network is not None else True

    # Handle master_down state
    if master_down and master_down != current_flag["master_down"]:
        current_flag["master_down"] = master_down
        print(f"[ALARM] MASTER DOWN: Channel-{channel_id}")
        trigger_lk_alarm(channel_id, state="Master")
    elif not master_down and current_flag["master_down"]:
        current_flag["master_down"] = False
        # Master restored - could add clearing logic here if needed
    else:
        current_flag["master_down"] = master_down if master_down is not None else False


def on_message(topic, value):
    """MQTT message handler"""
    global sensor_data_1, sensor_data_2, stats, flags_1, flags_2, log_info, log_error, log_fatal, log_warn, total_sensors, last_message_time

    try:
        # Always log every incoming MQTT message for debugging/visibility

        if topic == MQTT_Topic.Kore.CHANNEL1:
            data = json.loads(value)
            sensor_data_1.update(data)
            threading.Thread(
                target=process_sensor_data, args=(1, sensor_data_1)
            ).start()

        elif topic == MQTT_Topic.Kore.CHANNEL2:
            data = json.loads(value)
            sensor_data_2.update(data)
            threading.Thread(
                target=process_sensor_data, args=(2, sensor_data_2)
            ).start()

        elif topic == MQTT_Topic.Kore.FLAGS1:
            data = json.loads(value)
            flags_1.update(data)
            threading.Thread(target=process_flag, args=(1, flags_1)).start()

        elif topic == MQTT_Topic.Kore.FLAGS2:
            data = json.loads(value)
            flags_2.update(data)
            threading.Thread(target=process_flag, args=(2, flags_2)).start()

    except json.JSONDecodeError as e:
        print(f"[ERROR] JSON Error on topic {topic}: {e} | Raw payload: {value}")
    except Exception as e:
        print(f"[ERROR] MQTT Error while handling topic {topic}: {e}")


# Main execution
if __name__ == "__main__":
    try:
        print("=" * 80)
        print("GENETEC INTEGRATION SERVICE STARTING")
        print("=" * 80)

        # Get configuration
        print("Loading configuration...")
        my_config, channel1_config, channel2_config = get_config()

        channel1_flag = {"cut": False, "network": True, "master_down": False}
        channel2_flag = {"cut": False, "network": True, "master_down": False}

        ip_address = "0.0.0.0"
        fc_id = my_config.get("id")
        channel1_fc_id = channel1_config.get("id")
        channel2_fc_id = channel2_config.get("id")
        mqtt_port = my_config.get("mqtt_port")

        print(f"LK ID: {fc_id}")
        print(f"Channel 1 LK ID: {channel1_fc_id}")
        print(f"Channel 2 LK ID: {channel2_fc_id}")
        print(f"MQTT Port: {mqtt_port}")

        # Initialize Genetec WebSDK
        print("\nInitializing Genetec WebSDK...")
        try:
            web_sdk = WebSDKService.get_instance()
            web_sdk.initialize("genetec.conf")

            print(f"[DEBUG] WebSDK Status Response: {web_sdk.get_status()}")
            print(f"[DEBUG] WebSDK Base URL: {web_sdk.base_url}")
            print(f"[DEBUG] WebSDK Host: {web_sdk.host}:{web_sdk.port}")

            if not web_sdk.is_connected:
                status_response = web_sdk.get_status()
                error_msg = status_response.get("Rsp", {}).get("Error", "Unknown error")
                print(f"[ERROR] Failed to connect to Genetec WebSDK")
                print(f"[ERROR] Status Response: {status_response}")
                print(f"[ERROR] Error Details: {error_msg}")
                raise RuntimeError(f"Failed to connect to Genetec WebSDK: {error_msg}")
        except Exception as e:
            print(
                f"[ERROR] Exception during WebSDK initialization: {type(e).__name__}: {e}"
            )
            import traceback

            print(f"[ERROR] Full traceback:\n{traceback.format_exc()}")
            raise

        print(f"[OK] Connected to Genetec WebSDK")
        print(f"  User ID: {web_sdk.user_id}")
        print(f"  Admin: {web_sdk.is_admin}")
        print(f"  Host: {web_sdk.host}:{web_sdk.port}")

        # Create MQTT client
        # For development/testing, use fixed MQTT connection parameters
        print(f"\nConnecting to MQTT broker (DEV settings)...")

        mqtt_client = MQTT_Handler(
            ip_address,
            mqtt_port,
            client_id=f"genetec-{fc_id}-{''.join(random.choices(string.ascii_letters, k=6))}",
            username="a1fence",
            password="A1Fence@123",
        )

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

        # Connect to MQTT
        mqtt_client.set_message_callback(on_message)
        mqtt_client.connect()
        time.sleep(1)
        mqtt_client.subscribe(MQTT_Topic.ROOT)

        print("[OK] Connected to MQTT broker")
        print("[OK] Subscribed to topics")
        print("=" * 80)
        print("GENETEC INTEGRATION SERVICE RUNNING")
        print("Listening for MQTT messages and forwarding alarms to Genetec...")
        print("=" * 80)

        # Keep running
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n" + "=" * 80)
        print("GENETEC INTEGRATION SERVICE STOPPED BY USER")
        print("=" * 80)

    except Exception as e:
        print("=" * 80)
        print(f"FATAL ERROR: {e}")
        print("=" * 80)
