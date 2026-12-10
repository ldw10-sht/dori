# 초음파 센서 없이 스마트폰(MQTT)으로 내장 LED만 켜고 끄기 (MicroPython)
import network
import time
from machine import Pin
from umqtt.simple import MQTTClient

SSID = ""          # Wi-Fi 이름 (2.4GHz)
PASSWORD = ""      # Wi-Fi 비밀번호

BROKER = "broker.hivemq.com"
CLIENT_ID = b"pico-w-CHANGE-ME"
TOPIC_LED = b"CHANGE-ME/pico/led"      # 앱 -> Pico (on / off)
TOPIC_STATE = b"CHANGE-ME/pico/state"  # Pico -> 앱 (ON / OFF)

led = Pin("LED", Pin.OUT)
led.off()


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(SSID, PASSWORD)
    for _ in range(20):
        if wlan.isconnected():
            print("와이파이 연결:", wlan.ifconfig()[0])
            return
        time.sleep(1)
    raise RuntimeError("와이파이 연결 실패")


def on_message(topic, msg):
    cmd = msg.decode().strip().lower()
    print("수신:", cmd)
    if cmd == "on":
        led.on()
    elif cmd == "off":
        led.off()
    client.publish(TOPIC_STATE, b"ON" if led.value() else b"OFF")


def connect_mqtt():
    c = MQTTClient(CLIENT_ID, BROKER, port=1883, keepalive=60)
    c.set_callback(on_message)
    c.connect()
    c.subscribe(TOPIC_LED)
    print("MQTT 연결 완료")
    return c


connect_wifi()
client = connect_mqtt()

while True:
    try:
        client.wait_msg()   # 앱에서 명령이 올 때까지 대기
    except OSError as e:
        print("연결 끊김, 재접속:", e)
        time.sleep(3)
        try:
            client = connect_mqtt()
        except OSError:
            pass
