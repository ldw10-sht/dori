# [시행착오 기록] GP16 서보만 0도 -> 90도 -> 0도 (MicroPython)
# GP16은 이 버전에서 리니어 모터 드라이버 IN1로 쓰던 핀이라, 리니어와 함께 쓰면 핀이 겹침
from machine import Pin, PWM
from time import sleep

SERVO_PIN = 16          # GP16 (물리 21번)

MIN_MS = 0.6            # 0도
MAX_MS = 2.4            # 180도
TARGET_ANGLE = 90       # 돌릴 각도
STEP = 3                # 한 번에 움직이는 각도
DELAY = 0.02            # 각도 간격(초), 클수록 천천히 움직임

servo = PWM(Pin(SERVO_PIN))
servo.freq(50)


def set_angle(angle):
    angle = max(0, min(180, angle))
    pulse_ms = MIN_MS + (MAX_MS - MIN_MS) * angle / 180
    servo.duty_u16(int(pulse_ms / 20 * 65535))


def move(start, end):
    step = STEP if end > start else -STEP
    a = start
    while (step > 0 and a < end) or (step < 0 and a > end):
        set_angle(a)
        sleep(DELAY)
        a += step
    set_angle(end)
    sleep(DELAY)


set_angle(0)            # 시작 위치
sleep(0.5)

try:
    print("서보 동작")
    move(0, TARGET_ANGLE)       # 0 -> 90도
    sleep(0.5)
    move(TARGET_ANGLE, 0)       # 90 -> 0도
    print("완료")
except KeyboardInterrupt:
    servo.deinit()
