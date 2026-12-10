# [시행착오 기록] 초음파 대신 스위치: 물체가 닿으면 서보 3개(GP8/9/10) 구동
# 스위치 한쪽 -> GP15, 다른 쪽 -> GND (저항 필요 없음)
from machine import Pin, PWM
from time import sleep, sleep_ms

# ---------- 설정 ----------
# (핀, 기본 위치, 돌아갈 위치, 대기 초)
SERVOS = [
    (8, 180, 0, 3),
    (9, 0, 15, 3),
    (10, 0, 60, 1),
]
TOGETHER = False    # True: 3개 동시에 / False: 하나씩 차례로

SWITCH_PIN = 15     # 스위치 한쪽 -> GP15, 다른 쪽 -> GND
CONFIRM_MS = 50     # 이 시간 동안 계속 눌려야 인정 (떨림 방지)

MIN_MS = 0.6        # 0도 펄스
MAX_MS = 2.4        # 180도 펄스
STEP = 5            # 한 번에 움직이는 각도
DELAY = 0.02        # 각도 간격(초), 클수록 천천히
PAUSE = 0.5         # 서보 사이 대기(초)
# --------------------------

switch = Pin(SWITCH_PIN, Pin.IN, Pin.PULL_UP)   # 눌리면 0
led = Pin("LED", Pin.OUT)


def touched():
    return switch.value() == 0


def touched_stable():
    """CONFIRM_MS 동안 계속 눌려 있어야 True"""
    if not touched():
        return False
    for _ in range(CONFIRM_MS // 10):
        sleep_ms(10)
        if not touched():
            return False
    return True


# ---------------- 서보 ----------------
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


def run_servos():
    if TOGETHER:
        print("  서보 3개 동시에 회전")
        move_all([(s, s.target) for s in servos])
        sleep(max(s.hold for s in servos))
        move_all([(s, s.home) for s in servos])
    else:
        for s in servos:
            print("  GP{} 서보: {}도 -> {}도".format(s.pin, s.home, s.target))
            move_all([(s, s.target)])
            sleep(s.hold)
            move_all([(s, s.home)])
            sleep(PAUSE)


servos = [Servo(*cfg) for cfg in SERVOS]

# ---------------- 메인 ----------------
print("준비 완료 - 물체가 스위치에 닿으면 서보가 돕니다")

try:
    sleep(1)
    while True:
        if touched_stable():
            print(">> 물체 닿음 - 서보 동작")
            led.on()
            run_servos()
            led.off()
            print(">> 동작 끝 - 물체가 떨어지면 다음 감지 준비")
            while touched():            # 물체가 떨어질 때까지 대기
                sleep_ms(20)
            sleep_ms(200)
            print("다음 물체 대기")
        sleep_ms(10)

except KeyboardInterrupt:
    print("정지")
finally:
    for s in servos:
        s.pwm.deinit()
