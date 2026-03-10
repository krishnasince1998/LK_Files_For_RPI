import paho.mqtt.client as mqtt
import time


class MQTT_Handler:
    def __init__(
        self,
        broker_address,
        port,
        username,
        password,
        client_id="MQTT Client A-1 Fence",
    ):
        self.broker_address = broker_address
        self.port = port
        self.client_username = username
        self.client_password = password
        self.client = mqtt.Client(client_id)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        self.message_callback = None

    def connect(self):
        try:
            self.client.username_pw_set(self.client_username, self.client_password)
            self.client.connect(self.broker_address, self.port)
            self.client.loop_start()

        except Exception as err:
            print(err)

    def disconnect(self):
        self.client.disconnect()

    def on_connect(self, client, userdata, flags, rc):
        print("Connected with result code " + str(rc))

    def on_disconnect(self, client, userdata, rc):
        if rc != 0:
            print("Unexpected disconnection. Trying to reconnect...")
            time.sleep(5)  # Wait for a few seconds before reconnecting
            try:
                self.client.reconnect()
            except Exception as e:
                print("Reconnection attempt failed:", str(e))

    def publish(self, topic, value):
        if self.client.is_connected():
            self.client.publish(topic, value)
        else:
            print("Disconnected")
            pass

    def subscribe(self, topic):
        if self.client.is_connected():
            self.client.subscribe(topic)
            print("Subscribed to topic:", topic)
        else:
            print("Disconnected here")
            pass

    def on_message(self, client, userdata, msg):
        # print("Message Topic:",msg.topic)
        # print("Message Payload:",msg.payload.decode())

        if self.message_callback is not None:
            self.message_callback(msg.topic, msg.payload.decode())

    def set_message_callback(self, callback):
        # Set the message callback function
        self.message_callback = callback

    def run_forever(self):
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            self.client.on_disconnect = self.disconnect()
            self.client.loop_stop()
            print("Disconnected by user")


class MQTT_Topic:
    """
    Simple, type-safe MQTT topic definitions
    """

    # Root wildcards
    ROOT = "#"

    class Kore:
        # Data Topics
        CHANNEL1 = "Master/Data/1/Data"
        CHANNEL2 = "Master/Data/2/Data"

        # Flags Topics
        FLAGS1 = "Master/Data/1/Flags"
        FLAGS2 = "Master/Data/2/Flags"

        # Stats Topics
        STATS = "Master/Stats"

    class Logs:
        INFO = "Master/Logs/INFO"
        WARNING = "Master/Logs/WARN"
        FATAL = "Master/Logs/FATAL"
        ERROR = "Master/Logs/ERROR"

    class IOboard:
        RELAY = "IOBoard/RelayBoard"
        IO_STATUS = "IOBoard/RelayBoard/Status"
