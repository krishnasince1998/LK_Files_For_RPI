import json
import sys
import threading
import time

from mqtt_manager import MQTT_Handler
from database_manager import DatabaseHandler


alarmed_sensors = []


def evalaute_alarms_data(sensor_data):

    global alarmed_sensors
    param1 = 'Intrusion_parameter_stdd'
    param2 = 'Intrusion_parameter_maxrate'
    session = False


    evaluated_sensor = []

    sensor_data = sensor_data.get('sensor_data')

    for sensor_id, sensor_info in sensor_data.items():
        if sensor_info != 0:
            alarm_status = sensor_info.get('alarm_status')
            if alarm_status:
                evaluated_sensor.append({sensor_id: sensor_info})
                print(f"\033[31m Alarm Detected for sensor\033[0m {sensor_id}")

    # if len(evaluated_sensor)>0:
    #     print(f"\nList of detected alarms---------------------------------------------------------------------:\n {evaluated_sensor}")
        
    count = len(evaluated_sensor)

    if count>0:
        print(f"\nLength of data: {count}\n")
        # print(f"evaluated_sensor{evaluated_sensor}\n")


    if count == 1:
        alarmed_sensors.append(evaluated_sensor[0])  # Directly append single sensor
    elif count > 1:
        # Pass only valid sensor data to process_sensor_groups
        value = process_sensor_groups(evaluated_sensor, param1, param2)
        print("Alarmed Sensors after processing groups:\n", value)
        session = True

    if session:
        processed_session = find_high_stdd_maxrate(alarmed_sensors)
        print(f"\033[31m final result\033[0m {processed_session}")
        mqtt_client.publish(f"Master/Data/{CHANNEL_ID}/EVAL",json.dumps(processed_session))
        alarmed_sensors.clear()
        session = False


    # if alarmed_sensors:
    #     mqtt_client.publish(f"Master/Data/{CHANNEL_ID}/EVAL",json.dumps(alarmed_sensors))
    #     alarmed_sensors.clear()



def group_sensors(sensor_data):
    # Extract sensor numbers from the input list
    sensor_numbers = {int(list(sensor.keys())[0]) for sensor in sensor_data}  # Use a set for faster lookup

    groups = []  # To hold the groups of sensors
    current_group = []

    for sensor in sensor_flags:
        if sensor in sensor_numbers:
            # Check if current_group is empty or the current sensor is the next in predefined order
            if not current_group or sensor_flags.index(sensor) == sensor_flags.index(current_group[-1]) + 1:
                current_group.append(sensor)
            else:
                groups.append(current_group)  # Finalize the current group
                current_group = [sensor]  # Start a new group

    if current_group:
        groups.append(current_group)  # Add the last group if it exists

    print(f"Grouped Sensors based on predefined sequence: {groups}")
    return groups



def process_sensor_groups(sensor_data, param1, param2):
    global alarmed_sensors

    # Prepare the data in a dictionary format with string keys
    sensor_data_dict = {
        str(list(sensor.keys())[0]): list(sensor.values())[0]
        for sensor in sensor_data if isinstance(sensor, dict)
    }

    groups = group_sensors(sensor_data)  # Group the sensors

    for group in groups:
        group = [str(sensor_id) for sensor_id in group]  # Convert group IDs to strings

        if len(group) == 1:
            # Single sensor in the group, add its full data
            sensor_id = group[0]
            if sensor_id in sensor_data_dict:
                alarmed_sensors.append({sensor_id: sensor_data_dict[sensor_id]})
        else:
            # Calculate average values for each parameter separately
            stdd_averages = {}
            maxrate_averages = {}

            for sensor_id in group:
                sensor_info = sensor_data_dict.get(sensor_id, {})
                
                # Ensure the parameter keys exist and have valid data
                if param1 in sensor_info and isinstance(sensor_info[param1], list) and len(sensor_info[param1]) > 0:
                    stdd_averages[sensor_id] = sum(sensor_info[param1]) / len(sensor_info[param1])
                else:
                    stdd_averages[sensor_id] = 0  # Default to 0 if data is missing or invalid

                if param2 in sensor_info and isinstance(sensor_info[param2], list) and len(sensor_info[param2]) > 0:
                    maxrate_averages[sensor_id] = sum(sensor_info[param2]) / len(sensor_info[param2])
                else:
                    maxrate_averages[sensor_id] = 0  # Default to 0 if data is missing or invalid

            # Find the sensor with the highest average for each parameter
            highest_stdd_sensor = max(stdd_averages, key=stdd_averages.get, default=None)
            highest_maxrate_sensor = max(maxrate_averages, key=maxrate_averages.get, default=None)

            # Add both sensors to alarmed_sensors if they are different
            if highest_stdd_sensor and highest_maxrate_sensor:
                if highest_stdd_sensor != highest_maxrate_sensor:
                    alarmed_sensors.append({highest_stdd_sensor: sensor_data_dict[highest_stdd_sensor]})
                    alarmed_sensors.append({highest_maxrate_sensor: sensor_data_dict[highest_maxrate_sensor]})
                else:
                    # If the same sensor has the highest average for both, add it only once
                    alarmed_sensors.append({highest_stdd_sensor: sensor_data_dict[highest_stdd_sensor]})

    return alarmed_sensors


import time

def find_high_stdd_maxrate(data_stream, duration=5):
    """
    Collects data for a specified duration and identifies sensors with the highest
    STDD and MAXRATE values. If they are different, both sensors are returned.

    Args:
        data_stream (list): The incoming data stream (list of dictionaries).
        duration (int): The duration (in seconds) to collect data.

    Returns:
        list: A list of sensor dictionaries for sensors with the highest STDD and MAXRATE.
    """
    start_time = time.time()
    collected_data = []

    while time.time() - start_time < duration:
        collected_data.extend(data_stream)  # Simulate data collection (replace with actual data source)
        time.sleep(1)  # Simulate data collection interval

    # Process data to find highest STDD and MAXRATE
    stdd_highest = {'sensor_id': None, 'value': float('-inf')}
    maxrate_highest = {'sensor_id': None, 'value': float('-inf')}
    sensors_dict = {}

    for sensor_data in collected_data:
        for sensor_id, params in sensor_data.items():
            stdd_value = max(params['Intrusion_parameter_stdd'])
            maxrate_value = max(params['Intrusion_parameter_maxrate'])

            sensors_dict[sensor_id] = params

            if stdd_value > stdd_highest['value']:
                stdd_highest = {'sensor_id': sensor_id, 'value': stdd_value}

            if maxrate_value > maxrate_highest['value']:
                maxrate_highest = {'sensor_id': sensor_id, 'value': maxrate_value}

    # Determine the result sensors
    result_sensors = []
    if stdd_highest['sensor_id'] != maxrate_highest['sensor_id']:
        result_sensors.append({stdd_highest['sensor_id']: sensors_dict[stdd_highest['sensor_id']]})
        result_sensors.append({maxrate_highest['sensor_id']: sensors_dict[maxrate_highest['sensor_id']]})
    else:
        result_sensors.append({stdd_highest['sensor_id']: sensors_dict[stdd_highest['sensor_id']]})

    return result_sensors


def on_message(topic, value):
    if topic == f'Master/Data/{CHANNEL_ID}/Data':
        data = json.loads(value)
        evalauate_thread = threading.Thread(target=evalaute_alarms_data, args=(data,))
        evalauate_thread.start()




# Main execution
if __name__ == "__main__":
    CHANNEL_ID = int(sys.argv[1])
    db = DatabaseHandler('master.db')
    sensor_flags = db.get_sensors_by_channel(channel_id=CHANNEL_ID)

    print(sensor_flags)

    my_config = db.to_dict("SELECT * FROM my_config")

    ip_address = "0.0.0.0"
    mqtt_port = my_config.get("mqtt_port")

    client_id = f"evalaute_{CHANNEL_ID}"
    mqtt_client = MQTT_Handler(ip_address, mqtt_port, client_id=client_id, username="a1fence",
                                   password="A1Fence@123")

    # Set the MQTT message callback and connect
    mqtt_client.set_message_callback(on_message)
    mqtt_client.connect()
    time.sleep(1)
    mqtt_client.subscribe(f"Master/Data/{CHANNEL_ID}/Data")

    # Keep the script running to listen for messages
    while True:
        time.sleep(1)
