# GP9 서보: 0도 -> 30도 (MicroPython)
from machine import Pin, PWM
from time import sleep

SERVO_PIN = 9
START = 0           # 시작(초기) 각도
END = 30            # 도착 각도

MIN_MS = 0.6        # 0도 펄스
MAX_MS = 2.4        # 180도 펄스
STEP = 2            # 한 번에 움직이는 각도 (조금만 돌리니 작게)
DELAY = 0.02        # 각도 간격(초), 클수록 천천히

servo = PWM(Pin(SERVO_PIN))
servo.freq(50)


def set_angle(angle):
    angle = max(0, min(180, angle))
    pulse_ms = MIN_MS + (MAX_MS - MIN_MS) * angle / 180
    servo.duty_u16(int(pulse_ms / 20 * 65535))


try:
    print("GP{} 서보: {}도 위치로 이동".format(SERVO_PIN, START))
    set_angle(START)
    sleep(1)

    print("GP{} 서보: {}도 -> {}도".format(SERVO_PIN, START, END))
    step = STEP if END > START else -STEP
    for a in range(START, END + step, step):
        set_angle(a)
        sleep(DELAY)
    set_angle(END)
    sleep(0.5)
    print("완료")
except KeyboardInterrupt:
    print("정지")
finally:
    servo.deinit()
