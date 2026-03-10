import paho.mqtt.client as mqtt
import json
import sqlite3
from datetime import datetime
import socket

# Database path
db_path = '/home/pi/A1Fence/master.db'

# Function to get Milestone configuration from database
def get_milestone_config():
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT ip_address, port, temperature_alarm, disconnect_alarm FROM vmsconfiguration WHERE integration = 'milestone.service'"
        cursor.execute(query)
        result = cursor.fetchone()
        conn.close()
        if result:
            return {
                'ip_address': result[0],
                'port': result[1],
                'temperature_alarm': bool(result[2]),
                'disconnect_alarm': bool(result[3])
            }
        return None
    except Exception as e:
        print(f"Database error while fetching Milestone config: {e}")
        return None

# Function to get MQTT configuration from database
def get_mqtt_config():
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT ip_address, mqtt_port FROM master WHERE channel_id = 1"
        cursor.execute(query)
        result = cursor.fetchone()
        conn.close()
        return result if result else None
    except Exception as e:
        print(f"Database error while fetching MQTT config: {e}")
        return None

# Function to get sensor ID from serial_id
def get_sensor_id(serial_id):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT sensor_id FROM sensor_config WHERE channel_id = ?"
        cursor.execute(query, (serial_id,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None
    except Exception as e:
        print(f"Database error while fetching sensor ID: {e}")
        return None

# Function to get temperature threshold for a sensor
def get_temperature_threshold(sensor_id, channel_id=1):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT temperature FROM sensor_config WHERE channel_id = ? AND sensor_id = ?"
        cursor.execute(query, (channel_id, sensor_id))
        result = cursor.fetchone()
        conn.close()
        return float(result[0]) if result and result[0] is not None else None
    except Exception as e:
        print(f"Database error while fetching temperature threshold: {e}")
        return None

# Modified Milestone event sending function
def send_milestone_event(sensor_id, mqtt_topic, event_type="Intrusion"):
    """
    Sends a generic event to the Milestone server with dynamic event name and expression.
    
    Args:
        sensor_id (str): The sensor ID that triggered the alarm
        mqtt_topic (str): The MQTT topic the message was received on
        event_type (str): Type of event ("Intrusion", "Disconnect", or "Temperature")
    """
    # Get Milestone server configuration
    milestone_config = get_milestone_config()
    if not milestone_config:
        print("[ERROR] Could not get Milestone server configuration")
        return
    
    # Check if we should send this type of event
    if event_type == "Temperature" and not milestone_config['temperature_alarm']:
        print(f"[INFO] Temperature alarms are disabled in configuration. Not sending {event_type} event.")
        return
    if event_type == "Disconnect" and not milestone_config['disconnect_alarm']:
        print(f"[INFO] Disconnect alarms are disabled in configuration. Not sending {event_type} event.")
        return
    
    hostname = milestone_config['ip_address']
    port = milestone_config['port']
    
    # Get the first part of the sensor ID (from serial_id)
    serial_id_part = "2"  # Default if not found
    sensor_id_num = sensor_id.lstrip('0')  # Remove leading zeros if any
    try:
        sensor_id_num_int = int(sensor_id_num)
        serial_id = get_sensor_id(sensor_id_num_int)
        if serial_id:
            serial_id_part = str(serial_id)
    except ValueError:
        pass
    
    # Get the channel ID from MQTT topic (second part)
    channel_part = "1"  # Default
    try:
        topic_parts = mqtt_topic.split('/')
        if len(topic_parts) >= 3:
            channel_part = topic_parts[2]
    except Exception:
        pass
    
    # Construct event name and expression based on event type
    event_name = f"{serial_id_part}-{channel_part}-{sensor_id}-{event_type}"
    expression = event_name  # Using same format for expression
    
    # Event details
    expression_type = "Search"
    data_source = "Compatible"
    priority = 1

    # Formulate the message with proper formatting
    to_send = (f"Name: {event_name}\r\n"
               f"Enabled: true\r\n"
               f"Expression: {expression}\r\n"
               f"ExpressionType: {expression_type}\r\n"
               f"DataSource: {data_source}\r\n"
               f"Priority: {priority}")

    print(f"[INFO] Sending {event_type} Event to Milestone")
    print(f"[INFO] Event Data:\n{to_send}")

    try:
        # Create a TCP socket and connect to the Milestone server
        print("[INFO] Connecting to Milestone server...")
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((hostname, port))

            print("[SUCCESS] Connected to Milestone server!")
            data = to_send.encode('ascii')

            print("[INFO] Sending event data...")
            s.sendall(data)

            print("[SUCCESS] Event successfully sent!")

    except Exception as ex:
        print(f"[ERROR] {ex}")

    print("[INFO] Process complete.")

# Function to convert Kelvin to Celsius
def kelvin_to_celsius(kelvin_temp):
    return kelvin_temp - 273.15

# MQTT Message Handler
def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        if "sensor_data" in data:
            sensor_data = data["sensor_data"]
            for sensor_id, sensor_info in sensor_data.items():
                # Convert sensor_id to string for consistency
                sensor_id = str(sensor_id)
                
                # Check if this is a disconnection (value is 0)
                if sensor_info == 0:
                    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Disconnect detected on sensor {sensor_id}")
                    send_milestone_event(sensor_id, msg.topic, "Disconnect")
                
                # Check if this is a dictionary (alarm data)
                elif isinstance(sensor_info, dict):
                    # Check alarm status
                    if sensor_info.get("alarm_status") is True:
                        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Alarm detected on sensor {sensor_id}")
                        send_milestone_event(sensor_id, msg.topic, "Intrusion")
                    
                    # Check temperature if it exists in the data
                    if "Temperature" in sensor_info:
                        # Get temperature threshold from database
                        threshold = get_temperature_threshold(sensor_id)
                        
                        if threshold is not None:
                            # Convert received temperature from Kelvin to Celsius
                            received_temp_k = sensor_info["Temperature"]
                            received_temp_c = kelvin_to_celsius(received_temp_k)
                            
                            # Compare with threshold
                            if received_temp_c > threshold:
                                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Temperature alarm on sensor {sensor_id}: {received_temp_c:.2f}°C > {threshold}°C")
                                send_milestone_event(sensor_id, msg.topic, "Temperature")
                            else:
                                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Normal temperature on sensor {sensor_id}: {received_temp_c:.2f}°C ≤ {threshold}°C")
                        else:
                            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] No temperature threshold configured for sensor {sensor_id}")
                            
    except Exception as e:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Error processing message: {e}")

# Main MQTT setup
def main():
    mqtt_config = get_mqtt_config()
    if not mqtt_config:
        print("Failed to fetch MQTT configuration. Exiting...")
        return
    
    mqttipaddress, mqttport = mqtt_config
    mqttusername = "a1fence"
    mqttpassword = "A1Fence@123"
    mqtttopic = "Master/Data/1/Data"

    client = mqtt.Client()
    client.username_pw_set(mqttusername, mqttpassword)
    client.on_message = on_message

    try:
        client.connect(mqttipaddress, mqttport)
        client.subscribe(mqtttopic)
        print(f"Connected to MQTT broker at {mqttipaddress}:{mqttport}, subscribed to {mqtttopic}")
        client.loop_forever()
    except Exception as e:
        print(f"Failed to connect to MQTT broker: {e}")

if __name__ == "__main__":
    main()