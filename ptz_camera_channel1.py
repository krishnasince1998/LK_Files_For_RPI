import paho.mqtt.client as mqtt
import json
import sqlite3
from datetime import datetime
from onvif import ONVIFCamera
from cryptography.fernet import Fernet
import os


## save camera log format
def save_camera_log(channel_id, username, message):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        log_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        cursor.execute('''
            INSERT INTO camera_logs (channel_id, username, log_time, message)
            VALUES (?, ?, ?, ?)
        ''', (channel_id, username, log_time, message))
        
        conn.commit()
        conn.close()
    except sqlite3.Error as e:
        print(f"Database error while saving log: {e}")
    except Exception as e:
        print(f"Unexpected error while saving log: {e}")
        # Example Usage
        # save_camera_log(1, 'admin', 'Camera moved to new position')
## save camera log format




#### Encryption & Decryption ####

# Default location for the key file (hidden folder in the user's home directory)
KEY_FOLDER = os.path.expanduser('~/.key')
KEY_PATH = os.path.join(KEY_FOLDER, 'fernet_key')

# Ensure the key folder exists
if not os.path.exists(KEY_FOLDER):
    os.makedirs(KEY_FOLDER)

# Generate and store the key if it doesn't already exist
def generate_and_store_key():
    if os.path.exists(KEY_PATH):
        print("Key already exists. Skipping key generation.")
        return
    key = Fernet.generate_key()
    with open(KEY_PATH, 'wb') as key_file:
        key_file.write(key)
    print(f"Key saved to {KEY_PATH}")

# Load the encryption key
def load_key():
    if not os.path.exists(KEY_PATH):
        raise ValueError(f"Encryption key not found in {KEY_PATH}. Please generate the key first.")
    with open(KEY_PATH, 'rb') as key_file:
        return key_file.read()

# Encrypt data
def encrypt_data(data):
    key = load_key()
    fernet = Fernet(key)
    return fernet.encrypt(data.encode())

# Decrypt data
def decrypt_data(encrypted_data):
    key = load_key()
    fernet = Fernet(key)
    return fernet.decrypt(encrypted_data).decode()

#### Database & Camera Settings ####

db_path = 'master.db'
WSDL_PATH = "/home/pi/A1Fence/wsdl"

# Function to get cam_id from sensor_config
def get_cam_id(sensor_id, channel_id):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT cam_id FROM sensor_config WHERE sensor_id = ? AND channel_id = ?"
        cursor.execute(query, (sensor_id, channel_id))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None
    except Exception as e:
        print(f"Database error while fetching cam_id: {e}")
        save_camera_log(1,'admin',f"Database error while fetching cam_id: {e}")
        return None

# Function to get encrypted camera credentials and decrypt them
def get_camera_credentials(cam_id):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT ipaddress, username, password, temperature_alarm, disconnect_alarm FROM camera_config WHERE id = ?"
        cursor.execute(query, (cam_id,))
        result = cursor.fetchone()
        conn.close()
        if result:
            return {
                'ip': decrypt_data(result[0]),
                'username': decrypt_data(result[1]),
                'password': decrypt_data(result[2]),
                'temperature_alarm': result[3],
                'disconnect_alarm': result[4]
            }
           ## return decrypt_data(result[0]), decrypt_data(result[1]), decrypt_data(result[2])
        return None
    except Exception as e:
        print(f"Database error while fetching camera credentials: {e}")
        save_camera_log(1,'admin',f"Database error while fetching camera credentials: {e}")
        return None

# Function to fetch PTZ coordinates from the database
'''
def get_sensor_config(sensor_id, channel_id):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT cam_pan, cam_tilt, cam_zoom FROM sensor_config WHERE sensor_id = ? AND channel_id = ?"
        cursor.execute(query, (sensor_id, channel_id))
        result = cursor.fetchone()
        conn.close()
        return result if result else None
    except Exception as e:
        print(f"Database error: {e}")
        return None
'''
def get_sensor_config(sensor_id, channel_id):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT cam_pan, cam_tilt, cam_zoom FROM sensor_config WHERE sensor_id = ? AND channel_id = ?"
        cursor.execute(query, (sensor_id, channel_id))
        result = cursor.fetchone()
        conn.close()
        
        # Check if any of the values are None (NULL in DB)
        if result and all(val is not None for val in result):
            return result
        
        print(f"Skipping camera movement: NULL PTZ values found for sensor_id {sensor_id}, channel_id {channel_id}")
        save_camera_log(1,'admin',f"Skipping camera movement: NULL PTZ values found for sensor_id {sensor_id}, channel_id {channel_id}")
        return None  # Return None if any value is NULL
    except Exception as e:
        print(f"Database error: {e}")
        save_camera_log(1,'admin',f"Database error: {e}")
        return None

# Function to move PTZ camera to absolute position
def absolute_move(ptz, profile, pan, tilt, zoom, sensor_id):
    try:
        request = ptz.create_type('AbsoluteMove')
        request.ProfileToken = profile.token
        request.Position = {'PanTilt': {'x': pan, 'y': tilt}, 'Zoom': {'x': zoom}}
        ptz.AbsoluteMove(request)
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Sensor {sensor_id}: Moved to Pan: {pan}, Tilt: {tilt}, Zoom: {zoom}")
        save_camera_log(1,'admin',f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Sensor {sensor_id}: Moved to Pan: {pan}, Tilt: {tilt}, Zoom: {zoom}")
    except Exception as e:
        print(f"Error moving PTZ: {e}")
        save_camera_log(1,'admin',f"Error moving PTZ: {e}")

'''
async def absolute_move(ptz, profile, pan, tilt, zoom, sensor_id):
    try:
        request = ptz.create_type('AbsoluteMove')
        request.ProfileToken = profile.token
        request.Position = {'PanTilt': {'x': pan, 'y': tilt}, 'Zoom': {'x': zoom}}
        await asyncio.to_thread(ptz.AbsoluteMove, request)
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Sensor {sensor_id}: Moved to Pan: {pan}, Tilt: {tilt}, Zoom: {zoom}")
    except Exception as e:
        print(f"Error moving PTZ: {e}")
'''
#### MQTT Handling ####

# Function to fetch MQTT settings from the database
def get_mqtt_config():
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        query = "SELECT ip_address, mqtt_port FROM my_config WHERE serial_id = 1"
        cursor.execute(query)
        result = cursor.fetchone()
        conn.close()
        return result if result else None
    except Exception as e:
        print(f"Database error while fetching MQTT config: {e}")
        save_camera_log(1,'admin','f"Database error while fetching MQTT config: {e}"')
        return None

# MQTT Message Handler
def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        if "sensor_data" in data:
            sensor_data = data["sensor_data"]
            for sensor_id, sensor_info in sensor_data.items():
                # Convert sensor_id to string for consistency
                sensor_id = str(sensor_id)
                
                # Handle disconnection case (value is 0)
                if sensor_info == 0:
                    try:
                        cam_id = get_cam_id(sensor_id, 1)
                        if cam_id:
                            camera_credentials = get_camera_credentials(cam_id)
                            if camera_credentials and camera_credentials['disconnect_alarm'] == 1:
                                # Initialize camera with decrypted credentials
                                camera = ONVIFCamera(
                                    camera_credentials['ip'], 
                                    80, 
                                    camera_credentials['username'], 
                                    camera_credentials['password'], 
                                    wsdl_dir=WSDL_PATH
                                )
                                ptz = camera.create_ptz_service()
                                media = camera.create_media_service()
                                profiles = media.GetProfiles()
                                profile = profiles[0]

                                # Fetch PTZ coordinates from database
                                config = get_sensor_config(sensor_id, 1)
                                if config:
                                    pan, tilt, zoom = config
                                    absolute_move(ptz, profile, pan=pan, tilt=tilt, zoom=zoom, sensor_id=sensor_id)
                                    # Log disconnection alert
                                    message = f"Sensor {sensor_id} disconnected - camera moved to preset position"
                                    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}")
                                    save_camera_log(1, 'admin', message)
                            elif camera_credentials and camera_credentials['disconnect_alarm'] == 0:
                                message = f"Sensor {sensor_id} disconnected - camera movement skipped (disconnect_alarm=0)"
                                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}")
                                save_camera_log(1, 'admin', message)
                    except Exception as e:
                        print(f"Error processing disconnection for sensor {sensor_id}: {e}")
                        save_camera_log(1, 'admin', f"Error processing disconnection for sensor {sensor_id}: {e}")
                    continue
                
                # Skip if sensor_info isn't a dictionary (shouldn't happen with normal data)
                if not isinstance(sensor_info, dict):
                    continue
                
                # Check temperature if it exists in the message
                if "Temperature" in sensor_info:
                    # Get temperature threshold from database (in Celsius)
                    try:
                        conn = sqlite3.connect(db_path)
                        cursor = conn.cursor()
                        query = "SELECT temperature FROM sensor_config WHERE sensor_id = ? AND channel_id = 1"
                        cursor.execute(query, (sensor_id,))
                        result = cursor.fetchone()
                        conn.close()
                        
                        if result and result[0] is not None:
                            db_temp_celsius = result[0]
                            # Convert received Kelvin to Celsius for comparison
                            received_temp_kelvin = float(sensor_info["Temperature"])
                            received_temp_celsius = received_temp_kelvin - 273.15
                            
                            if received_temp_celsius > db_temp_celsius:
                                # Temperature exceeded threshold - check if we should move camera
                                cam_id = get_cam_id(sensor_id, 1)
                                if cam_id:
                                    camera_credentials = get_camera_credentials(cam_id)
                                    if camera_credentials and camera_credentials['temperature_alarm'] == 1:
                                        # Initialize camera with decrypted credentials
                                        camera = ONVIFCamera(
                                            camera_credentials['ip'], 
                                            80, 
                                            camera_credentials['username'], 
                                            camera_credentials['password'], 
                                            wsdl_dir=WSDL_PATH
                                        )
                                        ptz = camera.create_ptz_service()
                                        media = camera.create_media_service()
                                        profiles = media.GetProfiles()
                                        profile = profiles[0]

                                        # Fetch PTZ coordinates from database
                                        config = get_sensor_config(sensor_id, 1)
                                        if config:
                                            pan, tilt, zoom = config
                                            absolute_move(ptz, profile, pan=pan, tilt=tilt, zoom=zoom, sensor_id=sensor_id)
                                            # Log temperature alert
                                            message = (f"Sensor {sensor_id}: Temperature alert! "
                                                      f"Current: {received_temp_celsius:.2f}°C, "
                                                      f"Threshold: {db_temp_celsius}°C - camera moved")
                                            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}")
                                            save_camera_log(1, 'admin', message)
                                    elif camera_credentials and camera_credentials['temperature_alarm'] == 0:
                                        message = (f"Sensor {sensor_id}: Temperature alert! "
                                                  f"Current: {received_temp_celsius:.2f}°C, "
                                                  f"Threshold: {db_temp_celsius}°C - camera movement skipped (temperature_alarm=0)")
                                        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}")
                                        save_camera_log(1, 'admin', message)
                    except Exception as e:
                        print(f"Error processing temperature for sensor {sensor_id}: {e}")
                        save_camera_log(1, 'admin', f"Error processing temperature for sensor {sensor_id}: {e}")
                
                # Original alarm status check remains
                if sensor_info.get("alarm_status") is True:
                    cam_id = get_cam_id(sensor_id, 1)
                    if cam_id:
                        camera_credentials = get_camera_credentials(cam_id)
                        if camera_credentials:
                            # Initialize camera with decrypted credentials
                            camera = ONVIFCamera(
                                camera_credentials['ip'], 
                                80, 
                                camera_credentials['username'], 
                                camera_credentials['password'], 
                                wsdl_dir=WSDL_PATH
                            )
                            ptz = camera.create_ptz_service()
                            media = camera.create_media_service()
                            profiles = media.GetProfiles()
                            profile = profiles[0]

                            # Fetch PTZ coordinates from database
                            config = get_sensor_config(sensor_id, 1)
                            if config:
                                pan, tilt, zoom = config
                                absolute_move(ptz, profile, pan=pan, tilt=tilt, zoom=zoom, sensor_id=sensor_id)
    except Exception as e:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Error processing message: {e}")
        save_camera_log(1, 'admin', f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Error processing message: {e}")

#### MQTT Setup ####

mqtt_config = get_mqtt_config()
if mqtt_config:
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
        save_camera_log(1,'admin','f"Connected to MQTT broker at {mqttipaddress}:{mqttport}, subscribed to {mqtttopic}"')
        client.loop_forever()
    except Exception as e:
        print(f"Failed to connect to MQTT broker: {e}")
        save_camera_log(1,'admin',f"Failed to connect to MQTT broker: {e}")
else:
    print("Failed to fetch MQTT configuration. Exiting...")
    save_camera_log(1,'admin','Failed to fetch MQTT configuration. Exiting...')


