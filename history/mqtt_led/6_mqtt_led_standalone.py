# 노트북 없이 Wi-Fi만으로 동작하는 MQTT LED 제어 (피코에 main.py로 저장) (MicroPython)
# print를 볼 수 없으니 LED 깜빡임으로 상태 표시, 문제가 생기면 재부팅해서 다시 연결
#   0.5초 간격 깜빡임     : Wi-Fi 접속 중
#   빠르게 10번 후 재시작 : Wi-Fi 접속 실패
#   느리게 5번 후 재시작  : 인터넷 또는 MQTT 브로커 연결 실패
#   짧게 3번 후 꺼짐      : 준비 완료
import network
import time
import rp2
from machine import Pin, reset
from umqtt.simple import MQTTClient

rp2.country("KR")

SSID = ""          # Wi-Fi 이름 (2.4GHz)
PASSWORD = ""      # Wi-Fi 비밀번호

BROKER = "broker.hivemq.com"
CLIENT_ID = b"pico-w-CHANGE-ME"
TOPIC_LED = b"CHANGE-ME/pico/led"
TOPIC_STATE = b"CHANGE-ME/pico/state"

led = Pin("LED", Pin.OUT)
wlan = network.WLAN(network.STA_IF)


def blink(n, ms=150):
    for _ in range(n):
        led.on(); time.sleep_ms(ms)
        led.off(); time.sleep_ms(ms)


def connect_wifi():
    wlan.active(True)
    wlan.connect(SSID, PASSWORD)
    for _ in range(30):
        if wlan.isconnected():
            return True
        led.toggle()              # 접속 중: 천천히 깜빡
        time.sleep(0.5)
    return False


def on_message(topic, msg):
    cmd = msg.decode().strip().lower()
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
    return c


# 와이파이 접속 (실패하면 5초 뒤 재부팅해서 다시 시도)
if not connect_wifi():
    blink(10, 80)                 # 와이파이 실패: 빠르게 10번
    time.sleep(5)
    reset()

try:
    client = connect_mqtt()
except OSError:
    blink(5, 300)                 # MQTT 실패: 느리게 5번
    time.sleep(5)
    reset()

led.off()
blink(3)                          # 준비 완료: 3번 깜빡

last_ping = time.ticks_ms()
while True:
    try:
        client.check_msg()
        # 30초마다 핑을 보내 연결 유지
        if time.ticks_diff(time.ticks_ms(), last_ping) > 30000:
            client.ping()
            last_ping = time.ticks_ms()
        if not wlan.isconnected():
            reset()
        time.sleep_ms(100)
    except OSError:
        time.sleep(3)
        reset()                   # 문제가 생기면 재부팅해서 처음부터 다시
