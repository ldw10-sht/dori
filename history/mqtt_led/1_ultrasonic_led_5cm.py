# 초음파 센서(HC-SR04)로 전방 5cm 안에 물체가 감지되면 내장 LED를 3초 켜기 (MicroPython)
# Trig = GP16 (21번 핀), Echo = GP17 (22번 핀, 1kΩ/2kΩ 전압 분배 필요)
from machine import Pin, time_pulse_us
import time

TRIG = Pin(16, Pin.OUT)
ECHO = Pin(17, Pin.IN)
led = Pin("LED", Pin.OUT)   # Pico W/WH 내장 LED (일반 Pico는 Pin(25, Pin.OUT))

DETECT_CM = 5      # 감지 거리 (cm)
LED_ON_SEC = 3     # LED 켜져 있는 시간 (초)


def get_distance_cm():
    TRIG.low()
    time.sleep_us(2)
    TRIG.high()
    time.sleep_us(10)
    TRIG.low()

    # Echo가 HIGH로 유지되는 시간 측정 (타임아웃 30ms)
    duration = time_pulse_us(ECHO, 1, 30000)
    if duration < 0:
        return None  # 측정 실패 / 범위 밖
    return duration * 0.0343 / 2


led.off()

while True:
    dist = get_distance_cm()
    if dist is not None:
        print("거리: {:.1f} cm".format(dist))

    if dist is not None and dist <= DETECT_CM:
        led.on()
        time.sleep(LED_ON_SEC)
        led.off()
    time.sleep_ms(100)
