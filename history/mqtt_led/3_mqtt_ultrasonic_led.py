# MQTT로 스마트폰 앱과 연동: 거리값 전송 + LED on/off/auto 명령 받기 (MicroPython)
# 먼저 umqtt.simple 설치 필요 (README.md 참고)
import network
import time
from machine import Pin, time_pulse_us
from umqtt.simple import MQTTClient

SSID = ""          # Wi-Fi 이름 (2.4GHz)
PASSWORD = ""      # Wi-Fi 비밀번호

BROKER = "broker.hivemq.com"     # 테스트용 공개 브로커
PORT = 1883
CLIENT_ID = b"pico-w-CHANGE-ME"  # 겹치지 않게 아무 값
TOPIC_LED = b"CHANGE-ME/pico/led"          # 앱 -> Pico (on / off / auto)
TOPIC_DIST = b"CHANGE-ME/pico/distance"    # Pico -> 앱 (거리)
TOPIC_STATE = b"CHANGE-ME/pico/state"      # Pico -> 앱 (LED 상태)

TRIG = Pin(16, Pin.OUT)
ECHO = Pin(17, Pin.IN)
led = Pin("LED", Pin.OUT)

DETECT_CM = 5
LED_ON_MS = 3000

auto_mode = True
led_until = None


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


def get_distance_cm():
    TRIG.low()
    time.sleep_us(2)
    TRIG.high()
    time.sleep_us(10)
    TRIG.low()
    duration = time_pulse_us(ECHO, 1, 30000)
    if duration < 0:
        return None
    return duration * 0.0343 / 2


def on_message(topic, msg):
    global auto_mode, led_until
    cmd = msg.decode().strip().lower()
    print("수신:", cmd)
    led_until = None
    if cmd == "on":
        auto_mode = False
        led.on()
    elif cmd == "off":
        auto_mode = False
        led.off()
    elif cmd == "auto":
        auto_mode = True
        led.off()


def connect_mqtt():
    client = MQTTClient(CLIENT_ID, BROKER, port=PORT, keepalive=60)
    client.set_callback(on_message)
    client.connect()
    client.subscribe(TOPIC_LED)
    print("MQTT 연결 완료")
    return client


led.off()
connect_wifi()
client = connect_mqtt()
last_pub = time.ticks_ms()
last_state = None

while True:
    try:
        client.check_msg()          # 앱에서 온 명령 확인 (논블로킹)

        dist = get_distance_cm()
        now = time.ticks_ms()

        if auto_mode:
            if led_until is None:
                if dist is not None and dist <= DETECT_CM:
                    led.on()
                    led_until = time.ticks_add(now, LED_ON_MS)
            elif time.ticks_diff(now, led_until) >= 0:
                led.off()
                led_until = None

        # 1초마다 거리 전송
        if time.ticks_diff(now, last_pub) >= 1000:
            text = "-" if dist is None else "{:.1f}".format(dist)
            client.publish(TOPIC_DIST, text)
            last_pub = now

        # LED 상태가 바뀌면 전송
        state = b"ON" if led.value() else b"OFF"
        if state != last_state:
            client.publish(TOPIC_STATE, state)
            last_state = state

        time.sleep_ms(100)

    except OSError as e:
        print("연결 끊김, 재접속:", e)
        time.sleep(3)
        try:
            client = connect_mqtt()
        except OSError:
            pass
