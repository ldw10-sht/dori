# [시행착오 기록] 초음파 센서 거리 측정 (개선판)
# 응답이 늦는 호환 센서도 받도록 대기 시간을 늘리고, 3번 재서 가운데 값을 씀
from machine import Pin, time_pulse_us
from time import sleep, sleep_us, sleep_ms

TRIG_PIN = 14
ECHO_PIN = 15
INTERVAL = 0.2

trig = Pin(TRIG_PIN, Pin.OUT, value=0)
echo = Pin(ECHO_PIN, Pin.IN, Pin.PULL_DOWN)


def measure_once():
    trig.value(0)
    sleep_us(5)
    trig.value(1)
    sleep_us(15)                        # 일부 호환 센서는 10us보다 길어야 반응
    trig.value(0)
    t = time_pulse_us(echo, 1, 60000)   # 응답이 늦는 센서도 기다림
    if t < 0:
        return t                        # -2: 응답 없음, -1: 너무 김
    cm = t / 58.0
    if cm < 2 or cm > 400:
        return -3                       # 유효 범위 밖
    return cm


def measure():
    """3번 재서 정상 값의 가운데 값을 돌려줌"""
    vals, last_err = [], -2
    for _ in range(3):
        r = measure_once()
        if r > 0:
            vals.append(r)
        else:
            last_err = r
        sleep_ms(60)                    # 이전 초음파 잔향이 사라질 때까지
    if not vals:
        return last_err
    vals.sort()
    return vals[len(vals) // 2]


print("거리 측정 시작 (멈춤: Ctrl+C)")
try:
    while True:
        d = measure()
        if d == -2:
            print("응답 없음 - 전원(VBUS 5V)과 ECHO 배선 확인")
        elif d == -1:
            print("ECHO가 너무 오래 HIGH")
        elif d == -3:
            print("범위 밖 - 센서 앞 10~30cm에 평평한 물체를 두세요")
        else:
            print("거리: {:.1f} cm".format(d))
        sleep(INTERVAL)
except KeyboardInterrupt:
    print("정지")
