# GP8, GP9 서보 동시에 움직이기 (MicroPython)
from machine import Pin, PWM
from time import sleep

# ---------- 설정 ----------
# (핀, 기본 위치, 돌아갈 위치)
SERVO_8 = (8, 180, 0)
SERVO_9 = (9, 180, 120)
HOLD = 3            # 돈 상태로 기다리는 시간(초)
REPEAT = False      # True면 계속 반복

MIN_MS = 0.6        # 0도 펄스
MAX_MS = 2.4        # 180도 펄스
STEP = 5            # 한 번에 움직이는 각도
DELAY = 0.02        # 각도 간격(초), 클수록 천천히
# --------------------------


class Servo:
    def __init__(self, pin, home, target):
        self.pin = pin
        self.home = home
        self.target = target
        self.pwm = PWM(Pin(pin))
        self.pwm.freq(50)
        self.angle = home
        self.set(home)

    def set(self, angle):
        angle = max(0, min(180, angle))
        pulse_ms = MIN_MS + (MAX_MS - MIN_MS) * angle / 180
        self.pwm.duty_u16(int(pulse_ms / 20 * 65535))
        self.angle = angle


def move_all(pairs):
    """[(서보, 목표각도), ...] 를 한 번에 조금씩 같이 움직임"""
    while True:
        moving = False
        for s, end in pairs:
            if s.angle != end:
                moving = True
                if end > s.angle:
                    s.set(min(end, s.angle + STEP))
                else:
                    s.set(max(end, s.angle - STEP))
        if not moving:
            break
        sleep(DELAY)


s8 = Servo(*SERVO_8)
s9 = Servo(*SERVO_9)

try:
    sleep(1)
    while True:
        print("GP8 {}->{}도, GP9 {}->{}도 동시에".format(s8.home, s8.target, s9.home, s9.target))
        move_all([(s8, s8.target), (s9, s9.target)])
        print("{}초 대기".format(HOLD))
        sleep(HOLD)
        print("원래 위치로 복귀")
        move_all([(s8, s8.home), (s9, s9.home)])
        if not REPEAT:
            break
        sleep(1)
    print("완료")
except KeyboardInterrupt:
    print("정지")
finally:
    for s in (s8, s9):
        s.pwm.deinit()
