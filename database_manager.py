import sqlite3
import time


class DatabaseHandler:
    """
    The DatabaseHandler class provides methods for interacting with an SQLite database.

    :ivar conn: SQLite database connection object.
    :vartype conn: sqlite3.Connection
    :ivar cursor: SQLite database cursor object.
    :vartype cursor: sqlite3.Cursor
    """

    def __init__(self, db_file):
        """
        Initialize the DatabaseHandler with the specified SQLite database file.

        :param db_file: The path to the SQLite database file.
        :type db_file: str
        """

        try:
            self.conn = sqlite3.connect(db_file)
            self.cursor = self.conn.cursor()
        except sqlite3.Error as e:
            print("Error connecting to database:", e)

    def create_master_table(self):
        """
        Create Master Table
        """
        try:
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS master (
                    id INTEGER PRIMARY KEY,
                    channel_id INTEGER,
                    serial_id TEXT,
                    serial_port TEXT,
                    baudrate INTEGER DEFAULT 115200,
                    bytesize INTEGER DEFAULT 8,
                    parity TEXT DEFAULT 'N',
                    stopbits INTEGER DEFAULT 2,
                    ip_address TEXT,
                    tcp_port INTEGER,
                    mqtt_port INTEGER DEFAULT 1883,
                    sensors INTEGER
                )
            ''')
        except sqlite3.Error as e:
            print("Error creating master table:", e)

    def create_my_config_table(self):
        """
        Create My Config Table
        """
        try:
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS my_config (
                    id INTEGER PRIMARY KEY,
                    serial_id TEXT,
                    ip_address TEXT,
                    tcp_port_1 INTEGER DEFAULT 12345,
                    tcp_port_2 INTEGER DEFAULT 12346,       
                    http_port INTEGER DEFAULT 80,
                    https_port INTEGER DEFAULT 8080,
                    mqtt_port INTEGER DEFAULT 1883,
                    configurator_port INTEGER DEFAULT 54321,
                    out_of_sync INTEGER DEFAULT 5,
                    master_down INTEGER DEFAULT 11,
                    listener_timeout INTEGER DEFAULT 5,
                    continuous_alarm_count INTEGER DEFAULT 3,
                    continuous_disconnect_count INTEGER DEFAULT 3,
                    alarm_duration INTEGER DEFAULT 30
                )
            ''')
        except sqlite3.Error as e:
            print("Error creating master table:", e)

    def create_relay_table(self):
        """
        Create Relay Table
        """

        try:
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS relay (
                    id INTEGER PRIMARY KEY,
                    serial_port TEXT,
                    baudrate INTEGER DEFAULT 115200,
                    bytesize INTEGER DEFAULT 8,
                    parity TEXT DEFAULT 'N',
                    stopbits INTEGER DEFAULT 2,
                    power_down_time INTEGER DEFAULT 2,
                    power_up_time INTEGER DEFAULT 7
                )
            ''')
        except sqlite3.Error as e:
            print("Error creating master table:", e)

    def init_database(self):
        """
        Initialize the necessary tables if they don't exist.
        """

        try:
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS master (
                    id INTEGER PRIMARY KEY,
                    channel_id INTEGER,
                    serial_id TEXT,
                    serial_port TEXT,
                    baudrate INTEGER DEFAULT 115200,
                    bytesize INTEGER DEFAULT 8,
                    parity TEXT DEFAULT 'N',
                    stopbits INTEGER DEFAULT 2,
                    ip_address TEXT,
                    tcp_port INTEGER,
                    mqtt_port INTEGER DEFAULT 1883,
                    sensors INTEGER
                )
            ''')

            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS my_config (
                    id INTEGER PRIMARY KEY,
                    serial_id TEXT,
                    ip_address TEXT,
                    tcp_port_1 INTEGER DEFAULT 12345,
                    tcp_port_2 INTEGER DEFAULT 12346,       
                    http_port INTEGER DEFAULT 80,
                    https_port INTEGER DEFAULT 8080,
                    mqtt_port INTEGER DEFAULT 1883,
                    configurator_port INTEGER DEFAULT 54321,
                    out_of_sync INTEGER DEFAULT 5,
                    master_down INTEGER DEFAULT 11,
                    listener_timeout INTEGER DEFAULT 5,
                    continuous_alarm_count INTEGER DEFAULT 3,
                    continuous_disconnect_count INTEGER DEFAULT 3,
                    alarm_duration INTEGER DEFAULT 30
                )
            ''')

            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS relay (
                    id INTEGER PRIMARY KEY,
                    serial_port TEXT,
                    baudrate INTEGER DEFAULT 115200,
                    bytesize INTEGER DEFAULT 8,
                    parity TEXT DEFAULT 'N',
                    stopbits INTEGER DEFAULT 2,
                    power_down_time INTEGER DEFAULT 2,
                    power_up_time INTEGER DEFAULT 7
                )
            ''')

            self.conn.commit()
        except sqlite3.Error as e:
            print("Error initializing database tables:", e)

    def insert_master(self, master_id, channel_id, serial_id, serial_port, ip_address, tcp_port, sensors,
                      mqtt_port=1883, baudrate=115200, bytesize=8, parity="N", stopbits=2):
        """
        Insert data into the master table.

        :param master_id: The ID of the master device that is connected to the specified channel.
        :type master_id: int
        :param channel_id: The ID of the channel. Channels serve as logical pathways for data transmission within the system, aiding in identifying the source or destination of the data.
        :type channel_id: int
        :param serial_id: The serial ID. This is serial identifier for the specific serial device connected to the system.
        :type serial_id: str
        :param serial_port: The serial port. Specifies the physical port through which serial communication is established.
        :type serial_port: str
        :param baudrate: Baud rate of the serial connection. It determines the speed at which data is transmitted over the serial communication.
        :type baudrate: int
        :param bytesize: Number of data bits. Specifies the size of each character in the serial communication.
        :type bytesize: int
        :param parity: Parity setting for error checking.
        :type parity: str
        :param stopbits: Number of stop bits. Specifies the number of bits used to indicate the end of a data frame in serial communication.
        :type stopbits: int
        :param ip_address: The IP address of the master device for socket/MQTT communication.
        :type ip_address: str
        :param tcp_port: The TCP port for socket communication.
        :type tcp_port: int
        :param sensors: The number of sensors connected to the master.
        :type sensors: int
        :param mqtt_port: The MQTT port for MQTT communication. Default is 1883.
        :type mqtt_port: int
        """

        query = '''
            INSERT INTO master (id, channel_id, serial_id, serial_port, baudrate, bytesize, parity, stopbits,
                               ip_address, tcp_port, mqtt_port, sensors)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        values = (master_id, channel_id, serial_id, serial_port, baudrate, bytesize, parity, stopbits,
                  ip_address, tcp_port, mqtt_port, sensors)
        try:
            self.cursor.execute(query, values)
            self.conn.commit()  # Commit the transaction
        except sqlite3.Error as e:
            print("Error inserting into master table:", e)

    def insert_my_config(self, master_id, serial_id, ip_address, tcp_port_1=12345, tcp_port_2=12346, http_port=80,
                         https_port=8080, mqtt_port=1883, configurator_port=54321, out_of_sync=5,
                         master_down=9, listener_timeout=5, continuous_alarm_count=3, continuous_disconnect_count=3,
                         alarm_duration=30):
        """
        Insert data into the my_config table.

        :param master_id: Master Id of current Master.
        :type master_id: int
        :param serial_id: The serial ID of current Master.
        :type serial_id: str
        :param ip_address: The IP address of current Master.
        :type ip_address: str
        :param tcp_port_1: The TCP port 1. Default is 12345.
        :type tcp_port_1: int
        :param tcp_port_2: The TCP port 2. Default is 12346.
        :type tcp_port_2: int
        :param http_port: The HTTP port. Default is 80.
        :type http_port: int
        :param https_port: The HTTPS port. Default is 8080.
        :type https_port: int
        :param mqtt_port: The MQTT port. Default is 1883.
        :type mqtt_port: int
        :param configurator_port: The port where configurator is hosted. Default is 54321.
        :type configurator_port: int
        :param out_of_sync: The out of sync value. Default is 5.
        :type out_of_sync: int
        :param master_down: The master down value. Default is 9.
        :type master_down: int
        :param listener_timeout: The listener timeout value. Default is 5.
        :type listener_timeout: int
        :param continuous_alarm_count: The continuous alarm count. Default is 3.
        :type continuous_alarm_count: int
        :param continuous_disconnect_count: The continuous disconnect count. Default is 3.
        :type continuous_disconnect_count: int
        :param alarm_duration: The alarm duration. Default is 30.
        :type alarm_duration: int
        """

        query = '''
            INSERT INTO my_config (id, serial_id, ip_address, tcp_port_1, tcp_port_2, http_port, https_port,
                                   mqtt_port, configurator_port, out_of_sync, master_down, listener_timeout, continuous_alarm_count,
                                   continuous_disconnect_count, alarm_duration)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        values = (master_id, serial_id, ip_address, tcp_port_1, tcp_port_2, http_port, https_port, mqtt_port,
                  configurator_port, out_of_sync, master_down, listener_timeout, continuous_alarm_count,
                  continuous_disconnect_count,
                  alarm_duration)
        try:
            self.cursor.execute(query, values)
            self.conn.commit()
        except sqlite3.Error as e:
            print("Error inserting into my_config table:", e)

    def insert_relay(self, relay_id, serial_port, baudrate=115200, bytesize=8, parity='N', stopbits=2,
                     power_down_time=2, power_up_time=7):
        """
        Insert data into the relay table.

        :param relay_id: The Relay Id. Specifies the physical port through which channel is connected.
        :type relay_id: str
        :param serial_port: The serial port. Specifies the physical port through which serial communication is established.
        :type serial_port: str
        :param baudrate: Baud rate of the serial connection. It determines the speed at which data is transmitted over the serial communication.
        :type baudrate: int
        :param bytesize: Number of data bits. Specifies the size of each character in the serial communication.
        :type bytesize: int
        :param parity: Parity setting for error checking.
        :type parity: str
        :param stopbits: Number of stop bits. Specifies the number of bits used to indicate the end of a data frame in serial communication.
        :type stopbits: int
        :param power_up_time: Number of stop bits. Specifies the number of bits used to indicate the end of a data frame in serial communication.
        :type power_up_time: int
        :param power_down_time: Number of stop bits. Specifies the number of bits used to indicate the end of a data frame in serial communication.
        :type power_down_time: int
        """

        query = '''
            INSERT INTO relay (id, serial_port, baudrate, bytesize, parity, stopbits, power_down_time, power_up_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        '''
        values = (relay_id, serial_port, baudrate, bytesize,
                  parity, stopbits, power_down_time, power_up_time)
        try:
            self.cursor.execute(query, values)
            self.conn.commit()  # Commit the transaction
        except sqlite3.Error as e:
            print("Error inserting into relay table:", e)

    def drop_table(self, table_name):
        """
        Drop the specified table from the database.

        :param table_name: The name of the table to drop.
        :type table_name: str
        """
        try:
            query = f"DROP TABLE IF EXISTS {table_name}"
            self.cursor.execute(query)
            self.conn.commit()
            print(f"Table '{table_name}' dropped successfully.")
        except sqlite3.Error as e:
            print(f"Error dropping table '{table_name}':", e)

    def close_connection(self):
        """8
        Close the database connection.
        """

        try:
            self.conn.close()
        except sqlite3.Error as e:
            print("Error closing database connection:", e)

    def list_tables(self):
        """
        List all tables in the database.

        :return: A list of table names.
        :rtype: list
        """
        try:
            self.cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")
            tables = self.cursor.fetchall()
            return [table[0] for table in tables]
        except sqlite3.Error as e:
            print("Error listing tables:", e)
            return []

    def view_table(self, table_name):
        """
        View the contents of a specified table.

        :param table_name: The name of the table to view.
        :type table_name: str
        """
        try:
            query = f"SELECT * FROM {table_name}"
            self.cursor.execute(query)
            columns = [description[0]
                       for description in self.cursor.description]
            data = self.cursor.fetchall()
            if data:
                print("Contents of", table_name, "table:")
                # Calculate the maximum width for each column
                column_widths = [max(len(str(row[i])) for row in data)
                                 for i in range(len(columns))]
                # Print headers
                for i, column in enumerate(columns):
                    print(f"{column:<{column_widths[i]}}", end="  ")
                print()  # New line after headers
                # Print data rows
                for row in data:
                    for i, value in enumerate(row):
                        print(f"{value:<{column_widths[i]}}", end="  ")
                    print()  # New line after each row
            else:
                print("No data found in", table_name, "table.")
        except sqlite3.Error as e:
            print("Error viewing table:", e)

    def to_dict(self, query, params=None):
        """
        Execute the query and return the result as a dictionary.

        :param query: The SQL query to execute.
        :type query: str
        :param params: The parameters to be used in the query. Default is None.
        :type params: tuple
        :returns: The result of the query as a dictionary.
        :rtype: dict
        """
        try:
            if params is None:
                self.cursor.execute(query)
            else:
                self.cursor.execute(query, params)
            columns = [description[0]
                       for description in self.cursor.description]
            data = self.cursor.fetchone()
            if data:
                return dict(zip(columns, data))
            else:
                return {}
        except sqlite3.Error as e:
            print("Error executing query:", e)
            return {}

    def get_sensors_by_channel(self, channel_id, cac=0, cdc=0, flags=False):
        """
        Retrieve sensors for the given channel ID and return them in a dictionary.


        :param channel_id: The channel ID to filter sensors by.
        :type channel_id: int
        :param cac: Continuous Alarm Count
        :type cac: int
        :param cdc: Continuous Disconnect Count
        :type cdc: int
        :param flags: dictionary with flags
        :type flags: bool
        :returns: A dictionary with sensor data or Number of sensors.
        :rtype: dict or number
        """

        if flags:
            sensors_query = """
            SELECT sensor_id
            FROM sensor_config
            WHERE channel_id = ?
            """

            self.cursor.execute(sensors_query, (channel_id,))
            sensors = self.cursor.fetchall()

            sensor_data = {}

            for sensor_id in sensors:
                sensor_data[sensor_id[0]] = {
                    "query": "",
                    "cac": cac,
                    "cdc": cdc}

            return sensor_data

        else:
            sensors_query = """
                        SELECT sensor_id
                        FROM sensor_config
                        WHERE channel_id = ?
                        """

            self.cursor.execute(sensors_query, (channel_id,))
            sensors = self.cursor.fetchall()

            return [sensor[0] for sensor in sensors]

    def update_sensor(self, sensor_id, channel_id, uid=0, ap_version=0, fusebytes=0, kp1=0, kp2=0, kp3=0):
        if uid == ap_version == fusebytes == 0:
            return

        update_query = "UPDATE sensor_config SET "
        update_fields = []

        if uid != 0:
            update_fields.append(f"uid = '{uid}'")

        if ap_version != 0:
            update_fields.append(f"ap_version = '{ap_version}'")

        if fusebytes != 0:
            update_fields.append(f"fusebytes = '{fusebytes}'")

        if kp1 != 0:
            update_fields.append(f"kp1 = {kp1}")

        if kp2 != 0:
            update_fields.append(f"kp2 = {kp2}")

        if kp3 != 0:
            update_fields.append(f"kp3 = {kp3}")

        update_query += ", ".join(update_fields)
        update_query += f" WHERE sensor_id = {sensor_id} AND channel_id = {channel_id};"

        print(update_query)

        self.cursor.execute(update_query)
        time.sleep(0.5)
        self.conn.commit()


if __name__ == "__main__":
    database_file = "master1.db"
    db_handler = DatabaseHandler(database_file)

    while True:
        print("\nMenu:")
        print("1. View master table")
        print("2. View my_config table")
        print("3. View relay table")
        print("4. Initialize Database")
        print("5. Insert into master table")
        print("6. Insert into my_config table")
        print("7. Insert into relay table")
        print("8. Drop Table")
        print("9. Exit")

        choice = input("Enter your choice: ")

        if choice == "1":
            db_handler.view_table("master")
        elif choice == "2":
            db_handler.view_table("my_config")
        elif choice == "3":
            db_handler.view_table("relay")
        elif choice == "4":
            db_handler.init_database()
            print("Database Initialized")
        elif choice == "5":
            MasterId = int(input("Enter Master ID: "))
            ChannelId = int(input("Enter Channel ID: "))
            SerialId = input("Enter Serial ID: ")
            SerialPort = input("Enter Serial Port: ")
            IpAddress = input("Enter IP Address: ")
            TcpPort = int(input("Enter TCP Port: "))
            Sensors = int(input("Enter Number of Sensors: "))
            MqttPort = int(input("Enter MQTT Port (default 1883): ") or "1883")
            Baudrate = int(
                input("Enter Baudrate (default 115200): ") or "115200")
            Bytesize = int(input("Enter Bytesize (default 8): ") or "8")
            Parity = input("Enter Parity (default 'N'): ") or "N"
            Stopbits = int(input("Enter Stopbits (default 2): ") or "2")
            db_handler.insert_master(MasterId, ChannelId, SerialId, SerialPort, IpAddress, TcpPort, Sensors,
                                     MqttPort, Baudrate, Bytesize, Parity, Stopbits)
        elif choice == "6":
            MasterId = int(input("Enter Master ID: "))
            SerialId = input("Enter Serial ID: ")
            IpAddress = input("Enter IP Address: ")
            TcpPort1 = int(
                input("Enter TCP Port 1 (default 12345): ") or "12345")
            TcpPort2 = int(
                input("Enter TCP Port 2 (default 12346): ") or "12346")
            HttpPort = int(input("Enter HTTP Port (default 80): ") or "80")
            HttpsPort = int(
                input("Enter HTTPS Port (default 8080): ") or "8080")
            MqttPort = int(input("Enter MQTT Port (default 1883): ") or "1883")
            ConfiguratorPort = int(
                input("Enter Configurator Port (default 54321): ") or "54321")
            OutOfSync = int(input("Enter Out of Sync (default 5): ") or "5")
            MasterDown = int(input("Enter Master Down (default 9): ") or "9")
            ListenerTimeout = int(
                input("Enter Listener Timeout (default 5): ") or "5")
            ContinuousAlarmCount = int(
                input("Enter Continuous Alarm Count (default 3): ") or "3")
            ContinuousDisconnectCount = int(
                input("Enter Continuous Disconnect Count (default 3): ") or "3")
            AlarmDuration = int(
                input("Enter Alarm Duration (default 30): ") or "30")
            db_handler.insert_my_config(MasterId, SerialId, IpAddress, TcpPort1, TcpPort2, HttpPort, HttpsPort,
                                        MqttPort, ConfiguratorPort, OutOfSync, MasterDown, ListenerTimeout,
                                        ContinuousAlarmCount, ContinuousDisconnectCount, AlarmDuration)
        elif choice == "7":
            RelayId = input("Enter Relay Id: ")
            SerialPort = input("Enter Serial Port: ")
            Baudrate = int(
                input("Enter Baudrate (default 115200): ") or "115200")
            Bytesize = int(input("Enter Bytesize (default 8): ") or "8")
            Parity = input("Enter Parity (default 'N'): ") or "N"
            Stopbits = int(input("Enter Stopbits (default 2): ") or "2")
            PowerDownTime = int(
                input("Enter Power Down Time (default 2): ") or "2")
            PowerUpTime = int(
                input("Enter Power Up Time (default 7): ") or "7")
            db_handler.insert_relay(
                RelayId, SerialPort, Baudrate, Bytesize, Parity, Stopbits)
        elif choice == "8":
            available_tables = db_handler.list_tables()
            if available_tables:
                print("Available tables:")
                for index, table_name in enumerate(available_tables, 1):
                    print(f"{index}. {table_name}")
                selection = input("Enter the number of the table to drop: ")
                try:
                    selection_index = int(selection)
                    if 1 <= selection_index <= len(available_tables):
                        table_to_drop = available_tables[selection_index - 1]
                        db_handler.drop_table(table_to_drop)
                    else:
                        print("Invalid selection.")
                except ValueError:
                    print("Invalid input. Please enter a number.")
            else:
                print("No tables found in the database.")

        elif choice == "9":
            db_handler.close_connection()
            print("Exiting...")
            break
        else:
            print("Invalid choice. Please enter a valid option.")
