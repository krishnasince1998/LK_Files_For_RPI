from flask import Flask, render_template, request, redirect, jsonify, url_for, flash, session, Response, send_from_directory, render_template_string, send_file
import sqlite3
import os
import struct
import time
import modbus_manager
import subprocess
# used for encryption and decryption
from hashlib import sha256
from cryptography.fernet import Fernet
# used for encryption and decryption

import re
import zipfile
import codecs
import shutil
import requests
from datetime import datetime

from upload_firmware import upload_File
import csv
import io
import json
from utility_manager import Convert
import modbus_manager as manager
import paho.mqtt.client as mqtt
from configure_network import configure_network  # Import the function
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import base64
# ipv4
import psutil
from scapy.all import ARP, Ether, srp
# step for install library

# sudo apt install python3-pip python3-setuptools
# sudo apt install tcpdump
# sudo apt-get install python3-scapy

# step for install library
# ipv4

# onvif camera integration
import cv2
import threading
from onvif import ONVIFCamera
# onvif camera integration

app = Flask(__name__)
app.secret_key = 'a1fence'  # Make sure to set a secret key for sessions

# basic configuration

# basic configuration

# this variable is used for threshold update
# Initialize Modbus channel

# channel = modbus_manager.RS_485_Handler(com_port="/dev/ttyAMA4", baudrate=115200, bytesize=8, parity='N', stopbits=2)
# channel.serial_connect()
data_buff = modbus_manager.data_buffer_manager()
modbusfunction = modbus_manager.Sensor_function()

# Register addresses and quantities
stdr_reg_address = "8400"
reg_quantity_stdr = "0002"
stdr_no_bytes = "04"

rtdr_reg_address = "8402"
reg_quantity_rtdr = "0002"
rstdr_no_bytes = "04"

maxrate_reg_address = "8404"
reg_quantity_maxrate = "0001"
maxrate_no_bytes = "02"


def float_to_hex(a):
    try:
        return str(hex(struct.unpack('<I', struct.pack('<f', a))[0]))[2:].upper().zfill(8)
    except struct.error as e:
        print(f"Struct error in float_to_hex: {e}")
        raise


def update_setpoints(sensor_id, reg_address, reg_quantity, no_bytes, val, isMaxRate, channel_id):
    # print(f"Updating sensor {sensor_id}:")
    # print(f"Register Address: {reg_address}, Quantity: {reg_quantity}, Bytes: {no_bytes}, Value: {val}, MaxRate: {isMaxRate}")
    print("in", sensor_id)

    if isMaxRate:
        val_to_update = str(hex(val))[2:].upper().zfill(4)
    else:
        val_to_update = float_to_hex(val)

    print(f"Value to update (hex): {val_to_update}")

    try:
        request_data = modbusfunction.write_multiple_register(format(
            int(sensor_id), '02X'), reg_address, reg_quantity, no_bytes, val_to_update)
        request_string = data_buff.makeByteBuff(request_data)
        # print(f"Request data: {request_data}")
        # print(f"Request string (bytearray): {request_string}")
        print("Request data:", codecs.encode(request_string, "HEX"))

        # serial = manager.RS_485_Handler('/dev/ttyAMA3', 115200, 8, 'N', 2, 7, buffer_clear_time=0.002)
        serial_port, baudrate, bytesize, parity, stopbits = get_serial_config(
            channel_id)
        serial = manager.RS_485_Handler(
            serial_port, baudrate, bytesize, parity, stopbits,  buffer_clear_time=0.002)
        serial.serial_connect()

        serial.serial_send(request_string)
        time.sleep(0.05)
        recv_data = serial.serial_receive(8, True)
        print(f"Received data: {recv_data}")

        # Ensure received data is within expected range
        # expected_length = 8  # Replace with actual expected length based on your protocol
        # if len(recv_data) < expected_length:
        #    raise ValueError("Received data is too short")

        print(f"Updated setpoints for {sensor_id}: {recv_data}")
    except Exception as ex:
        print(f"Error occurred while updating setpoints for {sensor_id}: {ex}")


def set_all_setpoints(start, end, kp1, kp2, kp3, channel_id,):
    print(f"Setting setpoints for sensors from {start} to {end}")

    for idx in [format(id, '02X') for id in range(start, end + 1)]:
        update_setpoints(idx, stdr_reg_address, reg_quantity_stdr,
                         stdr_no_bytes, float(kp1), False, channel_id)
        update_setpoints(idx, rtdr_reg_address, reg_quantity_rtdr,
                         rstdr_no_bytes, float(kp2), False, channel_id)
        update_setpoints(idx, maxrate_reg_address, reg_quantity_maxrate,
                         maxrate_no_bytes, int(kp3), True, channel_id)

        update_first_run(1)  # Update first_run to TRUE for channel_id 1
        update_first_run(2)  # Update first_run to TRUE for channel_id 2

        # first run process
        # get port info form database based on chanel id

        serial_port, baudrate, bytesize, parity, stopbits = get_serial_config(
            channel_id)
        # f"Parity: {parity}, Stopbits: {stopbits}")
        # serial = manager.RS_485_Handler('/dev/ttyAMA3', 115200, 8, 'N', 2, 7, buffer_clear_time=0.002)
        serial = manager.RS_485_Handler(
            serial_port, baudrate, bytesize, parity, stopbits, buffer_clear_time=0.002)
        serial.serial_connect()

        data_buffer = manager.data_buffer_manager()
        modbus_function = manager.Sensor_function()

        result = get_sensor_details(
            serial, data_buffer, modbus_function, idx, channel_id)
        print(result)
        time.sleep(0.2)

        # first run process

        # first run process

# update sensor lat long

# Function to sensor data in the sensorconfig table


def update_sensor_table_latlong(
    channel_id, sensor_id,
    lat, long
):
    try:
        execute_query('''
            UPDATE sensor_config
            SET lat = ?, long = ?
            WHERE channel_id = ? AND sensor_id = ?
        ''', (
            lat, long,
            channel_id, sensor_id
        ))
        return True
    except sqlite3.Error as e:
        print(f"info: Error updating master table: {e}")
        return False

# update sensor lat long


# update master lat long

# Function to update data in the master table

def update_master_table_latlong(
    serial_id,
    lat, long
):
    try:
        execute_query('''
            UPDATE my_config
            SET lat = ?, long = ?
            WHERE  serial_id = ?
        ''', (
            lat, long,
            serial_id
        ))
        return True
    except sqlite3.Error as e:
        print(f"info: Error updating master table: {e}")
        return False

# update master lat long


# niraj api
'''
@app.route('/api/get-controller', methods=['GET'])
def get_controller():
    controller = fetch_query('SELECT * FROM my_config')
    
    if controller is None:
        return jsonify({"error":"Failed to fetch controller data"}), 500
    
    controller = [dict(row) for row in controller]
    
    return jsonify(controller)
'''


@app.route('/api/get-controller', methods=['GET'])
def get_controller():
    controller = fetch_query('SELECT * FROM my_config')

    if controller is None:
        return jsonify({"error": "Failed to fetch controller data"}), 500

    # Convert rows to dictionaries and adjust "redundant" field
    controller = [
        {
            **row,
            "redundant": 1 if row.get("redundant") == "True" else 0
        }
        for row in (dict(row) for row in controller)
    ]

    return jsonify(controller)


@app.route('/api/get-sensors', methods=['GET'])
def get_sensors():
    sensors = fetch_query('SELECT * FROM sensor_config')

    if sensors is None:
        return jsonify({"error": "Failed to fetch sensors data"}), 500

    sensors = [dict(row) for row in sensors]

    return jsonify(sensors)


@app.route('/api/get-channel', methods=['GET'])
def get_channel():
    channel = fetch_query('SELECT * FROM master')

    if channel is None:
        return jsonify({"error": "Failed to fetch channel data"}), 500

    channel = [dict(row) for row in channel]

    return jsonify(channel)


@app.route('/update_master_latlong', methods=['POST'])
def update_master_latlong():
    try:
        # Extracting form data from the request
        serial_id = request.form['serial_id']
        lat = request.form['lat']
        long = request.form['long']

        # Inserting the data into the master table
        success = update_master_table_latlong(
            int(serial_id), lat,
            long
        )

        if success:
            return "Record inserted successfully!", 200
        else:
            return "Failed to insert record. Possible duplicate channel_id.", 400

    except KeyError as e:
        return f"Missing form data for {e}", 400


@app.route('/update_sensor_latlong', methods=['POST'])
def update_sensor_latlong():
    try:
        # Extracting form data from the request
        channel_id = request.form['channel_id']
        sensor_id = request.form['sensor_id']
        lat = request.form['lat']
        long = request.form['long']

        # Inserting the data into the master table
        success = update_sensor_table_latlong(
            int(channel_id), int(sensor_id), lat,
            long
        )

        if success:
            return "Record inserted successfully!", 200
        else:
            return "Failed to insert record. Possible duplicate channel_id.", 400

    except KeyError as e:
        return f"Missing form data for {e}", 400

# niraj api

# firstrunprocess


def get_sensor_details(serial, data_buffer, modbus_function, sensor_id, channel_id):
    uid, ap_version, fusebytes, kp1, kp2, kp3 = 0, 0, [], 0, 0, 0

    sensor_id_hex = format(int(sensor_id), '02x').upper()

    # Collection of UIDs

    uid_request_string = data_buffer.makeByteBuff(
        modbus_function.get_sensor_UID(sensor_id_hex))
    serial.serial_send(uid_request_string)

    uid_receive_string = serial.serial_receive(15, True)

    if uid_receive_string == b'' or uid_receive_string is None:
        print("No response received for sensor:", sensor_id)

    elif data_buffer.crc_check(serial.receive_data):
        uid = serial.receive_data[3:-2].hex()
        print(f"UID for {sensor_id}: {uid}")

    else:
        print("CRC Error for sensor:", sensor_id)

    time.sleep(0.002)

    # Collection of Ap Version and Fusebytes

    ap_fuse_request_string = data_buffer.makeByteBuff(
        modbus_function.read_sensor_data(sensor_id_hex, 'FF00', '000C'))
    serial.serial_send(ap_fuse_request_string)

    ap_fuse_receive_string = serial.serial_receive(29, True)

    if ap_fuse_receive_string == b'' or ap_fuse_receive_string is None:
        print("No response received for sensor:", sensor_id)

    elif data_buffer.crc_check(serial.receive_data):

        ap_version = str(serial.receive_data[6]) + '.' + str(serial.receive_data[8]) + '.' + str(
            serial.receive_data[10])
        fusebytes = [hex(serial.receive_data[11 + bit])
                     for bit in range(1, 16, 2)]

        print(
            f"Ap Version Fusebytes for {sensor_id}: {fusebytes}, {ap_version}")

    else:
        print("CRC Error for sensor:", sensor_id)

    time.sleep(0.002)

    # Collection of Setpoints

    setpoints_request_string = data_buffer.makeByteBuff(
        modbus_function.read_sensor_data(sensor_id_hex, '8400', '0005'))
    serial.serial_send(setpoints_request_string)

    setpoints_receive_string = serial.serial_receive(15, True)

    if setpoints_receive_string == b'' or setpoints_receive_string is None:
        print("No response received for sensor:", sensor_id)

    elif data_buffer.crc_check(serial.receive_data):
        kp1, kp2, kp3 = Convert.to_float(serial.receive_data[3:7]), Convert.to_float(
            serial.receive_data[7:11]), Convert.to_int(serial.receive_data[11:13], signed=False)
        print(
            f"Setpoints for {sensor_id}: kp1: {kp1}, kp2: {kp2}, kp3: {kp3}, ")

    else:
        print("CRC Error for sensor:", sensor_id)

    time.sleep(0.002)

    # fusebytes_str = ''.join(fusebytes)
    fusebytes_str = ', '.join(fusebytes)
    # update in database
    # Example usage with additional fields
    updates = {
        "uid": uid,
        "ap_version": ap_version,
        "fusebytes": fusebytes_str,
        "kp1": kp1,
        "kp2": kp2,
        "kp3": kp3
    }
    update_sensor_config(sensor_id=sensor_id,
                         channel_id=channel_id, updates=updates)
    # update_sensor(sensor_id,1,uid,ap_version,json.dumps(fusebytes),kp1,kp2,kp3)
    # update in database
    return uid, ap_version, json.dumps(fusebytes), kp1, kp2, kp3

# firstrunprocess

# update in database


def update_sensor_config(sensor_id, channel_id, updates):
    try:
        # Generate the SQL update query dynamically based on the fields provided in the updates dictionary
        set_clause = ", ".join([f"{key} = ?" for key in updates.keys()])
        query = f'''
            UPDATE sensor_config
            SET {set_clause}
            WHERE sensor_id = ? AND channel_id = ?;
        '''

        # Values to be updated, followed by the sensor_id and channel_id
        values = list(updates.values()) + [sensor_id, channel_id]

        # Execute the query
        execute_queryforfirstrun(query, values)

        print(
            f"Record with sensor_id={sensor_id} and channel_id={channel_id} updated successfully.")

    except sqlite3.Error as e:
        raise RuntimeError("Error updating sensor_config table:", e)


def execute_queryforfirstrun(query, params=None):
    try:
        # Connect to the SQLite database
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Execute the query with parameters if provided
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)

        # Commit the changes
        conn.commit()

    except sqlite3.Error as e:
        raise RuntimeError("Database error:", e)

    finally:
        # Close the database connection
        if conn:
            conn.close()


# update in database
def get_serial_config(channel_id):
    # Database connection
    conn = sqlite3.connect('master.db')
    cursor = conn.cursor()

    # Query to fetch data for the specified channel_id
    query = '''
    SELECT serial_port, baudrate, bytesize, parity, stopbits
    FROM master
    WHERE channel_id = ?
    '''

    cursor.execute(query, (channel_id,))
    row = cursor.fetchone()

    # Assuming there's at least one result, unpack the values directly into variables
    if row:
        serial_port, baudrate, bytesize, parity, stopbits = row
    else:
        # Handle the case where no data is returned
        serial_port = baudrate = bytesize = parity = stopbits = None

    # Close the connection
    conn.close()

    return serial_port, baudrate, bytesize, parity, stopbits


@app.route('/set_setpoints', methods=['POST'])
def set_setpoints():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    operation = request.form['operation']
    # Access the selected channel ID here
    channel_id = request.form['channel_id']

    kp1 = request.form['kp1'].strip()
    kp2 = request.form['kp2'].strip()
    kp3 = request.form['kp3'].strip()

    if not (kp1 and kp2 and kp3):
        return "Warning: kp1, kp2, and kp3 must not be empty."

    kp1 = float(kp1)
    kp2 = float(kp2)
    kp3 = int(kp3)

    print("Powering Up Channel. Kindly Wait for 7 secs.")
    time.sleep(7)

    # Stop service on Raspberry Pi
    command = "sudo systemctl stop master_channel_one.service"
    os.chdir('/home/pi/A1Fence/')
    subprocess.run(command.split(), capture_output=True, text=True, check=True)

    # Fetch IP address and send command
    ip_address = get_ip_address(1)  # Channel 2

    if ip_address:
        call_stop_service_api(ip_address, 'master_channel_two.service')

    if operation == 'all':
        current_datetime = datetime.now()
        current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
        update_lastupdated(id=1, last_updated=current_datetime_str)
        start = int(request.form['start_id'])
        end = int(request.form['end_id'])
        print('find chanel for setpoint update')
        print(channel_id)
        print('latest setpoint is:', kp1, kp2, kp3)
        set_all_setpoints(start, end, kp1, kp2, kp3, channel_id)
        flash(
            f"Setpoints updated successfully for sensors {start} to {end}", 'success')

    elif operation == 'individual':
        current_datetime = datetime.now()
        current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
        update_lastupdated(id=1, last_updated=current_datetime_str)
        sensor_ids = request.form['sensor_ids'].split(',')
        for sensor_id in sensor_ids:
            print('find chanel for setpoint update')
            print(channel_id)
            print('latest setpoint is:', kp1, kp2, kp3)
            update_setpoints(sensor_id, stdr_reg_address,
                             reg_quantity_stdr, stdr_no_bytes, kp1, False, channel_id)
            update_setpoints(sensor_id, rtdr_reg_address,
                             reg_quantity_rtdr, rstdr_no_bytes, kp2, False, channel_id)
            update_setpoints(sensor_id, maxrate_reg_address,
                             reg_quantity_maxrate, maxrate_no_bytes, kp3, True, channel_id)

            update_first_run(1)  # Update first_run to TRUE for channel_id 1
            update_first_run(2)  # Update first_run to TRUE for channel_id 2

            # first run process

            # get port info form database based on chanel id

            serial_port, baudrate, bytesize, parity, stopbits = get_serial_config(
                channel_id)
            # print(f"Serial Port: {serial_port}, Baudrate: {baudrate}, Bytesize: {bytesize}, "
            # f"Parity: {parity}, Stopbits: {stopbits}")

            # serial = manager.RS_485_Handler('/dev/ttyAMA3', 115200, 8, 'N', 2, 7, buffer_clear_time=0.002)
            serial = manager.RS_485_Handler(
                serial_port, baudrate, bytesize, parity, stopbits, buffer_clear_time=0.002)
            serial.serial_connect()

            data_buffer = manager.data_buffer_manager()
            modbus_function = manager.Sensor_function()

            result = get_sensor_details(
                serial, data_buffer, modbus_function, sensor_id, channel_id)
            print(result)
            time.sleep(0.2)
            flash(
                f"Setpoints updated successfully for sensors {', '.join(sensor_ids)}", 'success')

            # first run process
    return redirect(url_for('threshold'))

# this variable is used for threshold update


#    masterfirmware  ######################################################################

UPLOAD_FOLDER = '/home/pi/A1Fence'
BACKUP_FOLDER = '/home/pi/A1FenceBackup'
ALLOWED_EXTENSIONS = {'zip'}
UPLOAD_PASSWORD = 'a1fence'  # Define the password here

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['BACKUP_FOLDER'] = BACKUP_FOLDER


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/upload', methods=['POST'])
def upload_file():
    message = ""

    # Check for the password in the form data
    password = request.form.get('password')
    if password != UPLOAD_PASSWORD:
        message = "Incorrect password."
        return render_template('masterfirmware.html', message=message)

    if 'file' not in request.files:
        message = "No file part in the request."
        return render_template('masterfirmware.html', message=message)

    file = request.files['file']

    if file.filename == '':
        message = "No file selected for uploading."
        return render_template('masterfirmware.html', message=message)

    if file and allowed_file(file.filename):
        # Create a backup directory with a timestamp
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        backup_path = os.path.join(
            app.config['BACKUP_FOLDER'], f"backup_{timestamp}")
        if not os.path.exists(backup_path):
            os.makedirs(backup_path)

        # Copy all files from UPLOAD_FOLDER to BACKUP_FOLDER
        for filename in os.listdir(app.config['UPLOAD_FOLDER']):
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            if os.path.isfile(file_path):
                shutil.copy(file_path, backup_path)

        # Save the uploaded zip file
        filename = file.filename
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)

        # Extract the zip file
        with zipfile.ZipFile(file_path, 'r') as zip_ref:
            zip_ref.extractall(app.config['UPLOAD_FOLDER'])

        # Remove the uploaded zip file
        os.remove(file_path)

        # Run the install_services.py script
        print("installing services")
        subprocess.run(["python3", "install-services.py"],
                       cwd=app.config['UPLOAD_FOLDER'])

        message = "Zip file uploaded, extracted, and services installed successfully."

        current_datetime = datetime.now()
        current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
        update_lastupdated(id=1, last_updated=current_datetime_str)

        return render_template('masterfirmware.html', message=message)
    else:
        message = "Only zip files are allowed."
        return render_template('masterfirmware.html', message=message)

# fileloading


@app.route('/view_files', methods=['GET'])
def view_files():
    files = []
    try:
        for item in os.listdir(app.config['UPLOAD_FOLDER']):
            item_path = os.path.join(app.config['UPLOAD_FOLDER'], item)
            if os.path.isfile(item_path):
                files.append(item)
    except Exception as e:
        flash(f"An error occurred while listing the files: {str(e)}")

    if request.method == 'GET':
        # Fetch data from the 'others' table
        others_data = fetch_data('SELECT * FROM others')

        # Fetch the MAC address from the 'my_config' table
        mac_data = fetch_data('SELECT mac_id FROM my_config WHERE serial_id=1')
        # Extract MAC address if data exists
        mac_address = mac_data[0][0] if mac_data else None

    # return render_template('about.html', others_data=others_data, mac_address=mac_address)

    return render_template('about.html', file_list=files, others_data=others_data, mac_address=mac_address)
# fileloading

# edit file


@app.route('/edit_file/<filename>', methods=['GET'])
def edit_file(filename):
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        flash(f"File {filename} does not exist or is not a file.")
        return redirect(url_for('view_files'))

    try:
        with open(file_path, 'r') as file:
            content = file.read()
    except Exception as e:
        flash(f"An error occurred while reading the file: {str(e)}")
        return redirect(url_for('view_files'))

    return render_template('edit_file.html', filename=filename, content=content)


@app.route('/save_file/<filename>', methods=['POST'])
def save_file(filename):
    content = request.form['content']
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    try:
        with open(file_path, 'w') as file:
            file.write(content)
        flash("File saved successfully.")
    except Exception as e:
        flash(f"An error occurred while saving the file: {str(e)}")

    return redirect(url_for('view_files'))
# edit file


@app.route('/masterfirmware')
def masterfirmware():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    return render_template('masterfirmware.html')

# masterfirmware ##########################################################################


# Helper functions for database interactions
def create_database(file):
    """
    Create an SQLite database file if it does not already exist.

    Parameters:
    file (str): The name of the database file.

    Returns:
    str: A message indicating whether ajudt  database was formed or already exists.
    """
    if os.path.exists(file):
        return "Database {} already exists.".format(file)
    else:
        try:
            conn = sqlite3.connect(file)
            conn.close()  # It's good practice to close the connection after forming the database
            return "Database {} formed.".format(file)
        except Exception as e:
            return "Database {} not formed. Error: {}".format(file, e)


def get_db_connection():
    create_database('master.db')
    conn = sqlite3.connect('master.db')
    conn.row_factory = sqlite3.Row
    return conn


def execute_query(query, args=()):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, args)
    conn.commit()
    conn.close()
# login query


def execute_queryforlogin(query, args=(), one=False):
    conn = sqlite3.connect('master.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

# encryption and decryption method


# hash function
def hash_value(value):
    return sha256(value.encode('utf-8')).hexdigest()


def verify_hash(stored_value, provided_value):
    return stored_value == sha256(provided_value.encode('utf-8')).hexdigest()
# hash function


def insert_credentials(username, password, secretkey):
    try:
        # Connect to the SQLite database
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Check if the username already exists
        cursor.execute('''
            SELECT COUNT(*) FROM credentials
            WHERE username = ?;
        ''', (username,))
        count = cursor.fetchone()[0]

        if count > 0:
            print("This username already exists.")
        else:
            # Hash the password and secret key
            password_hash = hash_value(password)
            secretkey_hash = hash_value(secretkey)

            # Insert a new record into the credentials table
            cursor.execute('''
                INSERT INTO credentials (username, password, secretkey)
                VALUES (?, ?, ?);
            ''', (username, password_hash, secretkey_hash))
            print("Insert successful")

        # Commit the changes and close the connection
        conn.commit()
        conn.close()

    except sqlite3.Error as e:
        print(f"SQLite error: {e}")
# superuser login


def execute_queryforlogin(query, params=(), one=False):
    try:
        conn = sqlite3.connect('master.db')
        conn.row_factory = sqlite3.Row  # This enables column access by name
        cursor = conn.cursor()
        cursor.execute(query, params)
        result = cursor.fetchone() if one else cursor.fetchall()
        conn.close()
        return result
    except sqlite3.Error as e:
        print(f"SQLite error: {e}")
        return None


@app.route('/verify_superuser', methods=['POST'])
def verify_superuser():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if username != 'superuser':
        return jsonify({'success': False})

    # Fetch superuser from database
    user = execute_queryforlogin(
        'SELECT * FROM credentials WHERE username = ?', (username,), one=True)

    if user and verify_hash(user['password'], password):
        return jsonify({'success': True})
    else:
        return jsonify({'success': False})
# superuser login


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # Fetch user from database
        user = execute_queryforlogin(
            'SELECT * FROM credentials WHERE username = ?', (username,), one=True)

        if user and verify_hash(user['password'], password):
            session['user_id'] = user['id']
            # Store the username in the session
            session['username'] = user['username']

            flash('Login successful!', 'success')

            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'danger')
            return redirect(url_for('index'))

    return render_template('login.html')


'''
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # Fetch user from database
        user = execute_queryforlogin('SELECT * FROM credentials WHERE username = ?', (username,), one=True)

        if user and verify_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']  # Store the username in the session
            flash('Login successful!', 'success')
            return redirect(url_for('configurationtype'))
        else:
            flash('Invalid username or password', 'danger')
            return redirect(url_for('index'))

    return render_template('login.html')
'''


@app.route('/change_password', methods=['GET', 'POST'])
def change_password():
    # Get the username from the query string
    username = request.args.get('username', '')

    if request.method == 'POST':
        username = request.form['username']
        secretkey = request.form['secretkey']
        new_password = request.form['new_password']

        # Fetch the user from the database using username
        user = execute_queryforlogin(
            'SELECT * FROM credentials WHERE username = ?', (username,), one=True)

        if user and verify_hash(user['secretkey'], secretkey):
            # Hash the new password
            new_password_hash = hash_value(new_password)

            # Update the password in the database
            conn = sqlite3.connect('master.db')
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE credentials
                SET password = ?
                WHERE username = ?;
            ''', (new_password_hash, username))
            conn.commit()
            conn.close()

            current_datetime = datetime.now()
            current_datetime_str = current_datetime.strftime(
                "%Y-%m-%d %H:%M:%S")
            update_lastupdated(id=1, last_updated=current_datetime_str)

            flash('Password updated successfully', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or secret key', 'danger')

    return render_template('change_password.html', username=username)


@app.route('/logout')
def logout():
    # Clear the session
    session.clear()

    # Start the services
    services = [
        "master_channel_one.service",
        "master_channel_two.service",
        "io_board.service",
        "publish_stats.service",
        "vigil.service"
    ]
    for service in services:
        subprocess.call(['sudo', 'systemctl', 'start', service])

    # Redirect to the login page
    return redirect(url_for('login'))


# login query


########################## reboot and daemon reload button######################
# AES-GCM-256 decryption with dynamic KEY and IV
def aes_gcm_decrypt(encrypted_data, key, iv):
    aesgcm = AESGCM(key)
    encrypted_data = base64.b64decode(encrypted_data)
    decrypted_data = aesgcm.decrypt(iv, encrypted_data, None)
    return decrypted_data.decode('utf-8')


@app.route('/reboot', methods=['POST'])
def reboot():
    if 'user_id' not in session:
        return redirect(url_for('login'))  # Redirect to login if not logged in
    try:
        subprocess.run(['sudo', 'reboot'])
        session.clear()
        return jsonify({'message': 'Reboot initiated.'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/daemon-reload', methods=['POST'])
def daemon_reload():
    import subprocess
    try:
        subprocess.run(['sudo', 'systemctl', 'daemon-reload'])
        return jsonify({'message': 'Daemon reload initiated.'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


########################## reboot and daemon reload button######################
def fetch_query(query, args=(), one=False):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, args)
    rows = cursor.fetchone() if one else cursor.fetchall()
    conn.close()
    return rows


def convert_to_two_digit_hex(value):
    int_value = int(value)
    hex_value = f'{int_value:02X}'
    return hex_value


def create_my_config_table():
    try:
        execute_query('''
            CREATE TABLE IF NOT EXISTS my_config (
                id INTEGER ,
                mac_id TEXT,
                serial_id INTEGER PRIMARY KEY,
                ip_address TEXT DEFAULT '0.0.0.0',
                tcp_port_1 INTEGER DEFAULT 12345,
                tcp_port_2 INTEGER DEFAULT 12346,
                http_port INTEGER DEFAULT 80,
                https_port INTEGER DEFAULT 8080,
                mqtt_port INTEGER DEFAULT 1883,
                configurator_port INTEGER DEFAULT 54321,
                out_of_sync INTEGER DEFAULT 5,
                master_down INTEGER DEFAULT 10,
                listener_timeout FLOAT DEFAULT 2,
                continuous_alarm_count INTEGER DEFAULT 2,
                continuous_disconnect_count INTEGER DEFAULT 2,
                continuous_cut_count INTEGER DEFAULT 2,
                alarm_duration INTEGER DEFAULT 30,
                log_backup_days INTEGER DEFAULT 15,
                log_interval_count INTEGER DEFAULT 1,
               
                vms_address TEXT DEFAULT TEXT DEFAULT '0.0.0.0' ,
                byteoption INTEGER DEFAULT 1,
                lat FLOAT,
                long FLOAT,
                mqtt_ws_port INTEGER
            );
        ''')
    except sqlite3.Error as e:
        raise RuntimeError("Error creating my_config table:", e)


def create_master_table():
    try:
        execute_query('''
            CREATE TABLE IF NOT EXISTS master (
                channel_id INTEGER PRIMARY KEY,
                id INTEGER,
                serial_port TEXT,
                baudrate INTEGER DEFAULT 115200,
                bytesize INTEGER DEFAULT 8,
                parity TEXT DEFAULT 'N',
                stopbits INTEGER DEFAULT 2,
                ip_address TEXT  ,
                tcp_port INTEGER,
                mqtt_port INTEGER DEFAULT 1883,
                first_run BOOLEAN DEFAULT FALSE,
                channel_status INTEGER,
                relay_trigger INTEGER   DEFAULT 3,
                redundant BOOLEAN DEFAULT FALSE
            );
        ''')
    except sqlite3.Error as e:
        raise RuntimeError("Error creating master table:", e)


def create_relay_table():
    try:
        # Create the relay table if it doesn't exist
        execute_query('''
             CREATE TABLE IF NOT EXISTS relay (
                id INTEGER DEFAULT 1,
                serial_id INTEGER PRIMARY KEY DEFAULT 1,
                serial_port TEXT DEFAULT '/dev/ttyAMA5',
                baudrate INTEGER DEFAULT 9600,
                bytesize INTEGER DEFAULT 8,
                parity TEXT DEFAULT 'N',
                stopbits text DEFAULT 2,
                power_down_time INTEGER DEFAULT 5,
                power_up_time INTEGER DEFAULT 7,
                in1 INTEGER DEFAULT 0,
                in2 INTEGER DEFAULT 0,
                in3 INTEGER DEFAULT 0,
                in4 INTEGER DEFAULT 0,
                in5 INTEGER DEFAULT 0,
                in6 INTEGER DEFAULT 0,
                in7 INTEGER DEFAULT 0,
                in8 INTEGER DEFAULT 0,
                r1 INTEGER DEFAULT 0,
                r2 INTEGER DEFAULT 0,
                r3 INTEGER DEFAULT 0, 
                r4 INTEGER DEFAULT 0, 
                r5 INTEGER DEFAULT 0, 
                r6 INTEGER DEFAULT 0,  
                r7 INTEGER DEFAULT 0, 
                r8 INTEGER DEFAULT 0,
                input_relay BOOLEAN DEFAULT FALSE
            );
        ''')

    except Exception as e:
        print(f"Error: {e}")


def create_relay_trigger_table():
    try:
        execute_query('''
            CREATE TABLE IF NOT EXISTS relay_trigger (
                input_id INTEGER,
                alias TEXT DEFAULT 'Input',
                condition TEXT CHECK(condition IN ('null', 'true', 'false')),
                output_id INTEGER,
                duration INTEGER
            );
        ''')
    except Exception as e:
        print(f"Error creating table: {e}")


# relay input
# input relay json file creation
# def create_input_relay_json():
#     # Define the directory and file path
#     directory = '/home/pi/A1Fence'
#     filename = 'input_relay_name.json'
#     filepath = os.path.join(directory, filename)

#     # Check if file already exists
#     if os.path.exists(filepath):
#         print(f"JSON file already exists at {filepath}")
#         return

#     # Create the directory if it doesn't exist
#     if not os.path.exists(directory):
#         os.makedirs(directory)

#     # Define the JSON structure
#     json_data = {
#         "Input1": 'Input1',
#         "Input2": 'Input2',
#         "Input3": 'Input3',
#         "Input4": 'Input4',
#         "Input5": 'Input5',
#         "Input6": 'Input6',
#         "Input7": 'Input7',
#         "Input8": 'Input8'
#     }

#     # Write the JSON to file
#     with open(filepath, 'w') as f:
#         json.dump(json_data, f, indent=4)

#     print(f"JSON file created at {filepath}")

# input relay json file creation
# read relay input json file
# Function to read input names from JSON
def read_input_names():
    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()
        cursor.execute("SELECT alias FROM relay_trigger")
        rows = cursor.fetchall()
        return rows
    except Exception as e:
        print(e)
        return None
# read relay input json file

# relay input


def create_credentials_table():
    try:
        # Create the credentials table if it doesn't exist
        execute_query('''
             CREATE TABLE IF NOT EXISTS credentials (
                id INTEGER PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password BLOB NOT NULL,
                secretkey BLOB NOT NULL
            );
        ''')

    except Exception as e:
        print(f"Error: {e}")


def create_vmsconfiguration_table():
    try:
        # Create the vmsconfiguration table if it doesn't exist
        execute_query('''
             CREATE TABLE IF NOT EXISTS vmsconfiguration (
                integration TEXT UNIQUE NOT NULL,
                ip_address TEXT,
                username TEXT,
                password BLOB NOT NULL,
                port INTEGER,
                apikey TEXT NOT NULL,
                temperature_alarm INTEGER DEFAULT 0,
                disconnect_alarm INTEGER DEFAULT 0
            );
        ''')
    except Exception as e:
        print(f"Error: {e}")


def update_first_run(channel_id):
    try:
        # Connect to the database
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Update the first_run field to TRUE for the given channel_id
        cursor.execute('''
            UPDATE master
            SET first_run = TRUE
            WHERE channel_id = ?;
        ''', (channel_id,))

        # Commit the changes
        conn.commit()

        # Check if the update was successful
        if cursor.rowcount == 0:
            raise ValueError(f"No record found with channel_id = {channel_id}")

    except sqlite3.Error as e:
        raise RuntimeError("Error updating first_run:", e)
    finally:
        # Close the connection
        if conn:
            conn.close()


def insert_relay(id_value, serial_id, serial_port, baudrate=9600, bytesize=8, parity='N', stopbits=1, power_down_time=5, power_up_time=7, in1=0, in2=0, in3=0, in4=0, in5=0, in6=0, in7=0, in8=0, r1=0, r2=0, r3=0, r4=0, r5=0, r6=0, r7=0, r8=0, input_relay=False):
    try:
        # Connect to the SQLite database (assuming it's already created)
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Check if the ID already exists in the database
        cursor.execute("SELECT id FROM relay WHERE id = ?", (id_value,))
        existing_id = cursor.fetchone()

        if existing_id:
            # print(f"Warning: Record with ID {id_value} already exists.")
            print()
        else:
            # Define the SQL query for insertion, including the specified ID
            insert_query = '''
                INSERT INTO relay (id,serial_id, serial_port, baudrate, bytesize, parity, stopbits, power_down_time, power_up_time,in1,in2,in3,in4,in5,in6,in7,in8,r1,r2,r3,r4,r5,r6,r7,r8,input_relay)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,? );
            '''

            # Execute the insertion query with provided values
            cursor.execute(insert_query, (id_value, serial_id, serial_port, baudrate, bytesize, parity, stopbits, power_down_time,
                           power_up_time, in1, in2, in3, in4, in5, in6, in7, in8, r1, r2, r3, r4, r5, r6, r7, r8, input_relay))

            # Commit the changes to the database
            conn.commit()
            print("Record inserted successfully.")

    except Exception as e:
        print(f"Error: {e}")

    finally:
        # Close the database connection
        if conn:
            conn.close()


def check_duplicate_channel_id(channel_id):
    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM master WHERE channel_id = ?", (channel_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        return result is not None
    except sqlite3.Error as e:
        # raise RuntimeError(f"Error checking for duplicate channel_id: {e}")
        print("info: checking for duplicate channel_id: {e}.")


def insert_into_master(
    channel_id, id, serial_port, baudrate, bytesize,
    parity, stopbits, ip_address, tcp_port, mqtt_port,
    first_run, channel_status, relay_triggger, redundant
):
    if check_duplicate_channel_id(channel_id):
        # raise ValueError(f"A record with channel_id {channel_id} already exists.")
        # print("info: A record with channel_id {channel_id} already exists.")
        print()

    try:
        execute_query('''
            INSERT INTO master (
                channel_id,id, serial_port, baudrate, bytesize, 
                parity, stopbits, ip_address, tcp_port, mqtt_port, 
                first_run,channel_status,relay_trigger,redundant
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,?,?)
        ''', (
            channel_id, id, serial_port, baudrate, bytesize,
            parity, stopbits, ip_address, tcp_port, mqtt_port,
            first_run, channel_status, relay_triggger, redundant
        ))
    except sqlite3.Error as e:
        # raise RuntimeError("Error inserting into master table:", e)
        # print("info:Error inserting into master table:", e)
        print()


def update_master_firstrun(
    channel_id,
    first_run=None
):
    if not check_duplicate_channel_id(channel_id):
        print(f"info: No record found with channel_id {channel_id} to update.")
        return
    query = '''
        UPDATE master SET
        first_run = COALESCE(?, first_run)
        WHERE channel_id = ?
    '''
    try:
        execute_query(query, (
            first_run, channel_id
        ))
    except sqlite3.Error as e:
        print(f"info: Error updating master table: {e}")


def update_alarm_count(serial_id, continuous_alarm_count, continuous_disconnect_count):
    try:
        execute_query('''
            UPDATE my_config
            SET continuous_alarm_count = ?, continuous_disconnect_count = ?
            WHERE serial_id = ?
        ''', (continuous_alarm_count, continuous_disconnect_count, serial_id))
        print("Update successful.")
    except sqlite3.Error as e:
        raise RuntimeError("Error updating my_config table: ", e)


def create_sensor_config_table():
    try:
        execute_query('''
                CREATE TABLE IF NOT EXISTS "sensor_config" (
                    "sensor_id" INTEGER ,
                    "channel_id" INTEGER,
                    "uid" TEXT,
                    "zone_name" TEXT,
                    "ap_version" TEXT,
                    "kp1" FLOAT,
                    "kp2" FLOAT,
                    "kp3" INTEGER,
                    "lat" FLOAT,    
                    "long" FLOAT,
                    "fusebytes" TEXT,
                    "cam_id" INTEGER,
                    "cam_pan" REAL DEFAULT NULL,
                    "cam_tilt" REAL DEFAULT NULL,
                    "cam_zoom" REAL DEFAULT NULL,
                    "temperature" DECIMAL(5,2) NOT NULL DEFAULT 30.00 ,
                    "baudrate" INTEGER      
                );
            ''')

    except sqlite3.Error as e:
        raise RuntimeError("Error creating sensor_config table:", e)


########### ip and mac##########
def get_eth0_info():
    try:
        output = subprocess.check_output(["ifconfig", "eth0"]).decode("utf-8")
        ip_pattern = r'inet (\d+\.\d+\.\d+\.\d+)'
        mac_pattern = r'ether ([0-9a-fA-F:]+)'

        ip_match = re.search(ip_pattern, output)
        mac_match = re.search(mac_pattern, output)

        if ip_match and mac_match:
            ip_address = ip_match.group(1)
            mac_address = mac_match.group(1)
            return ip_address, mac_address
        else:
            return None, None

    except subprocess.CalledProcessError as e:
        print(f"Error: {e}")
        return None, None

############ ip and mac#########

######## create a  miscellenoustable##########
# Function to create the table in SQLite


def create_others_table():
    try:
        execute_query('''
            CREATE TABLE IF NOT EXISTS others (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            last_updated TEXT,
            app_version TEXT,
            uptime TEXT
            );
        ''')
    except sqlite3.Error as e:
        raise RuntimeError("Error creating others table:", e)


def create_camera_logs():
    try:
        execute_query('''
            CREATE TABLE IF NOT EXISTS camera_logs (
            log_id INTEGER PRIMARY KEY  AUTOINCREMENT,
            channel_id INTEGER,
            username TEXT,
            log_time TEXT,
            message TEXT
            );
        ''')
    except sqlite3.Error as e:
        raise RuntimeError("Error creating others table:", e)


def create_cameraconfig_table():
    try:
        execute_query('''
            CREATE TABLE IF NOT EXISTS camera_config (
            id TEXT,
            ipaddress TEXT,
            username TEXT,
            password TEXT,
            temperature_alarm INTEGER DEFAULT 0,
            disconnect_alarm INTEGER DEFAULT 0
            );
        ''')
    except sqlite3.Error as e:
        raise RuntimeError("Error creating camera table:", e)


# Function to insert data into the table (with validation)
def insert_others_data(field):
    conn = sqlite3.connect('master.db')  # Replace with your database file
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM others")
        count = cursor.fetchone()[0]

        if count == 0:
            cursor.execute('''
                INSERT INTO others (
                    id, last_updated, app_version, uptime 
                ) VALUES (?, ?, ?, ?)
            ''', field)
            conn.commit()
        else:
            print()
            # raise RuntimeError("Table already contains a row. Only one row is allowed.")
    except sqlite3.Error as e:
        print()
        # raise RuntimeError("Error inserting into others table:", e)
    finally:
        conn.close()

# about


def execute_query(query, params=()):
    with sqlite3.connect('master.db') as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()


def fetch_data(query, params=()):
    with sqlite3.connect('master.db') as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        return cursor.fetchall()


@app.route('/about', methods=['GET'])
def about():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'GET':
        # Fetch data from the 'others' table
        others_data = fetch_data('SELECT * FROM others')

        # Fetch the MAC address from the 'my_config' table
        mac_data = fetch_data('SELECT mac_id FROM my_config WHERE serial_id=1')
        # Extract MAC address if data exists
        mac_address = mac_data[0][0] if mac_data else None

    return render_template('about.html', others_data=others_data, mac_address=mac_address)


def update_lastupdated(id, last_updated=None):
    query = '''
        UPDATE others SET
        last_updated = COALESCE(?, last_updated)
        WHERE id = ?
    '''
    try:
        execute_query(query, (
            last_updated,  id
        ))
    except sqlite3.Error as e:
        print(f"Error updating others table: {e}")


def update_appversion(id, app_version=None):
    query = '''
        UPDATE others SET
        app_version = COALESCE(?, app_version)
        WHERE id = ?
    '''
    try:
        execute_query(query, (
            app_version,  id
        ))
    except sqlite3.Error as e:
        print(f"Error updating others table: {e}")


def update_ip_mac(id, mac_id=None, ip_address=None):
    # Ensure ip_address defaults to '0.0.0.0' if empty or None
    # ip_address = ip_address or '0.0.0.0'
    query = '''
        UPDATE my_config SET
        mac_id = COALESCE(?, mac_id),
        ip_address = COALESCE(?, ip_address)
        WHERE serial_id = ?
    '''
    try:
        execute_query(query, (
            mac_id, ip_address,  id
        ))
    except sqlite3.Error as e:
        print(f"Error updating myconfig table: {e}")

 # get uptime


def get_uptime():
    return os.popen('uptime -p').read().strip()


def update_uptime():
    uptime = get_uptime()
    query = '''
        UPDATE others SET
        uptime = ?
        WHERE id = 1
    '''
    try:
        execute_query(query, (uptime,))
    except sqlite3.Error as e:
        print(f"Error updating other table: {e}")

# get uptime

######## create a  miscellenoustable##########


def insert_my_config(data):
    conn = sqlite3.connect('master.db')  # Replace with your database file
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM my_config")
        count = cursor.fetchone()[0]
        if count == 0:
            cursor.execute('''
                INSERT INTO my_config (
                    id, serial_id, mac_id, ip_address, tcp_port_1, tcp_port_2, http_port,
                    https_port, mqtt_port, configurator_port, out_of_sync, master_down,
                    listener_timeout, continuous_alarm_count, continuous_disconnect_count,
                    continuous_cut_count, alarm_duration, log_backup_days, log_interval_count,
                     vms_address, byteoption,lat,long,mqtt_ws_port
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,  ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', data)
            conn.commit()
        else:
            print()
            # raise RuntimeError("Table already contains a row. Only one row is allowed.")
    except sqlite3.Error as e:
        print()
        # raise RuntimeError("Error inserting into my_config table:", e)
    finally:
        conn.close()


def init_database():
    create_my_config_table()
    create_master_table()
    create_relay_table()
    create_relay_trigger_table()
    # create_input_relay_json()
    create_sensor_config_table()
    create_credentials_table()
    create_others_table()
    create_vmsconfiguration_table()
    create_cameraconfig_table()
    create_camera_logs()
    field = (1, '', '', '')
    insert_others_data(field)


# Example usage:
insert_relay(1, 1, '/dev/ttyAMA5', baudrate=9600, bytesize=8, parity='N', stopbits=1, power_down_time=5, power_up_time=7,
             in1=0, in2=0, in3=0, in4=0, in5=0, in6=0, in7=0, in8=0, r1=0, r2=0, r3=0, r4=0, r5=0, r6=0, r7=0, r8=0, input_relay=False)
insert_credentials('admin', 'admin@123', 'a1fence')
insert_credentials('user', 'user@123', 'a1fence')
insert_credentials('superuser', 'superuser@123', 'a1fence')

insert_into_master(1, 0, '/dev/ttyAMA3', 115200, 8, 'N', 2,
                   '00.00.00.00', 12346, 1883, True, 0, 3, False)
insert_into_master(2, 0, '/dev/ttyAMA4', 115200, 8, 'N', 2,
                   '0.0.0.0', 12345, 1883, True, 0, 3, False)
ip, mac = get_eth0_info()
# Replace ip with '0.0.0.0' if it is None or empty
ip = ip if ip else '0.0.0.0'
data = (0, 1, mac, ip, 12345, 12346, 80, 8080, 1883, 54321, 5, 10, 2.0,
        2, 2, 2, 30, 15, 1, '0.0.0.0', 1, '0.0000', '0.0000', 1884)
insert_my_config(data)


# change sensor master ip address
# Function to update the network interface file

@app.route('/changemasteripaddress', methods=['GET', 'POST'])
def changemasteripaddress():
    if 'user_id' not in session:
        return redirect(url_for('login'))  # Redirect to login if not logged in

    if request.method == 'POST':
        # Collect form data
        network_address = request.form['changeip_address']
        netmask = request.form['netmaskip_address']
        gateway = request.form['gatewayip_address']

        # Call the configure_network function
        configure_network(network_address, netmask, gateway)
        # Flash a message to be displayed on the page

        flash("System is rebooting. Please wait and log in with the new IP address.")

        try:
            # Using subprocess to run the reboot command
            subprocess.run(
                ['sudo', 'systemctl restart NetworkManager'], check=True)
        except subprocess.CalledProcessError as e:
            print(f"Error during reboot: {e}")

        # Reboot the Raspberry Pi
        try:
            # Using subprocess to run the reboot command
            subprocess.run(['sudo', 'reboot'], check=True)
        except subprocess.CalledProcessError as e:
            print(f"Error during reboot: {e}")

        # Redirect to the same page or another one
        return redirect(url_for('changemasteripaddress'))

    return render_template('changemasteripaddress.html')

# change sensor master ip address


@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))  # Redirect to login if not logged in

    update_uptime()
    update_appversion(id=1, app_version="3.0")

    # Fetch existing configuration count
    existing_config_count = fetch_query(
        'SELECT COUNT(*) FROM my_config', one=True)[0]

    configs = fetch_query('SELECT * FROM my_config')
    ip, mac = get_eth0_info()
    update_ip_mac(id=1, mac_id=mac, ip_address=ip)
    formatted_configs = []

    byteoption_options = set()
    if configs:
        for config in configs:
            formatted_config = {
                'id': config['id'],
                'serial_id': config['serial_id'],
                'mac_id': config['mac_id'],
                'ip_address': config[3],
                'continuous_alarm_count': config['continuous_alarm_count'],
                'continuous_disconnect_count': config['continuous_disconnect_count'],
                'listener_timeout': config['listener_timeout'],
                'vms_address': config['vms_address'],
                'tcp_port_1': config['tcp_port_1'],
                'tcp_port_2': config['tcp_port_2'],
                'http_port': config['http_port'],
                'https_port': config['https_port'],
                'mqtt_port': config['mqtt_port'],
                'configurator_port': config['configurator_port'],
                'out_of_sync': config['out_of_sync'],
                'master_down': config['master_down'],
                'alarm_duration': config['alarm_duration'],
                'log_backup_days': config['log_backup_days'],
                'log_interval_count': config['log_interval_count'],
                'byteoption': config['byteoption'],
                'lat': config['lat'],
                'long': config['long'],
                'mqtt_ws_port': config['mqtt_ws_port']
            }
            formatted_configs.append(formatted_config)
            # byteoption_options.add(config['byteoption'])
            byteoption_options.add(str(config['byteoption']))

    else:
        # If no configurations, add a default empty config
        formatted_configs.append({
            'id': '',
            'serial_id': '',
            'mac_id': '',
            'ip_address': '',
            'continuous_alarm_count': '',
            'continuous_disconnect_count': '',
            'listener_timeout': '',
            'vms_address': '',
            'tcp_port_1': '',
            'tcp_port_2': '',
            'http_port': '',
            'https_port': '',
            'mqtt_port': '',
            'configurator_port': '',
            'out_of_sync': '',
            'master_down': '',
            'alarm_duration': '',
            'log_backup_days': '',
            'log_interval_count': '',
            'byteoption': '',
            'lat': '',
            'long': '',
            'mqtt_ws_port': ''
        })
    return render_template('index.html', configs=formatted_configs, existing_config_count=existing_config_count, byteoption_options=byteoption_options)


@app.route('/add_config', methods=['POST'])
def add_config():
    # Fetch form data
    id = request.form['id']
    serial_id = request.form['serial_id']
    mac_id = request.form['mac_id']
    ip_address = request.form['ip_address']
    continuous_alarm_count = request.form.get('continuous_alarm_count', 0)
    continuous_disconnect_count = request.form.get(
        'continuous_disconnect_count', 0)
    listener_timeout = request.form.get('listener_timeout', 0)
    vms_address = request.form['vms_address']
    continuous_cut_count = request.form.get('continuous_cut_count', 0)
    tcp_port_1 = request.form['tcp_port_1']
    tcp_port_2 = request.form['tcp_port_2']
    http_port = request.form['http_port']
    https_port = request.form['https_port']
    mqtt_port = request.form['mqtt_port']
    configurator_port = request.form['configurator_port']
    out_of_sync = request.form['out_of_sync']
    master_down = request.form['master_down']
    alarm_duration = request.form['alarm_duration']
    log_backup_days = request.form['log_backup_days']
    byteoption = request.form['byteoption']
    lat = request.form['lat']
    long = request.form['long']
    mqtt_ws_port = request.form['mqtt_ws_port']

    # Validate required fields
    if not id or not ip_address:
        flash("Error: ID and IP address are required fields.", "error")
        return redirect(url_for('index'))

    # Check if a configuration with the same ID already exists
    existing_config = fetch_query(
        'SELECT COUNT(*) FROM my_config WHERE serial_id = ?', (serial_id,), one=True)

    if serial_id == '1':
        # flash("Error: serial_id '1' cannot be used.", "error")
        # return redirect(url_for('index'))
        print()

    if existing_config[0] > 0:
        # Configuration exists, perform an update
        execute_query(
            '''UPDATE my_config SET 
            id=?, mac_id=?, ip_address=?, 
            listener_timeout=?, vms_address=?, continuous_cut_count=?, tcp_port_1=?, tcp_port_2=?, 
            http_port=?, https_port=?, mqtt_port=?, configurator_port=?, out_of_sync=?, 
            master_down=?, alarm_duration=?, log_backup_days=?,  byteoption=?, lat=? , long=?, mqtt_ws_port =?
            WHERE serial_id=?''',
            (id, mac_id, ip_address, listener_timeout,
             vms_address, continuous_cut_count, tcp_port_1, tcp_port_2, http_port, https_port, mqtt_port,
             configurator_port, out_of_sync, master_down, alarm_duration, log_backup_days,
             byteoption, lat, long, mqtt_ws_port, serial_id)
        )

        flash("Configuration updated successfully.", "success")

        current_datetime = datetime.now()
        current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
        update_lastupdated(id=1, last_updated=current_datetime_str)

    else:
        # Configuration doesn't exist, perform an insert
        try:
            execute_query(
                '''INSERT INTO my_config 
                (id,  mac_id, ip_address, continuous_alarm_count, continuous_disconnect_count, 
                listener_timeout, vms_address, continuous_cut_count, tcp_port_1, tcp_port_2, http_port, 
                https_port, mqtt_port, configurator_port, out_of_sync, master_down, alarm_duration, 
                log_backup_days) 
                VALUES (?,  ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                (id,  mac_id, ip_address, continuous_alarm_count, continuous_disconnect_count,
                 listener_timeout, vms_address, continuous_cut_count, tcp_port_1, tcp_port_2, http_port,
                 https_port, mqtt_port, configurator_port, out_of_sync, master_down, alarm_duration,
                 log_backup_days)
            )

            current_datetime = datetime.now()
            current_datetime_str = current_datetime.strftime(
                "%Y-%m-%d %H:%M:%S")
            update_lastupdated(id=1, last_updated=current_datetime_str)

        except sqlite3.IntegrityError:
            flash(
                "Error: Another configuration with the same ID already exists.", "error")
            return redirect(url_for('index'))

    return redirect(url_for('index'))


def get_record_by_channel_one(channel_id):
    conn = sqlite3.connect('master.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM master WHERE channel_id = ?', (channel_id,))
    record = cursor.fetchone()
    conn.close()
    return record


def get_record_by_channel_two(channel_id):
    conn = sqlite3.connect('master.db')
    cursor2 = conn.cursor()
    cursor2.execute('SELECT * FROM master WHERE channel_id = ?', (channel_id,))
    record2 = cursor2.fetchone()
    conn.close()
    return record2


def get_system_mode(channel_id):
    conn = sqlite3.connect('master.db')  # Adjust the path if necessary
    cursor = conn.cursor()
    cursor.execute(
        "SELECT redundant FROM master WHERE channel_id=?", (channel_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return result[0]
    return None


def get_channel_mode(channel_id):
    conn = sqlite3.connect('master.db')  # Adjust the path if necessary
    cursor = conn.cursor()
    cursor.execute(
        "SELECT channel_status FROM master WHERE channel_id=?", (channel_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return result[0]
    return None


def get_input_mode(serial_id):
    conn = sqlite3.connect('master.db')  # Adjust the path if necessary
    cursor = conn.cursor()
    cursor.execute(
        "SELECT input_relay FROM relay WHERE serial_id=?", (serial_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return result[0]
    return None


# update channel status on db on button click
@app.route('/update_channel_status', methods=['POST'])
def update_channel_status():
    data = request.get_json()
    channel_id = data['channel_id']
    channel_status = data['channel_status']
    print(channel_id)
    print(channel_status)
    # Update the 'master' table with the new status
    try:
        conn = sqlite3.connect('master.db')  # Update with your database path
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE master
            SET channel_status = ?
            WHERE channel_id = ?
        """, (channel_status, channel_id))
        conn.commit()
        conn.close()
        return jsonify({"message": "Status updated successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# update channel status on db on button click

# master
# ipv4 local range


def get_all_ipv4_addresses():
    ipv4_addresses = []
    for interface, addresses in psutil.net_if_addrs().items():
        for address in addresses:
            if address.family.name == 'AF_INET' and address.address != '127.0.0.1':  # Exclude 127.0.0.1
                # if address.family.name == 'AF_INET':  # Check for IPv4 address family
                ipv4_addresses.append(address.address)
    return ipv4_addresses
# ipv4 local range

# rpi ipaddress


@app.route('/scan_raspberry_pi', methods=['POST'])
def scan_raspberry_pi_route():
    ip_range = request.form.get('ip_range')

    if not ip_range:
        return jsonify({"error": "No IP range provided"}), 400

    try:
        # Run the external script and capture output
        command = ["sudo", "python3",
                   "/home/pi/A1Fence/scan_raspberry_pi.py", ip_range]
        result = subprocess.run(
            command, capture_output=True, text=True, check=True)

        # Parse JSON output
        scanned_ips = json.loads(result.stdout).get("raspberry_pi_ips", [])

        return jsonify({"raspberry_pi_ips": scanned_ips})
    except subprocess.CalledProcessError as e:
        return jsonify({"error": f"Failed to execute scan: {e}"}), 500
    except json.JSONDecodeError:
        return jsonify({"error": "Invalid response from scan script"}), 500
# rpi ipaddress


@app.route('/master', methods=['GET', 'POST'])
def master():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    channel_id = 1  # Assuming you want to load the record with channel_id=1
    channel_id2 = 2  # Assuming you want to load the record with channel_id=2
    record = get_record_by_channel_one(channel_id)
    record2 = get_record_by_channel_two(channel_id2)
    system_mode = get_system_mode(channel_id)
    system_mode2 = get_system_mode(channel_id2)
    channel_mode = get_channel_mode(channel_id)
    channel_mode2 = get_channel_mode(channel_id2)
    # Fetch channel status and redundancy from DB
    channel_status = record[11] if record else 0
    redundant = record[13] if record else 0
    channel_status2 = record2[11] if record2 else 0
    redundant2 = record2[13] if record2 else 0

    # Write the content to the service files
    service_file_path_one = '/home/pi/A1Fence/master_channel_one.service'
    service_file_path_two = '/home/pi/A1Fence/master_channel_two.service'
    # ipv4 local range
    # Get available IP addresses
    ipv4_addresses = get_all_ipv4_addresses()
    # ipv4 local range
    if request.method == 'POST':
        if 'save_channel_1' in request.form:
            button_clicked = request.form.get(
                'button_clicked')  # Get the button clicked value

            channel_id = request.form.get('channel_id')
            id = request.form.get('id')
            serial_port = request.form.get('serial_port')
            baudrate = request.form.get('baudrate')
            bytesize = request.form.get('bytesize')
            parity = request.form.get('parity')
            stopbits = request.form.get('stopbits')
            ip_address = request.form.get('ip_address')
            tcp_port = request.form.get('tcp_port')
            mqtt_port = request.form.get('mqtt_port')
            channel_status = request.form.get('channel_status')
            relay_trigger = request.form.get('relay_trigger')
            redundant = request.form.get('redundant')

            # Determine values based on selection
            if channel_status == '0':  # Off
                redundant = '0'
                # off channel-1 service selected off
                try:
                    # Using subprocess to run the reboot command
                    subprocess.run(
                        ['sudo', 'systemctl stop master_channel_one.service'], check=True)
                except subprocess.CalledProcessError as e:
                    print(f"Error during reboot: {e}")
                # off channel-1 service selected off
            elif redundant == '1':  # Redundant
                channel_status = '1'
                service_content_one = '''[Unit]
Description=Control Channel 1 of Sensor Master.
After=mosquitto.service
Requires=mosquitto.service
After=io_board.service
Requires=io_board.service

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/A1Fence
ExecStart=/usr/bin/sudo /usr/bin/python3 /home/pi/A1Fence/main.py 1

[Install]
WantedBy=multi-user.target'''
                with open(service_file_path_one, 'w') as file_one:
                    file_one.write(service_content_one)
                # run install command
                if button_clicked:  # Handle button-group actions
                    command = "python install-services.py 5"
                    os.chdir('/home/pi/A1Fence/')
                    try:
                        subprocess.run(
                            command.split(), capture_output=True, text=True, check=True)
                    except subprocess.CalledProcessError as e:
                        flash(
                            f"Error install service for Channel 1: {e}", "error")
                # run install command
            elif redundant == '0':  # NonRedundant
                channel_status = '1'

                service_content_nr = '''[Unit]
Description=Control Channel 1 of Sensor Master.
After=mosquitto.service
Requires=mosquitto.service
After=io_board.service
Requires=io_board.service

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/A1Fence
ExecStart=/usr/bin/sudo /usr/bin/python3 /home/pi/A1Fence/main_nr.py 1

[Install]
WantedBy=multi-user.target'''
                with open(service_file_path_one, 'w') as file_one:
                    file_one.write(service_content_nr)
                # run install command
                if button_clicked:  # Handle button-group actions
                    command = "python install-services.py 5"
                    os.chdir('/home/pi/A1Fence/')
                    try:
                        subprocess.run(
                            command.split(), capture_output=True, text=True, check=True)
                    except subprocess.CalledProcessError as e:
                        flash(
                            f"Error install service for Channel 1: {e}", "error")
                # run install command
            if not get_record_by_channel_one(channel_id):
                return render_template('master.html', record=record, message=f"No record found with channel_id {channel_id} to update.")
            try:
                execute_query('''
                        UPDATE master
                        SET id = ?, serial_port = ?, baudrate = ?, bytesize = ?, 
                            parity = ?, stopbits = ?, ip_address = ?, tcp_port = ?, 
                            mqtt_port = ?, channel_status= ?, relay_trigger= ?, redundant=?
                        WHERE channel_id = ?
                    ''', (
                    id, serial_port, baudrate, bytesize, parity, stopbits,
                    ip_address, tcp_port, mqtt_port, channel_status, relay_trigger, redundant, 1
                ))

                flash(f"Channel:{channel_id} updated successfully.", "success")
            except sqlite3.Error as e:
                return render_template('master.html', record=record, record2=record2, message=f"Error updating master table: {e}", system_mode=system_mode, system_mode2=system_mode2, channel_mode=channel_mode, channel_mode2=channel_mode2, channel_status=channel_status,
                                       redundant=redundant, channel_status2=channel_status2,
                                       redundant2=redundant2)

        elif 'save_channel_2' in request.form:
            button_clicked2 = request.form.get('button_clicked2')

            channel_id2 = request.form.get('channel_id2')
            id2 = request.form.get('id2')
            serial_port2 = request.form.get('serial_port2')
            baudrate2 = request.form.get('baudrate2')
            bytesize2 = request.form.get('bytesize2')
            parity2 = request.form.get('parity2')
            stopbits2 = request.form.get('stopbits2')
            ip_address2 = request.form.get('ip_address2')
            tcp_port2 = request.form.get('tcp_port2')
            mqtt_port2 = request.form.get('mqtt_port2')
            channel_status2 = request.form.get('channel_status2')
            relay_trigger2 = request.form.get('relay_trigger2')
            redundant2 = request.form.get('redundant2')

            # Determine values based on selection
            if channel_status2 == '0':  # Off
                redundant2 = '0'
                # off channel-1 service selected off
                try:
                    # Using subprocess to run the reboot command
                    subprocess.run(
                        ['sudo', 'systemctl stop master_channel_two.service'], check=True)
                except subprocess.CalledProcessError as e:
                    print(f"Error during reboot: {e}")
                # off channel-1 service selected off
            elif redundant2 == '1':  # Redundant
                channel_status2 = '1'
                service_content_two = '''[Unit]
Description=Control Channel 2 of Sensor Master.
After=mosquitto.service
Requires=mosquitto.service
After=io_board.service
Requires=io_board.service

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/A1Fence
ExecStart=/usr/bin/sudo /usr/bin/python3 /home/pi/A1Fence/main.py 2

[Install]
WantedBy=multi-user.target'''
                with open(service_file_path_two, 'w') as file_one:
                    file_one.write(service_content_two)
                # run install command
                if button_clicked2:
                    command2 = "python install-services.py 6"
                    os.chdir('/home/pi/A1Fence/')
                    try:
                        subprocess.run(
                            command2.split(), capture_output=True, text=True, check=True)
                    except subprocess.CalledProcessError as e:
                        flash(
                            f"Error install service for Channel 2: {e}", "error")
                # run install command
            elif redundant2 == '0':  # NonRedundant
                channel_status2 = '1'
                service_content_nr2 = '''[Unit]
Description=Control Channel 2 of Sensor Master.
After=mosquitto.service
Requires=mosquitto.service
After=io_board.service
Requires=io_board.service

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/A1Fence
ExecStart=/usr/bin/sudo /usr/bin/python3 /home/pi/A1Fence/main_nr.py 2

[Install]
WantedBy=multi-user.target'''
                with open(service_file_path_two, 'w') as file_one:
                    file_one.write(service_content_nr2)
                # run install command
                if button_clicked2:
                    command2 = "python install-services.py 6"
                    os.chdir('/home/pi/A1Fence/')
                    try:
                        subprocess.run(
                            command2.split(), capture_output=True, text=True, check=True)
                    except subprocess.CalledProcessError as e:
                        flash(
                            f"Error install service for Channel 2: {e}", "error")
                # run install command
            if not get_record_by_channel_two(channel_id2):
                return render_template('master.html', record2=record2, message=f"No record found with channel_id {channel_id2} to update.")

            try:
                execute_query('''
                        UPDATE master
                        SET id = ?, serial_port = ?, baudrate = ?, bytesize = ?, 
                            parity = ?, stopbits = ?, ip_address = ?, tcp_port = ?, 
                            mqtt_port = ?, channel_status=?,relay_trigger=?,redundant=?
                        WHERE channel_id = ?
                    ''', (
                    id2, serial_port2, baudrate2, bytesize2, parity2, stopbits2,
                    ip_address2, tcp_port2, mqtt_port2, channel_status2, relay_trigger2, redundant2, 2
                ))
                flash(
                    f"Channel:{channel_id2} updated successfully.", "success")

            except sqlite3.Error as e:
                return render_template('master.html', record=record, record2=record2, message=f"Error updating master table: {e}", system_mode=system_mode, system_mode2=system_mode2, channel_mode=channel_mode, channel_mode2=channel_mode2, channel_status=channel_status,
                                       redundant=redundant, channel_status2=channel_status2,
                                       redundant2=redundant2)

        return redirect(url_for('master'))

    return render_template('master.html', record=record, record2=record2, system_mode=system_mode, system_mode2=system_mode2, channel_mode=channel_mode, channel_mode2=channel_mode2, channel_status=channel_status,
                           redundant=redundant, channel_status2=channel_status2,
                           redundant2=redundant2, ipv4_addresses=ipv4_addresses)

# master


# temprature
@app.route('/set_temperature', methods=['POST'])
def set_temperature():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # Get temperature value and validate
    temperature = request.form.get('temperature', '').strip()
    if not temperature:
        return "Warning: Temperature must not be empty."

    try:
        temperature = float(temperature)
    except ValueError:
        return "Warning: Temperature must be a valid number."

    # Get selected sensors
    sensor_ids = request.form.get('sensor_ids', '').split(',')
    if not sensor_ids or sensor_ids == ['']:
        return "Warning: No sensors selected."

    # Get channel ID
    channel_id = request.form.get('channel_id')
    if not channel_id:
        return "Warning: Channel ID not specified."

    try:
        # Update temperature for each selected sensor
        updated_count = 0
        for sensor_id in sensor_ids:
            query = """
            UPDATE sensor_config 
            SET temperature = ? 
            WHERE channel_id = ? AND sensor_id = ?
            """
            execute_query(query, (temperature, channel_id, sensor_id))
            updated_count += 1

        # Update last updated timestamp
        current_datetime = datetime.now()
        current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
        update_lastupdated(id=1, last_updated=current_datetime_str)
        # Flash success message
        flash(
            f"Temperature updated to {temperature}°C for {updated_count} sensor(s)", 'temperature')
        return redirect(url_for('threshold'))

    except Exception as e:
        flash(f"Error updating temperature: {str(e)}", 'error')
        return f"Error updating temperature: {str(e)}"
# temprature


def calculate_severity(kp1, kp2, kp3, temperature):
    if kp1 == 30 and kp2 == 30 and kp3 == 100 and temperature == 30:
        return 'Medium'
    elif kp1 == 7 and kp2 == 15 and kp3 == 50 and temperature == 24:
        return 'High'
    elif kp1 == 50 and kp2 == 50 and kp3 == 150 and temperature == 50:
        return 'Low'
    else:
        return 'Custom'


@app.route('/threshold')
def threshold():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    sensors = fetch_query('SELECT * FROM sensor_config')
    formatted_sensors = []
    for sensor in sensors:
        severity = calculate_severity(
            sensor['kp1'], sensor['kp2'], sensor['kp3'], sensor['temperature'])
        formatted_sensor = {
            'channel_id': sensor['channel_id'],
            'sensor_id': sensor['sensor_id'],
            'kp1': sensor['kp1'],
            'kp2': sensor['kp2'],
            'kp3': sensor['kp3'],
            'temperature': sensor['temperature'],
            'severity': severity
        }
        formatted_sensors.append(formatted_sensor)

    return render_template('threshold.html', sensors=formatted_sensors)


def convert_to_two_digit_hex(value):
    int_value = int(value)
    hex_value = f'{int_value:02X}'
    return hex_value

# stop service of other master


@app.route('/stop-master/<channel_id>', methods=['GET'])
def stop_master(channel_id):
    print("stop master channel for", channel_id)
    return f"stopped service for field controller {channel_id}", 200

# stop service of other master

# Function to fetch IP address from the database
# Function to fetch IP address from the database


@app.route('/stop-servicemaster', methods=['POST'])
def stop_servicemaster():
    service_name = request.json.get('service_name')
    if not service_name:
        return jsonify({'status': 'error', 'message': 'No service name provided.'}), 400

    try:
        # Execute the command to stop the service
        result = subprocess.run(
            ['sudo', 'systemctl', 'stop', service_name], capture_output=True, text=True)

        # Check if the command was successful
        if result.returncode == 0:
            return jsonify({'status': 'success', 'message': 'Service stopped successfully.'}), 200
        else:
            return jsonify({'status': 'error', 'message': result.stderr}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


def call_stop_service_api(ip_address, service_name):
    try:
        # Connect to the SQLite database
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Query to get the configurator_port from my_config table where id=0
        query = "SELECT configurator_port FROM my_config"
        cursor.execute(query)

        # Fetch the result
        result = cursor.fetchone()
        # Check if result is not None and extract configurator_port
        if result:
            configurator_port = result[0]
        else:
            configurator_port = None
        # Close the database connection

        conn.close()

        # URL of the Flask API endpoint with IP address
        url = f'http://{ip_address}:{configurator_port}/stop-servicemaster'

        # Data to send in the POST request
        data = {'service_name': service_name}

        # Make a POST request to the API with JSON data
        response = requests.post(url, json=data)

        # Print the raw response text for debugging
        print('Response Text:', response.text)

        # Check the response
        if response.status_code == 200:
            try:
                # Attempt to parse JSON response
                response_json = response.json()
                print('Service stopped successfully:', response_json)
            except ValueError:
                print('Response content is not valid JSON.')
        else:
            print('Error:', response.status_code, response.text)
    except Exception as e:
        print('Exception occurred:', str(e))


def get_ip_address(channel_id):
    conn = sqlite3.connect('master.db')  # Adjust the path if necessary
    cursor = conn.cursor()
    cursor.execute(
        "SELECT ip_address FROM master WHERE channel_id=?", (channel_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return result[0]
    return None


def get_mqtt_ip_address(serial_id):
    conn = sqlite3.connect('master.db')  # Adjust the path if necessary
    cursor = conn.cursor()
    cursor.execute(
        "SELECT ip_address FROM my_config WHERE serial_id=?", (serial_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return result[0]
    return None


def get_mqtt_port(serial_id):
    conn = sqlite3.connect('master.db')  # Adjust the path if necessary
    cursor = conn.cursor()
    cursor.execute(
        "SELECT mqtt_port FROM my_config WHERE serial_id=?", (serial_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return result[0]
    return None


@app.route('/testcenter', methods=['GET', 'POST'])
def testcenter():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        response = None
        try:
            # Check if a command is selected from the dropdown
            if 'predefined_command' in request.form and request.form['predefined_command']:
                selected_command = request.form['predefined_command']

                if selected_command == "PingSensor":
                    # Fetch channel ID and sensor ID
                    channel_id = request.form['channel_id']
                    sensor_id_hex = request.form['sensor_id']
                    # Convert hexadecimal to decimal manually
                    hex_sensor_id = convert_to_two_digit_hex(sensor_id_hex)
                    command = f"python PingSensor.py {channel_id} {hex_sensor_id}11"

                    # Stop service on Raspberry Pi
                    if channel_id == "1":
                        os.chdir('/home/pi/A1Fence/')
                        subprocess.run("sudo systemctl stop master_channel_one.service".split(
                        ), capture_output=True, text=True, check=True)
                    elif channel_id == "2":
                        os.chdir('/home/pi/A1Fence/')
                        subprocess.run("sudo systemctl stop master_channel_two.service".split(
                        ), capture_output=True, text=True, check=True)

                    # Run the PingSensor command and capture the output
                    command_output = subprocess.run(
                        command.split(),  # Split the command into a list
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    response = command_output.stdout

                elif selected_command == "python PingSensor.py 1 L":
                    # Fetch IP address and send command
                    ip_address = get_ip_address(1)  # Channel 2

                    if ip_address:
                        call_stop_service_api(
                            ip_address, 'master_channel_two.service')

                    # Stop service on Raspberry Pi
                    command = "sudo systemctl stop master_channel_one.service"
                    os.chdir('/home/pi/A1Fence/')
                    subprocess.run(command.split(),
                                   capture_output=True, text=True, check=True)

                    # Run the PingSensor command and capture the output
                    command = "python PingSensor.py 1 L"
                    command_output = subprocess.run(
                        command.split(),  # Split the command into a list
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    response = command_output.stdout

                elif selected_command == "python PingSensor.py 2 L":
                    # Fetch IP address and send command
                    ip_address = get_ip_address(2)  # Channel 2

                    if ip_address:
                        call_stop_service_api(
                            ip_address, 'master_channel_one.service')

                    # Stop service on Raspberry Pi
                    command = "sudo systemctl stop master_channel_two.service"
                    os.chdir('/home/pi/A1Fence/')
                    subprocess.run(command.split(),
                                   capture_output=True, text=True, check=True)

                    # Run the PingSensor command and capture the output
                    command = "python PingSensor.py 2 L"
                    command_output = subprocess.run(
                        command.split(),  # Split the command into a list
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    response = command_output.stdout

                elif selected_command == "Custom Command":
                    # Handle custom commands with password protection
                    if 'custom_command' in request.form:
                        command = request.form['custom_command']
                        # Safeguard: Disallow unsafe commands
                        if command.strip().lower() in ['sudo reboot', 'reboot']:
                            response = "Execution of this command is not allowed."
                        else:
                            try:
                                # Change to the correct directory before executing
                                os.chdir('/home/pi/A1Fence/')
                                command_output = subprocess.run(
                                    command.split(),  # Split the command into a list
                                    capture_output=True,
                                    text=True,
                                    check=True
                                )
                                response = command_output.stdout
                            except subprocess.CalledProcessError as e:
                                response = f"Command execution failed: {e.stderr}"
                            except Exception as e:
                                response = f"An error occurred: {str(e)}"
                    else:
                        response = "No custom command provided."

                else:
                    # Handle other predefined commands
                    command = selected_command
                    command_output = subprocess.run(
                        command.split(),  # Split the command into a list
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    response = command_output.stdout

            else:
                response = "No command selected"

        except subprocess.CalledProcessError as e:
            response = f"Command execution failed: {e.stderr}"
        except Exception as e:
            response = f"An error occurred: {str(e)}"

        return jsonify({'message': response})

    return render_template('testcenter.html')

######### changesensorid##############

# Route to serve the change sensor ID page


@app.route('/change_sensor_id')
def change_sensor_id():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    return render_template('changesensorid.html')


@app.route('/change_ids', methods=['POST'])
def change_ids():
    old_start_id = request.form['old_start_id']
    old_end_id = request.form['old_end_id']
    start_id = request.form['start_id']
    end_id = request.form['end_id']
    port = request.form['port']
    baudrate = request.form['baudrate']
    update_config = 'update_config' in request.form  # Check if checkbox is checked

    # Validate the range lengths match
    old_range = int(old_end_id) - int(old_start_id)
    new_range = int(end_id) - int(start_id)
    if old_range != new_range:
        return jsonify({
            'output': "",
            'message': "Length did not match. Please ensure the new and old ID ranges match."
        }), 400

    # Construct the command
    command = f"python Sensor_ID_Change.py {old_start_id} {old_end_id} {start_id} {end_id} {port} {baudrate}"
    print(command)

    # Run the command
    result = subprocess.run(command, shell=True,
                            capture_output=True, text=True)

    if result.returncode != 0:
        return jsonify({
            'output': result.stdout + "\n" + result.stderr,
            'message': "Error changing sensor IDs"
        }), 400

    # Update the database if checkbox was checked
    if update_config:
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            # Calculate the offset between old and new IDs
            offset = int(start_id) - int(old_start_id)

            # Update sensor IDs in the range
            cursor.execute('''
                UPDATE sensor_config 
                SET sensor_id = sensor_id + ? 
                WHERE sensor_id BETWEEN ? AND ? AND channel_id = ?
            ''', (offset, int(old_start_id), int(old_end_id), int(port)))

            conn.commit()
            conn.close()

            output_message = result.stdout + "\n" + result.stderr + \
                f"\nUpdated {cursor.rowcount} sensor IDs in configuration table."
        except sqlite3.Error as e:
            return jsonify({
                'output': result.stdout + "\n" + result.stderr + f"\nError updating sensor IDs in database: {str(e)}",
                'message': "Error updating database"
            }), 500
    else:
        output_message = result.stdout + "\n" + result.stderr + \
            "\nConfiguration table was not updated (checkbox not checked)."

    current_datetime = datetime.now()
    current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
    update_lastupdated(id=1, last_updated=current_datetime_str)

    return jsonify({
        'output': output_message,
        'message': "Sensor IDs changed successfully"
    })

######### changesensorid###############


# service >>>>>>>>>>>>>>>>>>>>>>>>>>>

PASSWORD = 'pi'  # Set the password

services = {
    'master_channel_one.service': 'master_channel_one.service',
    'master_channel_two.service': 'master_channel_two.service',
    'publish_stats.service': 'publish_stats.service',
    'io_board.service': 'io_board.service',
    'vigil.service': 'vigil.service',
    'ptz_camera.service': 'ptz_camera.service'
}
services2 = {
    'geutebruck.service': 'geutebruck.service',
    'milestone.service': 'milestone.service'
}


def get_service_status(service):
    if service == "ptz_camera.service":
        # Check the status of both PTZ services
        status1 = get_service_status("ptz_camera_channel1.service")
        status2 = get_service_status("ptz_camera_channel2.service")

        if status1 == "running" and status2 == "running":
            return "running"
        elif status1 == "stopped" and status2 == "stopped":
            return "stopped"
        else:
            return "partially running"

    command = f"sudo systemctl status {service}"
    result = subprocess.run(
        command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    status_output = result.stdout

    if 'No Opposite Master Found' in status_output:
        return 'stopped (No Opposite Master Found)'
    elif 'Active: active (running)' in status_output:
        return 'running'
    elif 'Active: inactive (dead)' in status_output or 'Active: failed' in status_output:
        # Return both the status and the full output for failed services
        return f'stopped|{status_output}'
    else:
        return f'unknown|{status_output}'


# def get_service_status2(service):
#     command = f"sudo systemctl status {service}"
#     result = subprocess.run(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
#     status_output = result.stdout
#     print('###### result for service status')
#     print(status_output)
#     if 'No Opposite Master Found' in status_output:
#         return 'stopped (No Opposite Master Found)'
#     elif 'Active: active (running)' in status_output:
#         return 'running'
#     elif 'Active: inactive (dead)' in status_output:
#         return 'stopped'
#     else:
#         return 'unknown'

def get_service_status2(service):
    if service == "milestone.service":
        # Check the status of both milestone services
        status1 = get_service_status("milestone_channel1.service")
        status2 = get_service_status("milestone_channel2.service")

        if status1 == "running" and status2 == "running":
            return "running"
        elif status1 == "stopped" and status2 == "stopped":
            return "stopped"
        else:
            return "partially running"

    command = f"sudo systemctl status {service}"
    result = subprocess.run(
        command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    status_output = result.stdout
    print('###### result for service status')
    print(status_output)
    if 'No Opposite Master Found' in status_output:
        return 'stopped (No Opposite Master Found)'
    elif 'Active: active (running)' in status_output:
        return 'running'
    elif 'Active: inactive (dead)' in status_output:
        return 'stopped'
    else:
        return 'unknown'

# get passsword for reboot button perform

# get password for reboot button perform


@app.route('/validate_password', methods=['POST'])
def validate_password():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    data = request.get_json()
    provided_password = data.get('password')

    if not provided_password:
        return jsonify({"valid": False, "error": "No password provided"}), 400

    # Fetch admin's stored password hash from the database
    user = execute_queryforlogin(
        'SELECT * FROM credentials WHERE username = ?', ('admin',), one=True)

    if user and verify_hash(user['password'], provided_password):
        return jsonify({"valid": True})
    else:
        return jsonify({"valid": False})

# off button validation


def get_channel_status(channel_id):
    # conn = sqlite3.connect("master.db")  # Replace with your actual DB file
    conn = sqlite3.connect('master.db')  # Replace with your actual DB file
    cursor = conn.cursor()
    cursor.execute(
        "SELECT channel_status, redundant FROM master WHERE channel_id = ?", (channel_id,))
    row = cursor.fetchone()
    conn.close()

    if row:
        # Returns True if both are 0 (disable UI)
        return row[0] == 0 and row[1] == 0
    return False
# off button validation


@app.route('/service')
def service():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # service_statuses = {display_name: get_service_status(service) for display_name, service in services.items()}
    # return render_template('service.html', services=services, service_statuses=service_statuses)

    # Get service statuses
    service_statuses = {display_name: get_service_status(
        service) for display_name, service in services.items()}

    # Check if services should be disabled
    # True if channel_status and redundant are 0
    disable_master_one = get_channel_status(1)
    # True if channel_status and redundant are 0
    disable_master_two = get_channel_status(2)

    return render_template('service.html', services=services, service_statuses=service_statuses,
                           disable_master_one=disable_master_one, disable_master_two=disable_master_two)


@app.route('/start_service/<service_name>')
def start_service(service_name):
    if 'user_id' not in session:
        return redirect(url_for('login'))  # Redirect to login if not logged in
    if service_name not in services:
        return jsonify({'status': 'failed', 'error': 'Invalid service name'})

    current_datetime = datetime.now()
    current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
    update_lastupdated(id=1, last_updated=current_datetime_str)

    # onvif ptz service handle
    if service_name == 'ptz_camera.service':
        result1 = subprocess.run(
            "sudo systemctl start ptz_camera_channel1.service", shell=True)
        result2 = subprocess.run(
            "sudo systemctl start ptz_camera_channel2.service", shell=True)

        if result1.returncode == 0 and result2.returncode == 0:
            return jsonify({'status': 'running'})
        else:
            return jsonify({'status': 'failed', 'error': 'Failed to start PTZ camera services'})
    # onvif ptz service handle
    command = f"sudo systemctl start {services[service_name]}"
    result = subprocess.run(command, shell=True)
    if result.returncode == 0:
        return jsonify({'status': 'running'})
    else:
        return jsonify({'status': 'failed', 'error': 'Failed to start service'})


@app.route('/stop_service/<service_name>')
def stop_service(service_name):
    if 'user_id' not in session:
        return redirect(url_for('login'))  # Redirect to login if not logged in
    if service_name not in services:
        return jsonify({'status': 'failed', 'error': 'Invalid service name'})

    current_datetime = datetime.now()
    current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
    update_lastupdated(id=1, last_updated=current_datetime_str)
    # onvif ptz service handle
    if service_name == 'ptz_camera.service':
        result1 = subprocess.run(
            "sudo systemctl stop ptz_camera_channel1.service", shell=True)
        result2 = subprocess.run(
            "sudo systemctl stop ptz_camera_channel2.service", shell=True)

        if result1.returncode == 0 and result2.returncode == 0:
            return jsonify({'status': 'stopped'})
        else:
            return jsonify({'status': 'failed', 'error': 'Failed to stop PTZ camera services'})
    # onvif ptz service handle
    command = f"sudo systemctl stop {services[service_name]}"
    result = subprocess.run(command, shell=True)
    if result.returncode == 0:
        return jsonify({'status': 'stopped'})
    else:
        return jsonify({'status': 'failed', 'error': 'Failed to stop service'})

# @app.route('/start_service2/<service_name>')
# def start_service2(service_name):
#     if service_name not in services2:
#         return jsonify({'status': 'failed', 'error': 'Invalid service name'})


#     command = f"sudo systemctl start {services2[service_name]}"
#     result = subprocess.run(command, shell=True)
#     if result.returncode == 0:
#         return jsonify({'status': 'running'})
#     else:
#         return jsonify({'status': 'failed', 'error': 'Failed to start service'})

# @app.route('/stop_service2/<service_name>')
# def stop_service2(service_name):
#     if service_name not in services2:
#         return jsonify({'status': 'failed', 'error': 'Invalid service name'})

#     command = f"sudo systemctl stop {services2[service_name]}"
#     result = subprocess.run(command, shell=True)
#     if result.returncode == 0:
#         return jsonify({'status': 'stopped'})
#     else:
#         return jsonify({'status': 'failed', 'error': 'Failed to stop service'})

@app.route('/start_service2/<service_name>')
def start_service2(service_name):
    if service_name not in services2:
        return jsonify({'status': 'failed', 'error': 'Invalid service name'})

    # Handle milestone service specially
    if service_name == 'milestone.service':
        result1 = subprocess.run(
            "sudo systemctl start milestone_channel1.service", shell=True)
        result2 = subprocess.run(
            "sudo systemctl start milestone_channel2.service", shell=True)

        if result1.returncode == 0 and result2.returncode == 0:
            return jsonify({'status': 'running'})
        else:
            return jsonify({'status': 'failed', 'error': 'Failed to start milestone services'})

    command = f"sudo systemctl start {services2[service_name]}"
    result = subprocess.run(command, shell=True)
    if result.returncode == 0:
        return jsonify({'status': 'running'})
    else:
        return jsonify({'status': 'failed', 'error': 'Failed to start service'})


@app.route('/stop_service2/<service_name>')
def stop_service2(service_name):
    if service_name not in services2:
        return jsonify({'status': 'failed', 'error': 'Invalid service name'})

    # Handle milestone service specially
    if service_name == 'milestone.service':
        result1 = subprocess.run(
            "sudo systemctl stop milestone_channel1.service", shell=True)
        result2 = subprocess.run(
            "sudo systemctl stop milestone_channel2.service", shell=True)

        if result1.returncode == 0 and result2.returncode == 0:
            return jsonify({'status': 'stopped'})
        else:
            return jsonify({'status': 'failed', 'error': 'Failed to stop milestone services'})

    command = f"sudo systemctl stop {services2[service_name]}"
    result = subprocess.run(command, shell=True)
    if result.returncode == 0:
        return jsonify({'status': 'stopped'})
    else:
        return jsonify({'status': 'failed', 'error': 'Failed to stop service'})

# service <<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<


@app.route('/test')
def test():
    return render_template('test.html')

# old method


@app.route('/sensor')
def sensor():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sensors = fetch_query('SELECT * FROM sensor_config')
    formatted_sensors = []
    for sensor in sensors:
        formatted_sensor = {
            'channel_id': sensor['channel_id'],
            'sensor_id': sensor['sensor_id'],
            'zone_name': sensor['zone_name'],
            'uid': sensor['uid'],
            'ap_version': sensor['ap_version'],
            'kp1': sensor['kp1'],
            'kp2': sensor['kp2'],
            'kp3': sensor['kp3'],
            'lat': sensor['lat'],
            'long': sensor['long'],
            'baudrate': sensor['baudrate']
        }
        formatted_sensors.append(formatted_sensor)

    configs = fetch_query('SELECT * FROM my_config')
    formatted_configs = []
    for config in configs:
        formatted_config = {
            'continuous_alarm_count': config['continuous_alarm_count'],
            'continuous_disconnect_count': config['continuous_disconnect_count']
        }
        formatted_configs.append(formatted_config)

    current_datetime = datetime.now()
    current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
    update_lastupdated(id=1, last_updated=current_datetime_str)

    return render_template('sensor.html', sensors=formatted_sensors, configs=formatted_configs)


# old method


# scan sensor / ping sensor

@app.route('/scan_sensors', methods=['GET'])
def scan_sensors():
    channel_id = request.args.get('channel_id')

    if not channel_id:
        return jsonify({"error": "channel_id is required"}), 400

    try:
        # Convert channel_id to integer
        channel_id = int(channel_id)

        # Handle channel-specific operations
        if channel_id == 1:
            ip_address = get_ip_address(1)

            if ip_address:
                call_stop_service_api(ip_address, 'master_channel_two.service')

            command = "sudo systemctl stop master_channel_one.service"
            os.chdir('/home/pi/A1Fence/')
            subprocess.run(command.split(), capture_output=True,
                           text=True, check=True)

        elif channel_id == 2:
            ip_address = get_ip_address(2)

            if ip_address:
                call_stop_service_api(ip_address, 'master_channel_one.service')

            command = "sudo systemctl stop master_channel_two.service"
            os.chdir('/home/pi/A1Fence/')
            subprocess.run(command.split(), capture_output=True,
                           text=True, check=True)

        # Continue with scanning sensors
        command = f'python PingSensor.py {channel_id} L'
        result = subprocess.run(command, shell=True,
                                capture_output=True, text=True)
        sensors = []

        if result.returncode == 0:
            # Parse the result to extract sensor IDs (e.g., [1, 2])
            match = re.search(r'\[(.*?)\]', result.stdout)
            if match:
                sensors = list(map(int, match.group(1).split(',')))
        else:
            return jsonify({"error": f"Command failed with code {result.returncode}"}), 500

        return jsonify({"sensors": sensors})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
# scan sensor / ping sensor


# export button
@app.route('/export-configuration')
def export_configuration():
    try:
        file_path = '/home/pi/A1Fence/master.db'
        return send_file(file_path, as_attachment=True, download_name='master.db')
    except Exception as e:
        return f"Error: {e}", 500
# export button


@app.route('/add_sensor_range', methods=['POST'])
def add_sensor_range():
    form_mode = request.form['form_mode']
    scan_to_config = request.form.get('scan_to_config')

    if form_mode == 'update':
        return update_sensor()

    channel_id = request.form['channel_id']
    zone_name = request.form['zone_name']
    lat = request.form['lat']
    long = request.form['long']

    sensor_ids = []

    if scan_to_config:
        sensor_ids = request.form.getlist('sensor_list[]')
        if not sensor_ids:
            return "Error: No sensors selected."
    else:
        start_id = request.form['start_id']
        end_id = request.form['end_id']
        if not start_id or not end_id or not zone_name:
            return "Error: All fields are required for sensor configuration."
        sensor_ids = list(range(int(start_id), int(end_id) + 1))

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check for existing sensor configurations
        cursor.execute(
            'SELECT sensor_id FROM sensor_config WHERE channel_id = ? ', (channel_id))
        existing_sensor_ids = set(row['sensor_id']
                                  for row in cursor.fetchall())
        sensor_inserted = False  # Flag to track if any sensor was inserted

        for sensor_id in sensor_ids:
            if sensor_id not in existing_sensor_ids:
                cursor.execute('INSERT INTO sensor_config (channel_id, sensor_id, zone_name, lat, long) VALUES (?, ?, ?, ?, ?)',
                               (channel_id, sensor_id, zone_name, lat, long))
                sensor_inserted = True  # Set flag to True if an insertion occurs
        conn.commit()
        conn.close()

        if sensor_inserted:
            flash("Sensor(s) added successfully", "success")
        # first run process
        for sensor_id in sensor_ids:
            print(sensor_id)
            # first run process
            # get port info form database based on chanel id
            serial_port, baudrate, bytesize, parity, stopbits = get_serial_config(
                channel_id)
            # print(f"Serial Port: {serial_port}, Baudrate: {baudrate}, Bytesize: {bytesize}, "
            # f"Parity: {parity}, Stopbits: {stopbits}")
            # serial = manager.RS_485_Handler('/dev/ttyAMA3', 115200, 8, 'N', 2, 7, buffer_clear_time=0.002)
            serial = manager.RS_485_Handler(
                serial_port, baudrate, bytesize, parity, stopbits,  buffer_clear_time=0.002)
            serial.serial_connect()
            data_buffer = manager.data_buffer_manager()
            modbus_function = manager.Sensor_function()
            result = get_sensor_details(
                serial, data_buffer, modbus_function, sensor_id, channel_id)
            print(result)
            time.sleep(0.2)

        # first run process
        # update baudrate
         # Update baudrate for all sensors on this channel
        try:
            # Update baudrate for all sensors on this channel
            from update_baudrate_in_db import update_baudrate
            success, message = update_baudrate(channel_id)
            if success:
                flash(f"Baudrate updated successfully: {message}", "success")
            else:
                flash(f"Baudrate update warning: {message}", "warning")

            update_master_firstrun(channel_id=channel_id, first_run=True)
            time.sleep(0.01)

        except Exception as e:
            print(f"Error updating baudrate: {e}")
            flash(f"Warning: Baudrate update failed: {e}", "warning")
        # update baudrate

        update_master_firstrun(channel_id=channel_id, first_run=True)
        time.sleep(0.01)

    except sqlite3.Error as e:
        flash(f"Error: {e}", "error")
        return f"Error: {e}"

    return redirect(url_for('sensor'))


@app.route('/add_selected_sensors', methods=['POST'])
def add_selected_sensors():
    try:
        data = request.get_json()
        channel_id = data.get('channel_id')
        sensors = data.get('sensors', [])
        zone_name = data.get('zone_name')
        lat = data.get('lat')
        long = data.get('long')

        if not channel_id or not zone_name or not lat or not long:
            return jsonify({"success": False, "message": "Missing required fields."})

        conn = get_db_connection()
        cursor = conn.cursor()

        # Check for existing sensor configurations
        cursor.execute(
            'SELECT sensor_id FROM sensor_config WHERE channel_id = ?', (channel_id,))
        existing_sensor_ids = set(row['sensor_id']
                                  for row in cursor.fetchall())

        sensor_inserted = False

        for sensor_id in sensors:
            if int(sensor_id) not in existing_sensor_ids:

                print(sensor_id)
                cursor.execute(
                    'INSERT INTO sensor_config (channel_id, sensor_id, zone_name, lat, long) VALUES (?, ?, ?, ?, ?)',
                    (channel_id, sensor_id, zone_name, lat, long),
                )
                sensor_inserted = True
        conn.commit()
        conn.close()
        # first run process
        for sensor_id in sensors:
            # get port info form database based on chanel id
            serial_port, baudrate, bytesize, parity, stopbits = get_serial_config(
                channel_id)
            # print(f"Serial Port: {serial_port}, Baudrate: {baudrate}, Bytesize: {bytesize}, "
            # f"Parity: {parity}, Stopbits: {stopbits}")
            # serial = manager.RS_485_Handler('/dev/ttyAMA3', 115200, 8, 'N', 2, 7, buffer_clear_time=0.002)
            serial = manager.RS_485_Handler(
                serial_port, baudrate, bytesize, parity, stopbits,  buffer_clear_time=0.002)
            serial.serial_connect()
            data_buffer = manager.data_buffer_manager()
            modbus_function = manager.Sensor_function()
            result = get_sensor_details(
                serial, data_buffer, modbus_function, sensor_id, channel_id)
            print(result)
            time.sleep(0.2)
        # first run process
       # update baudrate
         # Update baudrate for all sensors on this channel
        try:
            # Update baudrate for all sensors on this channel
            from update_baudrate_in_db import update_baudrate
            success, message = update_baudrate(channel_id)
            if success:
                flash(f"Baudrate updated successfully: {message}", "success")
            else:
                flash(f"Baudrate update warning: {message}", "warning")

            update_master_firstrun(channel_id=channel_id, first_run=True)
            time.sleep(0.01)

        except Exception as e:
            print(f"Error updating baudrate: {e}")
            flash(f"Warning: Baudrate update failed: {e}", "warning")
        # update baudrate

        if sensor_inserted:
            # flash("Sensor(s) added successfully", "success")
            return jsonify({"success": True, "message": "Sensors added successfully!"})
        else:
            # flash("No new sensors were added.", "error")
            return jsonify({"success": False, "message": "No new sensors were added."})

    except Exception as e:
        return jsonify({"success": False, "message": str(e)})


@app.route('/update_alarm_count', methods=['POST'])
def update_alarm_count_route():
    data = request.json
    continuous_alarm_count = data.get('continuous_alarm_count')
    continuous_disconnect_count = data.get('continuous_disconnect_count')

    try:
        # Assuming you have a function `update_alarm_count` to update the counts
        update_alarm_count(1, continuous_alarm_count,
                           continuous_disconnect_count)
        return jsonify(success=True)
    except Exception as e:
        return jsonify(success=False, error=str(e))


@app.route('/update_sensor', methods=['POST'])
def update_sensor():
    channel_id = request.form['update_channel_id']
    sensor_id = request.form['update_sensor_id']
    continuous_alarm_count = request.form['continuous_alarm_count']
    continuous_disconnect_count = request.form['continuous_disconnect_count']
    new_channel_id = request.form['channel_id']
    new_lat = request.form['lat']
    new_long = request.form['long']
    new_zone_name = request.form['zone_name']

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        print(channel_id, sensor_id, new_lat, new_long, new_zone_name)
        # Update the sensor configuration
        cursor.execute('''UPDATE sensor_config
                          SET  lat = ?, long = ?, zone_name = ?
                          WHERE channel_id = ? AND sensor_id = ?''',
                       (new_lat, new_long, new_zone_name, channel_id, sensor_id))
        flash("Configuration updated successfully.", "success")
        conn.commit()
        conn.close()
        # update_alarm_count(1,continuous_alarm_count,continuous_disconnect_count)

        current_datetime = datetime.now()
        current_datetime_str = current_datetime.strftime("%Y-%m-%d %H:%M:%S")
        update_lastupdated(id=1, last_updated=current_datetime_str)

    except sqlite3.Error as e:
        flash(f"Error: {e}", "error")
        return f"Error: {e}"

    return redirect(url_for('sensor'))


# csv update function
def get_db_connection():
    conn = sqlite3.connect('master.db')
    conn.row_factory = sqlite3.Row
    return conn


@app.route('/upload_csv', methods=['POST'])
def upload_csv():
    if 'file' not in request.files:
        flash("No file part", "error")
        return redirect(request.url)

    file = request.files['file']
    if file.filename == '':
        flash("No selected file", "error")
        return redirect(request.url)

    if file and file.filename.endswith('.csv'):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            file_stream = io.StringIO(
                file.stream.read().decode("UTF8"), newline=None)
            csv_reader = csv.DictReader(file_stream)

            for row in csv_reader:
                sensor_id = row['Sensor ID']
                channel_id = row['Channel ID']
                lat = row['Latitude']
                long = row['Longitude']

                # Check if the entry already exists
                cursor.execute('SELECT COUNT(*) FROM sensor_config WHERE sensor_id = ? AND channel_id = ?',
                               (sensor_id, channel_id))
                result = cursor.fetchone()

                if result[0] > 0:
                    # Update lat and long if the record exists
                    cursor.execute('UPDATE sensor_config SET lat = ?, long = ? WHERE sensor_id = ? AND channel_id = ?',
                                   (lat, long, sensor_id, channel_id))
                else:
                    # Insert new record if it doesn't exist
                    cursor.execute('INSERT INTO sensor_config (sensor_id, channel_id, lat, long) VALUES (?, ?, ?, ?)',
                                   (sensor_id, channel_id, lat, long))

            conn.commit()
            conn.close()

            # startup sequence
            # get port info form database based on chanel id
            serial_port, baudrate, bytesize, parity, stopbits = get_serial_config(
                channel_id)
            # print(f"Serial Port: {serial_port}, Baudrate: {baudrate}, Bytesize: {bytesize}, "
            # f"Parity: {parity}, Stopbits: {stopbits}")
            # serial = manager.RS_485_Handler('/dev/ttyAMA3', 115200, 8, 'N', 2, 7, buffer_clear_time=0.002)
            serial = manager.RS_485_Handler(
                serial_port, baudrate, bytesize, parity, stopbits,  buffer_clear_time=0.002)
            serial.serial_connect()
            data_buffer = manager.data_buffer_manager()
            modbus_function = manager.Sensor_function()
            result = get_sensor_details(
                serial, data_buffer, modbus_function, sensor_id, channel_id)
            print(result)
            time.sleep(0.2)
            # startup sequence

            flash("CSV data uploaded and inserted successfully", "success")
        except sqlite3.Error as e:
            flash(f"Error: {e}", "error")
            return redirect(request.url)

    else:
        flash("Invalid file format", "error")

    return redirect(url_for('sensor'))
# csv update function


@app.route('/sensor/delete', methods=['DELETE'])
def delete_sensor_configuration():
    try:
        # Get channel_id and sensor_id from the request
        channel_id = request.args.get('channel_id')
        sensor_id = request.args.get('sensor_id')

        # Ensure both channel_id and sensor_id are provided
        if not channel_id or not sensor_id:
            flash("Missing channel_id or sensor_id", "error")
            return "Missing channel_id or sensor_id", 400

        # Connect to the database and try deleting the sensor configuration
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'DELETE FROM sensor_config WHERE channel_id = ? AND sensor_id = ?', (channel_id, sensor_id))

        # If no rows were deleted, log an error and return 404
        if cursor.rowcount == 0:
            flash(
                f"Sensor configuration not found for channel_id {channel_id} and sensor_id {sensor_id}", "error")
            return f"Sensor configuration not found for channel_id {channel_id} and sensor_id {sensor_id}", 404

        # Commit the changes and close the connection
        conn.commit()
        conn.close()

        # Flash success message
        # flash(f"Sensor configuration for channel_id {channel_id} and sensor_id {sensor_id} deleted successfully.", "success")
        flash("sensor deleted", "success")

        return '', 204  # Success

    except Exception as e:
        # Log any error and flash an error message
        flash(f"Error deleting sensor configuration: {e}", "error")
        return f"Error deleting sensor configuration: {e}", 500


def get_record_by_relay(serial_id):
    conn = sqlite3.connect('master.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM relay WHERE serial_id = ?', (serial_id,))
    record = cursor.fetchone()
    conn.close()
    return record


@app.route('/ioboard', methods=['GET', 'POST'])
def ioboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))  # Redirect to login if not logged in
    update_uptime()
    update_appversion(id=1, app_version="3.0")
    serial_id = 1
    record = get_record_by_relay(serial_id)
    if record:
        input_relay = record[25]  # Assuming `input_relay` is at index 25
        # Print in the server console
        print(f"Input relay value is: {input_relay}")

    if request.method == 'POST':
        id = request.form.get('id')
        serial_id = request.form.get('serial_id')
        serial_port = request.form.get('serial_port')
        baudrate = request.form.get('baudrate')
        bytesize = request.form.get('bytesize')
        parity = request.form.get('parity')
        stopbits = request.form.get('stopbits')
        power_down_time = request.form.get('power_down_time')
        power_up_time = request.form.get('power_up_time')
        input_relay = request.form.get('input_relay')
        print(id, serial_id, serial_port, baudrate, bytesize, parity,
              stopbits, power_down_time, power_up_time, input_relay)

        if not get_record_by_relay(serial_id):
            return render_template('ioboard.html', record=record, message=f"No record found with serial_id {serial_id} to update.")
        try:
            if (serial_id == '1'):

                execute_query('''
                        UPDATE relay
                        SET id = ?, serial_port = ?, baudrate = ?, bytesize = ?, 
                            parity = ?, stopbits = ?, power_down_time = ?, power_up_time = ?,input_relay= ?
                        WHERE serial_id = ?
                    ''', (
                    id, serial_port, baudrate, bytesize, parity, stopbits,
                    power_down_time, power_up_time, input_relay,  1
                ))

                flash(f"Id:{serial_id} updated successfully.", "success")

            return redirect(url_for('ioboard'))

        except sqlite3.Error as e:
            return render_template('ioboard.html', record=record, message=f"Error updating relay table: {e}")

    return render_template('ioboard.html', record=record)

# mqtt


def start_io_board_service():
    try:
        # Change directory to the desired path
        os.chdir('/home/pi/A1Fence/')

        # Run the command to start the io_board.service
        result = subprocess.run("sudo systemctl start io_board.service".split(
        ), capture_output=True, text=True, check=True)

        # Check if the command was successful
        if result.returncode == 0:
            print("io_board.service started successfully.")
            return result.stdout
        else:
            print("Failed to start io_board.service.")
            return result.stderr

    except subprocess.CalledProcessError as e:
        print(f"An error occurred: {e}")
        return str(e)


@app.route('/get_relay_status', methods=['GET'])
def get_relay_status():
    conn = sqlite3.connect('master.db')
    cursor = conn.cursor()
    cursor.execute(
        "SELECT r1, r2, r3, r4, r5, r6, r7, r8 FROM relay WHERE id=1")
    status = cursor.fetchone()
    conn.close()

    if status:
        return jsonify({'status': 'success', 'data': status})
    return jsonify({'status': 'error', 'message': 'No data found'})

# @app.route('/get_input_status', methods=['GET'])
# def get_input_status():
#     conn = sqlite3.connect('master.db')
#     cursor = conn.cursor()
#     cursor.execute("SELECT * FROM relay_trigger")
#     data = cursor.fetchone()
#     conn.close()
#     if data:
#         return jsonify({'status': 'success', 'inputs': data})
#     return jsonify({'status': 'error', 'message': 'No data found'})


@app.route('/get_input_status', methods=['GET'])
def get_input_status():
    """Fetch input status from relay table AND configuration from relay_trigger table"""
    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Get real-time status from relay table
        cursor.execute(
            "SELECT in1, in2, in3, in4, in5, in6, in7, in8 FROM relay WHERE id = 1")
        relay_row = cursor.fetchone()

        # Get configuration from relay_trigger table
        cursor.execute("""
            SELECT input_id, alias, condition, output_id, duration 
            FROM relay_trigger 
            ORDER BY input_id
        """)
        config_rows = cursor.fetchall()

        conn.close()

        # Create a map of configurations by input_id
        config_map = {}
        for row in config_rows:
            input_id = row[0]
            config_map[input_id] = {
                'alias': row[1] or '',
                'condition': row[2],  # 'true', 'false', or 'null'
                'output_id': row[3],
                'duration': row[4]
            }

        # Build final response merging both sources
        inputs = []
        for i in range(8):
            input_id = i + 1  # 1-8

            # Get real-time status
            status = 'ON' if (relay_row and relay_row[i]) else 'OFF'

            # Get configuration
            config = config_map.get(input_id, {
                'alias': '',
                'condition': 'null',
                'output_id': 5,
                'duration': 0
            })

            # Convert condition string to boolean/null for frontend
            cond_str = config.get('condition', 'null')
            if cond_str == 'true':
                condition = True
            elif cond_str == 'false':
                condition = False
            else:
                condition = None

            inputs.append({
                'index': i,  # 0-7 for frontend
                'status': status,
                'name': config.get('alias', ''),
                'condition': condition,
                'output': config.get('output_id', 5),
                'duration': config.get('duration', 0)
            })

        return jsonify({'status': 'success', 'inputs': inputs})

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Error: {str(e)}'}), 500


# @app.route('/save_input_config', methods=['POST'])
# def save_input_config():
#     """Save input configuration to relay_trigger table"""
#     try:
#         payload = request.get_json(force=True) or {}
#         inputs = payload.get('inputs', [])

#         if not isinstance(inputs, list):
#             return jsonify({'status': 'error', 'message': 'Invalid payload: inputs must be a list'}), 400

#         inserted = 0
#         updated = 0
#         ignored = 0

#         conn = sqlite3.connect('master.db')
#         cursor = conn.cursor()

#         # Ensure unique index on input_id to avoid duplicates
#         cursor.execute("""
#             CREATE UNIQUE INDEX IF NOT EXISTS ux_relay_trigger_input_id
#             ON relay_trigger (input_id)
#         """)

#         for inp in inputs:
#             # parse index (frontend sends 0..7)
#             idx_raw = inp.get('index')
#             try:
#                 idx = int(idx_raw)
#             except (TypeError, ValueError):
#                 ignored += 1
#                 continue

#             # Map 0..7 -> 1..8 for database
#             if 0 <= idx <= 7:
#                 db_idx = idx + 1
#             elif 1 <= idx <= 8:
#                 db_idx = idx
#             else:
#                 ignored += 1
#                 continue

#             # alias
#             alias = inp.get('alias') or ''
#             if not isinstance(alias, str):
#                 alias = str(alias)

#             # normalize condition -> 'true' | 'false' | 'null'
#             cond = inp.get('condition')
#             if cond is True or str(cond).lower() == 'true':
#                 cond_str = 'true'
#             elif cond is False or str(cond).lower() == 'false':
#                 cond_str = 'false'
#             else:
#                 cond_str = 'null'

#             # output_id
#             output = inp.get('output')
#             try:
#                 output_id = int(output) if output is not None else 5
#             except (TypeError, ValueError):
#                 output_id = 5

#             # duration
#             duration = inp.get('duration', 0)
#             try:
#                 duration = int(duration)
#             except (TypeError, ValueError):
#                 duration = 0

#             # Check existence and update/insert
#             cursor.execute("SELECT 1 FROM relay_trigger WHERE input_id = ?", (db_idx,))
#             exists = cursor.fetchone() is not None

#             if exists:
#                 cursor.execute("""
#                     UPDATE relay_trigger
#                        SET alias = ?, condition = ?, output_id = ?, duration = ?
#                      WHERE input_id = ?
#                 """, (alias, cond_str, output_id, duration, db_idx))
#                 updated += 1
#             else:
#                 cursor.execute("""
#                     INSERT INTO relay_trigger (input_id, alias, condition, output_id, duration)
#                     VALUES (?, ?, ?, ?, ?)
#                 """, (db_idx, alias, cond_str, output_id, duration))
#                 inserted += 1

#         conn.commit()
#         conn.close()

#         return jsonify({
#             'status': 'success',
#             'message': f'Configuration saved successfully! (Inserted: {inserted}, Updated: {updated}, Ignored: {ignored})',
#             'inserted': inserted,
#             'updated': updated,
#             'ignored': ignored
#         }), 200

#     except Exception as e:
#         return jsonify({'status': 'error', 'message': f'Error saving: {str(e)}'}), 500


@app.route('/ioservice')
def ioservice():
    """Render IO service page with merged data from both tables"""
    if 'user_id' not in session:
        return redirect(url_for('login'))

    serial_id = 1
    system_mode = get_input_mode(serial_id)

    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Get real-time status from relay table
        cursor.execute(
            "SELECT in1, in2, in3, in4, in5, in6, in7, in8 FROM relay WHERE id = 1")
        relay_row = cursor.fetchone()

        # Get configuration from relay_trigger table
        cursor.execute("""
            SELECT input_id, alias, condition, output_id, duration 
            FROM relay_trigger 
            ORDER BY input_id
        """)
        config_rows = cursor.fetchall()

        conn.close()

        # Create a map of configurations by input_id
        config_map = {}
        for row in config_rows:
            input_id = row[0]
            config_map[input_id] = {
                'alias': row[1] or '',
                'condition': row[2],
                'output_id': row[3],
                'duration': row[4]
            }

        # Build input_status merging both sources
        input_status = []
        for i in range(8):
            input_id = i + 1  # 1-8

            # Get real-time status
            status = 'ON' if (relay_row and relay_row[i]) else 'OFF'

            # Get configuration
            config = config_map.get(input_id, {
                'alias': f'Input {input_id}',
                'condition': 'null',
                'output_id': 5,
                'duration': 0
            })

            # Convert condition string to boolean/null
            cond_str = config.get('condition', 'null')
            if cond_str == 'true':
                condition = True
            elif cond_str == 'false':
                condition = False
            else:
                condition = None

            input_status.append({
                'index': i,  # 0-7 for template
                'status': status,
                'name': config.get('alias', f'Input {input_id}'),
                'condition': condition,
                'output': config.get('output_id', 5),
                'duration': config.get('duration', 0)
            })

    except Exception as e:
        input_status = None
        print(f"Error fetching relay status: {e}")

    return render_template('ioservice.html', input_status=input_status, system_mode=system_mode)


# @app.route('/save_input_names', methods=['POST'])
# def save_input_names():
#     try:
#         # Get the updated names from the form
#         updated_names = {
#             f"Input{i+1}": request.form.get(f"input_name_{i+1}", f"Input{i+1}")
#             for i in range(8)
#         }

#         # Save to JSON file
#         filepath = '/home/pi/A1Fence/input_relay_name.json'
#         with open(filepath, 'w') as f:
#             json.dump(updated_names, f, indent=4)

#         return jsonify({'status': 'success', 'message': 'Input names saved successfully'})
#     except Exception as e:
#         return jsonify({'status': 'error', 'message': f'Error saving input names: {str(e)}'})


# @app.route('/save_input_config', methods=['POST'])
# def save_input_config():
#     try:
#         # Get the updated inputs from the form
#         inputs = request.json.get('inputs', [])
#         print(inputs)
#         conn = sqlite3.connect('master.db')
#         cursor = conn.cursor()
#         cursor.execute("insert into relay_trigger (serial_id, input_index, mode) values (?,?,?)", (1, inputs[0]['index'], inputs[0]['mode']))
#         input_status = cursor.fetchone()

#         if input_status:
#             input_status = [{'index': i+1, 'status': 'ON' if status else 'OFF'} for i, status in enumerate(input_status)]
#         conn.close()


#     except Exception as e:
#         return jsonify({'status': 'error', 'message': f'Error saving input names: {str(e)}'})


@app.route('/save_input_config', methods=['POST'])
def save_input_config():
    try:
        payload = request.get_json(force=True) or {}
        inputs = payload.get('inputs', [])

        if not isinstance(inputs, list):
            return jsonify({'status': 'error', 'message': 'Invalid payload: inputs must be a list'}), 400

        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Ensure unique index on input_id
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS ux_relay_trigger_input_id
            ON relay_trigger (input_id)
        """)

        for inp in inputs:
            idx_raw = inp.get('index')
            try:
                idx = int(idx_raw)
            except (TypeError, ValueError):
                continue

            if 0 <= idx <= 7:
                idx += 1
            elif not (1 <= idx <= 8):
                continue

            alias = str(inp.get('alias', ''))
            cond = str(inp.get('condition')).lower()
            cond_str = 'true' if cond == 'true' else 'false' if cond == 'false' else 'null'

            try:
                output_id = int(inp.get('output')) if inp.get(
                    'output') is not None else None
            except (TypeError, ValueError):
                output_id = None

            try:
                duration = int(inp.get('duration', 0))
            except (TypeError, ValueError):
                duration = 0

            cursor.execute(
                "SELECT 1 FROM relay_trigger WHERE input_id = ?", (idx,))
            if cursor.fetchone():
                cursor.execute("""
                    UPDATE relay_trigger
                    SET alias = ?, condition = ?, output_id = ?, duration = ?
                    WHERE input_id = ?
                """, (alias, cond_str, output_id, duration, idx))
            else:
                cursor.execute("""
                    INSERT INTO relay_trigger (input_id, alias, condition, output_id, duration)
                    VALUES (?, ?, ?, ?, ?)
                """, (idx, alias, cond_str, output_id, duration))

        conn.commit()
        conn.close()

        return jsonify({'status': 'success', 'message': 'Input configuration saved successfully'}), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Error saving input config: {str(e)}'}), 500


@app.route('/send_io_mqtt_command', methods=['POST'])
def send_io_mqtt_command():
    channel = request.form.get('channel')
    state = request.form.get('state')

    if channel is None or state is None:
        return jsonify({'status': 'error', 'message': 'Invalid input'})

    message = f"{channel}-{state}"

    # start io board service before send command
    output = start_io_board_service()
    print(output)
    # start io board service before send command

    MQTT_BROKER = get_mqtt_ip_address(1)
    print(MQTT_BROKER)
    MQTT_PORT = get_mqtt_port(1)
    print(MQTT_PORT)
    MQTT_TOPIC = 'IOBoard/RelayBoard'
    MQTT_USERNAME = 'a1fence'
    MQTT_PASSWORD = 'A1Fence@123'

    client = mqtt.Client()

    def on_connect(client, userdata, flags, rc):
        print("Connected with result code " + str(rc))

    client.on_connect = on_connect
    client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    client.loop_start()
    client.publish(MQTT_TOPIC, message)
    return jsonify({'status': 'success', 'message': f"Message '{message}' sent to topic '{MQTT_TOPIC}'"})

# mqtt

# treeview


def get_data_from_db():
    conn = sqlite3.connect('master.db')
    cursor = conn.cursor()

    # Fetch Master data
    cursor.execute("SELECT id, ip_address FROM my_config WHERE serial_id=1")
    master = cursor.fetchone()

    # Fetch Channel 1 data
    cursor.execute("SELECT id, ip_address FROM master WHERE channel_id=1")
    channel_1 = cursor.fetchone()

    cursor.execute("SELECT sensor_id FROM sensor_config WHERE channel_id=1")
    sensors_1 = cursor.fetchall()

    # Fetch Channel 2 data
    cursor.execute("SELECT id, ip_address FROM master WHERE channel_id=2")
    channel_2 = cursor.fetchone()

    cursor.execute("SELECT sensor_id FROM sensor_config WHERE channel_id=2")
    sensors_2 = cursor.fetchall()

    conn.close()

    return {
        "master": master,
        "channel_1": {
            "id": channel_1[0],
            "ip_address": channel_1[1],
            "sensors": [sensor[0] for sensor in sensors_1]
        },
        "channel_2": {
            "id": channel_2[0],
            "ip_address": channel_2[1],
            "sensors": [sensor[0] for sensor in sensors_2]
        }
    }


@app.route('/configurationmap')
def configurationmap():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    data = get_data_from_db()
    return render_template('configurationmap.html', data=data)

# treeview


# change sensor baudrate
@app.route('/change_baudrate', methods=['POST'])
def change_baudrate():
    try:
        channel_id = int(request.form.get('channel_id'))
        baudrate_option = int(request.form.get('baudrate'))

        # Call the Python script with subprocess
        result = subprocess.run(
            ['python', 'change_baudrate.py', str(
                channel_id), str(baudrate_option)],
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            return render_template('sensorfirmware.html', baudrate_message="Baudrate changed successfully!")
        else:
            return render_template('sensorfirmware.html', baudrate_message=f"Error: {result.stderr}")

    except Exception as e:
        return render_template('sensorfirmware.html', baudrate_message=f"Failed to change baudrate: {str(e)}")
# change sensor baudrate


@app.route('/sensorfirmware', methods=['GET', 'POST'])
def sensorfirmware():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        # Handle file upload
        file = request.files['file']
        if file:
            file_ext = os.path.splitext(file.filename)[1]
            if file_ext.lower() != '.bin':
                return render_template('sensorfirmware.html', message="Invalid file type. Please upload a .bin file.")
            # Set the path where you want to save the file
            file_path = os.path.join(file.filename)
            file.save(file_path)

        # Get sensor range from form input
        sensor_range_start = request.form['sensorRangeStart']
        sensor_range_end = request.form['sensorRangeEnd']
        print(sensor_range_start)
        print(sensor_range_end)
        # Get the serial port from form input
        Serport = request.form['serialPort']

        # Static parameter
        ByteSize = "8"

        try:
            if sensor_range_end:  # If end range is provided
                start_time = time.time()

                for i in range(int(sensor_range_start), int(sensor_range_end)+1):
                    upload_File(file_path, Serport, str(i))
                    # Sleep between uploads to avoid overloading the system
                    time.sleep(0.1)

                end_time = time.time() - start_time
                print("Total Time taken: ", end_time)
            else:
                upload_File(file_path, Serport,  sensor_range_start)

            current_datetime = datetime.now()
            current_datetime_str = current_datetime.strftime(
                "%Y-%m-%d %H:%M:%S")
            update_lastupdated(id=1, last_updated=current_datetime_str)

        except Exception as e:
            return redirect(url_for('sensorfirmware'))

        return render_template('sensorfirmware.html', message="File uploaded and firmware updated successfully!")
    return render_template('sensorfirmware.html')


# encryption & decryption
# Default location for the key file (hidden folder in the user's home directory)
KEY_FOLDER = os.path.expanduser('~/.key')
KEY_PATH = os.path.join(KEY_FOLDER, 'fernet_key')

# Ensure the key folder exists
if not os.path.exists(KEY_FOLDER):
    os.makedirs(KEY_FOLDER)

# Generate and store the key if it doesn't already exist


def generate_and_store_key():
    # Check if key already exists in the default location
    if os.path.exists(KEY_PATH):
        print("Key already exists in the default location. Skipping key generation.")
        return

    # Generate a new Fernet encryption key
    key = Fernet.generate_key()
    print("Your generated key:", key.decode())

    # Store the key in the default location
    with open(KEY_PATH, 'wb') as key_file:
        key_file.write(key)  # Save the key as bytes

    print(f"Key has been saved to {KEY_PATH}. It will persist across reboots.")

# Load the key from the default location


def load_key():
    if not os.path.exists(KEY_PATH):
        raise ValueError(
            f"Encryption key not found in {KEY_PATH}. Please generate the key first.")

    with open(KEY_PATH, 'rb') as key_file:
        key = key_file.read()  # Load the key as bytes
    return key

# Encrypt data using the loaded key


def encrypt_data(data):
    key = load_key()
    fernet = Fernet(key)
    encrypted_data = fernet.encrypt(data.encode())  # Encrypt the string data
    return encrypted_data


# Decrypt data using the loaded key
def decrypt_data(encrypted_data):
    key = load_key()
    fernet = Fernet(key)
    decrypted_data = fernet.decrypt(
        encrypted_data).decode()  # Decrypt the data to string
    return decrypted_data

# ecnryption and decryption method


# vms configuration

@app.route('/vmsconfiguration', methods=['GET', 'POST'])
def vmsconfiguration():
    message = ""

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        generate_and_store_key()
        # Get form data
        integration = request.form['integration']
        ip_address = request.form.get('ip_address', '')
        username = request.form['username']
        password = request.form['password']
        port = int(request.form['port'])
        apikey = request.form['apikey']
        # Get checkbox values (default to 0 if not checked)
        temperature_alarm = 1 if 'temperature_alarm' in request.form else 0
        disconnect_alarm = 1 if 'disconnect_alarm' in request.form else 0
        # Encrypt password
        encrypted = encrypt_data(password)

        try:
            conn = sqlite3.connect('master.db')
            cursor = conn.cursor()

            # Check if the integration already exists
            cursor.execute(
                "SELECT * FROM vmsconfiguration WHERE integration = ?", (integration,))
            existing_record = cursor.fetchone()

            if existing_record:
                # Update existing entry
                cursor.execute('''
                    UPDATE vmsconfiguration
                    SET ip_address = ?, username = ?, password = ?, port = ?, apikey = ?,temperature_alarm = ?, disconnect_alarm = ?
                    WHERE integration = ?
                ''', (ip_address, username, encrypted, port, apikey, temperature_alarm, disconnect_alarm, integration))

                message = "Configuration updated successfully."
                # message = "Integration already exists."
            else:
                # Insert new entry since it doesn't exist
                cursor.execute('''
                    INSERT INTO vmsconfiguration (integration, ip_address, username, password, port, apikey, temperature_alarm, disconnect_alarm)
                    VALUES (?, ?, ?, ?, ?, ?,?,?)
                ''', (integration, ip_address, username, encrypted, port, apikey, temperature_alarm, disconnect_alarm))

                message = "Configuration saved successfully."
            conn.commit()
        except Exception as e:
            print(f"Error: {e}")
            conn.rollback()
            message = "An error occurred while saving the configuration."

        finally:
            conn.close()
            current_datetime = datetime.now()
            current_datetime_str = current_datetime.strftime(
                "%Y-%m-%d %H:%M:%S")
            update_lastupdated(id=1, last_updated=current_datetime_str)

    if request.method == 'GET':
        message = ""  # Clear the message on GET request

    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Fetch all integrations from the table
        cursor.execute("SELECT integration FROM vmsconfiguration")
        integrations = cursor.fetchall()

        # Populate the services dictionary with integration names
        services = {integration[0]: integration[0]
                    for integration in integrations}

        # Fetch the status of each service
        service_statuses = {}
        for name in services.keys():
            if name == 'milestone.service':
                # For milestone, check both channel services
                service_statuses[name] = get_service_status2(name)
            else:
                service_statuses[name] = get_service_status2(name)

    except Exception as e:
        print(f"Error: {e}")
        message = "An error occurred while retrieving services."

    finally:
        conn.close()

    return render_template('vmsconfiguration.html', message=message, services=services, service_statuses=service_statuses)


@app.route('/get_configuration/<integration>', methods=['GET'])
def get_configuration(integration):
    try:
        print(integration)
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Fetch the configuration based on integration
        cursor.execute(
            "SELECT * FROM vmsconfiguration WHERE integration = ?", (integration,))
        config = cursor.fetchone()
        print(config)
        # Check if the configuration exists
        if config:
            # Decrypt the password before sending it
            # decrypted_password = decrypt_password(config[3])
            decrypted = decrypt_data(config[3])

            config_data = {
                'integration': config[0],
                'ip_address': config[1],
                'username': config[2],
                'password': decrypted,
                'port': config[4],
                'apikey': config[5],
                'temperature_alarm': config[6],
                'disconnect_alarm': config[7]

            }
            return jsonify(config_data)
        else:
            return jsonify({'error': 'Configuration not found'}), 404

    except Exception as e:
        print(f"Error: {e}")
        return jsonify({'error': 'An error occurred while retrieving the configuration'}), 500

    finally:
        conn.close()


@app.route('/delete_service/<integration>', methods=['POST'])
def delete_service(integration):
    message = ""
    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Delete the integration from the vmsconfiguration table
        cursor.execute(
            "DELETE FROM vmsconfiguration WHERE integration = ?", (integration,))
        conn.commit()
        message = "Integration deleted successfully."

    except Exception as e:
        print(f"Error: {e}")
        conn.rollback()
        message = "An error occurred while deleting the configuration."

    finally:
        conn.close()

    return jsonify({"message": message})


# vms configuration

# ptz  camera

# add camera
@app.route('/add-camera', methods=['POST'])
def add_camera():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401

    data = request.get_json()
    camera_id = data.get('camera_id')
    ip_address = data.get('ip_address')
    username = data.get('username')
    password = data.get('password')
    # Default to 0 if not provided
    temperature_alarm = data.get('temperature_alarm', 0)
    # Default to 0 if not provided
    disconnect_alarm = data.get('disconnect_alarm', 0)
    # Encrypt password
    encrypted_pass = encrypt_data(password)
    encrypted_username = encrypt_data(username)
    encrypted_ipaddress = encrypt_data(ip_address)

    if not all([camera_id, ip_address, username, password]):
        return jsonify({'success': False, 'error': 'All fields are required'}), 400

    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Check if the IP address already exists
        cursor.execute(
            "SELECT COUNT(*) FROM camera_config WHERE ipaddress = ?", (ip_address,))
        if cursor.fetchone()[0] > 0:
            conn.close()
            return jsonify({'success': False, 'error': 'IP address already exists in the database'}), 400

        # Insert the data if validation passes
        cursor.execute("""
            INSERT INTO camera_config (id, ipaddress, username, password,temperature_alarm, disconnect_alarm)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (camera_id, encrypted_ipaddress, encrypted_username, encrypted_pass, temperature_alarm, disconnect_alarm))
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
# add camera
# update camera


@app.route('/update-camera', methods=['POST'])
def update_camera():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401

    data = request.get_json()
    camera_id = data.get('camera_id')
    ip_address = data.get('ip_address')
    username = data.get('username')
    password = data.get('password')
    # Default to 0 if not provided
    temperature_alarm = data.get('temperature_alarm', 0)
    # Default to 0 if not provided
    disconnect_alarm = data.get('disconnect_alarm', 0)
    # Encrypt the new data
    encrypted_pass = encrypt_data(password)
    encrypted_username = encrypt_data(username)
    encrypted_ipaddress = encrypt_data(ip_address)

    if not all([camera_id, ip_address, username, password]):
        return jsonify({'success': False, 'error': 'All fields are required'}), 400

    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Update camera data in the database
        cursor.execute("""
            UPDATE camera_config
            SET ipaddress = ?, username = ?, password = ?, temperature_alarm = ?, disconnect_alarm = ?
            WHERE id = ?
        """, (encrypted_ipaddress, encrypted_username, encrypted_pass, temperature_alarm, disconnect_alarm, camera_id))
        conn.commit()
        conn.close()

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# update camera
# delete camera


@app.route('/delete-camera', methods=['POST'])
def delete_camera():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401

    data = request.get_json()
    camera_id = data.get('camera_id')

    if not camera_id:
        return jsonify({'success': False, 'error': 'Camera ID is required'}), 400

    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Check if the camera exists
        cursor.execute(
            "SELECT COUNT(*) FROM camera_config WHERE id = ?", (camera_id,))
        if cursor.fetchone()[0] == 0:
            conn.close()
            return jsonify({'success': False, 'error': 'Camera not found'}), 404

        # Delete the camera
        cursor.execute("DELETE FROM camera_config WHERE id = ?", (camera_id,))
        conn.commit()
        conn.close()

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
# delete camera

# ptz configuration default page
# Load the encryption key

# if application run 'python app.py'


def load_key2():
    key_path = os.path.expanduser('~/.key/fernet_key')
    if not os.path.exists(key_path):
        raise ValueError(
            "Encryption key not found. Please generate the key first.")

    with open(key_path, 'rb') as key_file:
        return key_file.read()


# if application run 'python app.py'
'''
## if application run 'sudo python app.py' or 'sudo python3 app.py'

def load_key2():
    key_path = "/home/pi/.key/fernet_key"  # Explicitly set the path
    if not os.path.exists(key_path):
        raise ValueError("Encryption key not found. Please generate the key first.")
    
    with open(key_path, 'rb') as key_file:
        return key_file.read()
'''
# if application run 'sudo python app.py' or 'sudo python3 app.py'

# Decrypt data function


def decrypt_data2(encrypted_data):
    key = load_key()
    fernet = Fernet(key)
    return fernet.decrypt(encrypted_data).decode()


'''
def decrypt_data2(encrypted_data):
    key = load_key2()
    fernet = Fernet(key)
    return fernet.decrypt(encrypted_data).decode()
'''


@app.route('/ptzconfiguration', methods=['GET', 'POST'])
def ptzconfiguration():
    if 'user_id' not in session:
        return redirect(url_for('login'))  # Redirect to login if not logged in

    conn = sqlite3.connect('master.db')
    cursor = conn.cursor()

    # Fetch and decrypt camera configuration data
    cursor.execute(
        "SELECT id, ipaddress, username, password, temperature_alarm, disconnect_alarm FROM camera_config")
    encrypted_camera_data = cursor.fetchall()

    camera_data = []
    for row in encrypted_camera_data:
        decrypted_row = (
            row[0],  # id (not encrypted)
            decrypt_data2(row[1]),  # Decrypt IP address
            decrypt_data2(row[2]),  # Decrypt username
            decrypt_data2(row[3]),   # Decrypt password
            row[4],  # temperature_alarm
            row[5]
        )
        camera_data.append(decrypted_row)

    # Fetch sensor data
    cursor.execute("SELECT channel_id, sensor_id FROM sensor_config")
    sensor_data = cursor.fetchall()

    # Fetch sensor PTZ configuration
    cursor.execute(
        "SELECT sensor_id, channel_id, cam_id, cam_pan, cam_tilt, cam_zoom FROM sensor_config")
    sensor_config_data = cursor.fetchall()

    # Fetch test preset list

    test_presets = []
    for row in sensor_config_data:
        if row[3] is not None and row[4] is not None and row[5] is not None:  # Check pan, tilt, zoom
            test_presets.append({
                'channel_id': row[1],
                'sensor_id': row[0],
                'cam_id': row[2],
                'pan': row[3],
                'tilt': row[4],
                'zoom': row[5]
            })

    # Fetch test preset list

    default_sensor = sensor_data[0] if sensor_data else ('-', '-')

    conn.close()

    return render_template(
        'ptzconfiguration.html',
        camera_data=camera_data,
        sensor_data=sensor_data,
        sensor_config_data=sensor_config_data,
        default_sensor=default_sensor,
        test_presets=test_presets  # Add test presets to template
    )
# ptz configuration in default page

# test preset list


@app.route('/get_test_presets', methods=['GET'])
def get_test_presets():
    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        cursor.execute("SELECT sensor_id, channel_id, cam_id, cam_pan, cam_tilt, cam_zoom FROM sensor_config WHERE cam_pan IS NOT NULL AND cam_tilt IS NOT NULL AND cam_zoom IS NOT NULL")
        sensor_config_data = cursor.fetchall()

        test_presets = []
        for row in sensor_config_data:
            test_presets.append({
                'channel_id': row[1],
                'sensor_id': row[0],
                'cam_id': row[2],
                'pan': row[3],
                'tilt': row[4],
                'zoom': row[5]
            })

        conn.close()
        return jsonify(test_presets)
    except Exception as e:
        return jsonify({"error": str(e)})
# test preset list

# camera stream
# Dictionary to keep track of active streams


# continuous move camera
# Global variables to store camera credentials and ONVIF objects
CAMERA_IP = None
USERNAME = None
PASSWORD = None
WSDL_PATH = "/home/pi/A1Fence/wsdl"  # Example: "C:\\Users\\YourUsername\\wsdl"

# ONVIF objects
camera = None
media = None
ptz = None
profile = None
token = None
# continuous move camera

active_streams = {}

# Function to generate live stream frames


def generate_frames(rtsp_url, ip):
    cap = cv2.VideoCapture(rtsp_url)
    if not cap.isOpened():
        print(f"Error: Could not open video stream for {ip}")
        del active_streams[ip]  # Remove from active streams
        return

    try:
        frame_skip = 2  # Skip every other frame to reduce frame rate
        frame_count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                print(f"Error: Failed to capture image for {ip}")
                break

            frame_count += 1
            if frame_count % frame_skip != 0:
                continue  # Skip frames to reduce frame rate

            frame = cv2.resize(frame, (800, 600))  # Slightly larger resolution
            # frame = cv2.resize(frame, (640, 480))
            _, buffer = cv2.imencode(
                # Adjust quality
                '.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    finally:
        cap.release()
        del active_streams[ip]  # Remove stream when finished

# Route for live video feed


@app.route('/video_feed')
def video_feed():
    global CAMERA_IP, USERNAME, PASSWORD, camera, media, ptz, profile, token

    ip = request.args.get('ip')
    username = request.args.get('username')
    password = request.args.get('password')

    if not ip or not username or not password:
        return "Missing camera credentials", 400

    # Encode '@' in the password for RTSP URL
    encoded_password = password.replace("@", "%40")
    rtsp_url = f"rtsp://{username}:{encoded_password}@{ip}:554"

    # Check if the camera stream is already running
    if ip in active_streams:
        return jsonify({"error": "Camera stream is already running. Please close the running stream before starting a new one."}), 409
    # continuous move camera
    # Save camera credentials and initialize ONVIF objects
    CAMERA_IP = ip
    USERNAME = username
    PASSWORD = password

    # Initialize ONVIF camera
    camera = ONVIFCamera(CAMERA_IP, 80, USERNAME, PASSWORD, WSDL_PATH)
    media = camera.create_media_service()
    ptz = camera.create_ptz_service()
    profile = media.GetProfiles()[0]
    token = profile.token  # Get profile token
    # continuous move camera
    # Mark stream as active
    active_streams[ip] = True
    return Response(generate_frames(rtsp_url, ip), mimetype='multipart/x-mixed-replace; boundary=frame')

# Route to check active stream status


@app.route('/check_stream_status')
def check_stream_status():
    ip = request.args.get('ip')
    if ip in active_streams:
        return jsonify({"status": "active"})
    return jsonify({"status": "inactive"})
# camera stream

# refresh table after save preset


@app.route('/get_sensor_config', methods=['GET'])
def get_sensor_config():
    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        cursor.execute(
            "SELECT sensor_id, channel_id, cam_id, cam_pan, cam_tilt, cam_zoom FROM sensor_config")
        sensor_config_data = cursor.fetchall()

        conn.close()

        # Convert data into a list of dictionaries
        result = [
            {
                "sensor_id": row[0],
                "channel_id": row[1],
                "cam_id": row[2],
                "cam_pan": row[3],
                "cam_tilt": row[4],
                "cam_zoom": row[5]
            }
            for row in sensor_config_data
        ]

        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)})
# refresh table after save preset
# save ptz position in database


@app.route('/save_preset', methods=['POST'])
def save_preset():
    data = request.get_json()
    cam_id = data.get('cam_id')
    cam_pan = round(float(data.get('cam_pan')), 6)
    cam_tilt = round(float(data.get('cam_tilt')), 6)
    cam_zoom = round(float(data.get('cam_zoom')), 6)
    channel_id = data.get('channel_id')
    sensor_id = data.get('sensor_id')
    # Validate required fields
    if None in (cam_id, channel_id, sensor_id):
        return jsonify({"error": "Missing required fields (cam_id, channel_id, or sensor_id)"}), 400
    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        # Update the sensor_config table
        cursor.execute("""
            UPDATE sensor_config 
            SET cam_id = ?, cam_pan = ?, cam_tilt = ?, cam_zoom = ?
            WHERE channel_id = ? AND sensor_id = ?
        """, (cam_id, cam_pan, cam_tilt, cam_zoom, channel_id, sensor_id))

        conn.commit()
        conn.close()

        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)})
# save ptz position in database

# delete preset


@app.route('/delete_preset', methods=['POST'])
def delete_preset():
    data = request.get_json()
    channel_id = data.get('channel_id')
    sensor_id = data.get('sensor_id')

    try:
        conn = sqlite3.connect('master.db')
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE sensor_config 
            SET cam_pan = NULL, cam_tilt = NULL, cam_zoom = NULL,cam_id= NULL
            WHERE channel_id = ? AND sensor_id = ?
        """, (channel_id, sensor_id))

        conn.commit()
        conn.close()

        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)})
# delete preset

# get ptz position


@app.route('/get_ptz_position', methods=['POST'])
def get_ptz_position():
    data = request.get_json()
    ip = data.get('ip')
    username = data.get('username')
    password = data.get('password')

    try:
        # Run the getptzposition.py script as a subprocess and capture the output
        result = subprocess.run(
            ['python3', '/home/pi/A1Fence/getptzposition.py',
                ip, '80', username, password],
            capture_output=True, text=True
        )

        # Parse the output (which should be in JSON format)
        ptz_data = json.loads(result.stdout)

        # Return the PTZ data to the frontend
        return jsonify(ptz_data)
    except Exception as e:
        return jsonify({"error": str(e)})
# get ptz position


# movetoptzposition
@app.route('/move_ptz', methods=['POST'])
def move_ptz():
    data = request.get_json()
    camera_ip = data.get('camera_ip')
    username = data.get('username')
    password = data.get('password')
    pan = data.get('pan')
    tilt = data.get('tilt')
    zoom = data.get('zoom')

    # Prepare the command to call the Python script
    command = [
        'python3', '/home/pi/A1Fence/movetoptzposition.py',
        camera_ip, username, password, str(pan), str(tilt), str(zoom)
    ]

    try:
        # Run the Python script using subprocess
        subprocess.run(command, check=True)
        return json.dumps({'status': 'success'})
    except subprocess.CalledProcessError as e:
        print(f"Error: {e}")
        return json.dumps({'status': 'error'}), 500
# movetoptzposition

# move camera
# Camera credentials
# CAMERA_IP = "192.168.1.108"
# USERNAME = "admin"
# PASSWORD = "admin@123"
# WSDL_PATH = r"D:\python#\ptz web\wsdl"
# WSDL_PATH = "/home/pi/A1Fence/wsdl"  # Example: "C:\\Users\\YourUsername\\wsdl"

# Connect to the camera
# camera = ONVIFCamera(CAMERA_IP, 80, USERNAME, PASSWORD, WSDL_PATH)
# media = camera.create_media_service()
# ptz = camera.create_ptz_service()
# profile = media.GetProfiles()[0]
# token = profile.token  # Get profile token

# Move PTZ camera continuously


def move_camera(direction, speed=0.5):
    global ptz, token
    request = ptz.create_type("ContinuousMove")
    request.ProfileToken = token
    request.Velocity = ptz.GetStatus({"ProfileToken": token}).Position

    # Reset movement values
    request.Velocity.PanTilt.x = 0
    request.Velocity.PanTilt.y = 0
    request.Velocity.Zoom = None  # Ensure zoom is only set when needed

    if direction in ["left", "right", "up", "down"]:
        request.Velocity.Zoom = None  # Prevent unintended zoom
        if direction == "left":
            request.Velocity.PanTilt.x = -speed
        elif direction == "right":
            request.Velocity.PanTilt.x = speed
        elif direction == "up":
            request.Velocity.PanTilt.y = speed
        elif direction == "down":
            request.Velocity.PanTilt.y = -speed
    elif direction in ["zoom_in", "zoom_out"]:
        request.Velocity.Zoom = ptz.GetStatus(
            {"ProfileToken": token}).Position.Zoom
        if direction == "zoom_in":
            request.Velocity.Zoom.x = speed
        elif direction == "zoom_out":
            request.Velocity.Zoom.x = -speed

    ptz.ContinuousMove(request)

# Stop PTZ movement


def stop_camera():
    global ptz, token
    request = ptz.create_type("Stop")
    request.ProfileToken = token
    request.PanTilt = True
    request.Zoom = True
    ptz.Stop(request)

# Flask routes


@app.route("/move", methods=["POST"])
def move():
    data = request.json
    direction = data.get("direction")
    speed = data.get("speed", 0.5)
    move_camera(direction, speed)
    return jsonify({"status": "moving", "direction": direction})


@app.route("/stop", methods=["POST"])
def stop():
    stop_camera()
    return jsonify({"status": "stopped"})
# move camera

# ptz camera


if __name__ == '__main__':
    generate_and_store_key()
    init_database()  # Initialize the database with required tables if not exist
    # create_input_relay_json()  # Create the JSON file
    app.run(host='0.0.0.0', port=54321, debug=True)
