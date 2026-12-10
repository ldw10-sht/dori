# [시행착오 기록] 초음파 센서 거리 측정만 (GP14 = TRIG, GP15 = ECHO)
# 결과: "응답 없음"만 나옴 -> 2_hcsr04_diagnose.py 로 원인 찾기
from machine import Pin, time_pulse_us
from time import sleep, sleep_us

TRIG_PIN = 14
ECHO_PIN = 15
INTERVAL = 0.2      # 측정 간격(초)

trig = Pin(TRIG_PIN, Pin.OUT, value=0)
echo = Pin(ECHO_PIN, Pin.IN)


def measure():
    trig.value(0)
    sleep_us(2)
    trig.value(1)
    sleep_us(10)
    trig.value(0)
    return time_pulse_us(echo, 1, 30000)   # 최대 30ms (약 5m)


print("거리 측정 시작 (멈춤: Ctrl+C)")
try:
    while True:
        t = measure()
        if t == -2:
            print("응답 없음 (ECHO 신호 안 들어옴) / 대기 중 ECHO =", echo.value())
        elif t == -1:
            print("범위 초과 또는 ECHO가 계속 HIGH")
        else:
            print("거리: {:.1f} cm".format(t / 58.0))
        sleep(INTERVAL)
except KeyboardInterrupt:
    print("정지")
