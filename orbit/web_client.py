#
# WebClient
# Requires micropython.umqtt.simple library
#
import ubinascii, machine
from network import WLAN, STA_IF
from time import sleep
from umqtt.simple import MQTTClient
try:
    from typing import Callable
except ImportError:
    pass  # MicroPython — annotations still work as strings


# MQTT Information
MQTT_BROKER = "broker.hivemq.com" 
MQTT_PORT = 1883
CLIENT_ID_BASE = "orbit_pico"

client_id = "orbit_pico_" + ubinascii.hexlify(machine.unique_id()).decode()

# TODO: should this be a derivation?
# TODO: redirect callback so that strings are provided

class WebClient:
    def __init__(self,
                 network_name: str,
                 password: str,
                 id: str,
                 subscribe_topic: str = "",
                 publish_topic: str = "",
                 receive_command_func: Callable[[str, str], None] | None = None,
                 execute_code: bool = True) -> None:
        self._id: str = id
        self._subscribe_topic: str = subscribe_topic
        self._publish_topic: str = publish_topic
        self._receive_command_func: Callable[[str, str], None] | None = receive_command_func
        self._execute_code = execute_code
        
        self._connect_to_wifi(network_name=network_name, password=password)
        sleep(1)
        self._connect_mqtt()
        
    def _connect_to_wifi(self, network_name: str, password: str) -> None:
        wlan: WLAN = WLAN(STA_IF)
        wlan.active(True)
        wlan.connect(network_name, password)
        print("Connecting to WiFi", end="")
        while not wlan.isconnected():
            print(".", end="")
            sleep(0.5)
        print("\nConnected! IP:", wlan.ifconfig()[0])
        ip, subnet, gateway, dns = wlan.ifconfig()
        print(f"\nIP: {ip}  DNS: {dns}")
        
    def _connect_mqtt(self) -> None:
        client_id: str = CLIENT_ID_BASE + ubinascii.hexlify(machine.unique_id()).decode()
        print(f'Connecting to MQTT with client id {client_id}')
        self.client: MQTTClient = MQTTClient(client_id, MQTT_BROKER, MQTT_PORT)
        self.client.set_callback(self._receive_command_bytes)
        print(f"Connected to broker: {MQTT_BROKER}")

        for attempt in range(5):
            try:
                self.client.connect()
                print(f"Connected to broker: {MQTT_BROKER}")
                break
            except OSError as e:
                print(f"MQTT connect failed (attempt {attempt + 1}): {e}")
                sleep(2)
        else:
            raise RuntimeError("Could not connect to MQTT broker after 5 attempts")
        
        print(f"Connected to broker: {MQTT_BROKER}")
        if self._subscribe_topic :
            self.client.subscribe(self._subscribe_topic.encode())
            print(f"Subscribed to: {self._subscribe_topic}")
            self.client.subscribe(self._get_execute_topic().encode())
            print(f"Subscribed to: {self._get_execute_topic()}")
        
    def _get_execute_topic(self) -> str:
        return self._subscribe_topic + '/code'
        
    def _receive_command_bytes(self, topic, message) -> None:
        print(f'topic: {topic}')
        if self._execute_code and topic.decode() == self._get_execute_topic():
            print('executing code!')
            try:
                exec(message)
                print("Program finished OK")
            except Exception as e:
                print("Error:", e)
                
            if self._publish_topic:
                self.publish(self._publish_topic, 'Code received.')
            return
        
        if self._receive_command_func is not None:
            self._receive_command_func(topic.decode(), message.decode())
        
    def check_command(self) -> None:
        self.client.check_msg()
        
    def publish(self, topic: str = '', message: str = 'No message') -> None:
        if topic == '': topic = self._publish_topic
        if not topic:
            print('Attempt to publish message with not topic')
        self.client.publish(topic.encode(), message.encode())
        print(f"Published: {message}")