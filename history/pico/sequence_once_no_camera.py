# [시행착오 기록] 카메라 없이 시작하면 한 번만 동작하는 코드
# 서보 GP9 / GP8 / GP12, 리니어 GP18 / GP19 시절 (최종본은 리니어 GP5 / GP4)
# GP9(15도) -> GP8(180도) -> 복귀 -> 리니어 최대/최소 -> GP12(60도) -> 종료
from machine import Pin, PWM
from time import sleep

# ---------- 서보 설정 ----------
# 핀, 기본 위치, 돌아갈 위치
SERVO_9 = (9, 0, 15)
SERVO_8 = (8, 180, 0)
SERVO_12 = (12, 0, 60)

HOLD = 3            # GP9/GP8이 돈 상태로 기다리는 시간(초)
RETURN_HOME = True  # True: 돈 뒤 기본 위치로 복귀 / False: 돈 채로 둠

MIN_MS = 0.6        # 0도 펄스
MAX_MS = 2.4        # 180도 펄스
STEP = 5            # 한 번에 움직이는 각도
DELAY = 0.02        # 각도 간격(초), 클수록 천천히
PAUSE = 0.5         # 동작 사이 대기(초)

# ---------- 리니어 모터 설정 ----------
RPWM = Pin(18, Pin.OUT, value=0)   # GP18, 정방향
LPWM = Pin(19, Pin.OUT, value=0)   # GP19, 역방향
DOWN_IS_FORWARD = True   # 반대로 움직이면 False
EXTEND_TIME = 6.0        # 최대까지 내려가는 시간(초), 넉넉하게
RETRACT_TIME = 6.5       # 최소까지 올라오는 시간(초), 넉넉하게
LINEAR_HOLD = 1          # 최대 위치에서 멈추는 시간(초)
# ------------------------------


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


# ---------------- 리니어 모터 ----------------
def linear_stop():
    RPWM.value(0)
    LPWM.value(0)


def linear_down():
    if DOWN_IS_FORWARD:
        LPWM.value(0)
        RPWM.value(1)
    else:
        RPWM.value(0)
        LPWM.value(1)


def linear_up():
    if DOWN_IS_FORWARD:
        RPWM.value(0)
        LPWM.value(1)
    else:
        LPWM.value(0)
        RPWM.value(1)


# ---------------- 동작 ----------------
linear_stop()
s9 = Servo(*SERVO_9)
s8 = Servo(*SERVO_8)
s12 = Servo(*SERVO_12)

try:
    sleep(1)
    print("동작 시작")

    print("1) GP9 서보: {}도 -> {}도".format(s9.home, s9.target))
    move_all([(s9, s9.target)])
    sleep(PAUSE)

    print("2) GP8 서보: {}도 -> {}도".format(s8.home, s8.target))
    move_all([(s8, s8.target)])

    print("   {}초 대기".format(HOLD))
    sleep(HOLD)
    if RETURN_HOME:
        print("   GP9, GP8 기본 위치로 복귀")
        move_all([(s9, s9.home), (s8, s8.home)])
    sleep(PAUSE)

    print("3) 리니어 모터 최대로 내림")
    linear_down()
    sleep(EXTEND_TIME)
    linear_stop()
    sleep(LINEAR_HOLD)
    print("   리니어 모터 최소로 올림")
    linear_up()
    sleep(RETRACT_TIME)
    linear_stop()
    sleep(PAUSE)

    print("4) GP12 서보: {}도 -> {}도".format(s12.home, s12.target))
    move_all([(s12, s12.target)])
    sleep(PAUSE)
    if RETURN_HOME:
        print("   GP12 기본 위치로 복귀")
        move_all([(s12, s12.home)])

    print("동작 종료")

except KeyboardInterrupt:
    print("정지")
finally:
    linear_stop()
    sleep(0.5)
    for s in (s9, s8, s12):
        s.pwm.deinit()
