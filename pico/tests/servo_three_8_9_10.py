# GP8, GP9, GP10 서보 3개 테스트 (MicroPython)
from machine import Pin, PWM
from time import sleep

# ---------- 설정 ----------
# (핀, 기본 위치, 돌아갈 위치, 대기 초)
SERVOS = [
    (8, 180, 0, 3),
    (9, 0, 15, 3),
    (10, 0, 60, 1),
]
TOGETHER = False    # True: 3개 동시에 / False: 하나씩 차례로
REPEAT = False      # True면 계속 반복

MIN_MS = 0.6        # 0도 펄스
MAX_MS = 2.4        # 180도 펄스
STEP = 5            # 한 번에 움직이는 각도
DELAY = 0.02        # 각도 간격(초), 클수록 천천히
PAUSE = 0.5         # 서보 사이 대기(초)
# --------------------------


class Servo:
    def __init__(self, pin, home, target, hold):
        self.pin = pin
        self.home = home
        self.target = target
        self.hold = hold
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


servos = [Servo(*cfg) for cfg in SERVOS]

try:
    sleep(1)
    while True:
        if TOGETHER:
            print("서보 3개 동시에 회전")
            move_all([(s, s.target) for s in servos])
            hold = max(s.hold for s in servos)
            print("{}초 대기".format(hold))
            sleep(hold)
            print("기본 위치로 복귀")
            move_all([(s, s.home) for s in servos])
        else:
            for s in servos:
                print("GP{} 서보: {}도 -> {}도".format(s.pin, s.home, s.target))
                move_all([(s, s.target)])
                print("  {}초 대기".format(s.hold))
                sleep(s.hold)
                print("  기본 위치({}도)로 복귀".format(s.home))
                move_all([(s, s.home)])
                sleep(PAUSE)
        if not REPEAT:
            break
        sleep(1)
    print("완료")
except KeyboardInterrupt:
    print("정지")
finally:
    for s in servos:
        s.pwm.deinit()
