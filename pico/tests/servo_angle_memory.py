# 서보 각도를 파일에 저장해서 기억하는 코드 (MicroPython)
# 일반 서보는 현재 각도를 읽을 수 없어서, 마지막으로 보낸 각도를 피코 파일에 저장해 둔다
from machine import Pin, PWM
from time import sleep

SERVO_PIN = 9
DEFAULT = 0         # 저장된 값이 없을 때 쓸 각도
TARGET = 30         # 이번에 돌릴 각도

MIN_MS = 0.6
MAX_MS = 2.4
STEP = 2
DELAY = 0.02

FILE = "angle_gp{}.txt".format(SERVO_PIN)

servo = PWM(Pin(SERVO_PIN))
servo.freq(50)


def load_angle():
    try:
        with open(FILE) as f:
            return int(f.read())
    except (OSError, ValueError):
        return DEFAULT


def save_angle(angle):
    with open(FILE, "w") as f:
        f.write(str(angle))


def set_angle(angle):
    angle = max(0, min(180, angle))
    pulse_ms = MIN_MS + (MAX_MS - MIN_MS) * angle / 180
    servo.duty_u16(int(pulse_ms / 20 * 65535))


def move(start, end):
    step = STEP if end > start else -STEP
    for a in range(start, end + step, step):
        set_angle(a)
        sleep(DELAY)
    set_angle(end)
    save_angle(end)


current = load_angle()
print("지금 GP{} 서보 각도 (마지막 저장 값): {}도".format(SERVO_PIN, current))

try:
    set_angle(current)          # 현재 위치 유지 (튀지 않게)
    sleep(0.5)
    print("{}도 -> {}도".format(current, TARGET))
    move(current, TARGET)
    print("완료 - 저장된 각도:", load_angle())
except KeyboardInterrupt:
    print("정지")
finally:
    servo.deinit()
