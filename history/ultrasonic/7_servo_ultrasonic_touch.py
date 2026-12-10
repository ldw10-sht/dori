# [시행착오 기록] 초음파 센서(GP14/15)에 물체가 닿으면(아주 가까우면) 서보 3개(GP8/9/10) 구동
# HC-SR04는 2cm보다 가까우면 정확히 못 재서 3cm 이하를 "닿음"으로 판단
from machine import Pin, PWM, time_pulse_us
from time import sleep, sleep_us, sleep_ms

# ---------- 설정 ----------
# (핀, 기본 위치, 돌아갈 위치, 대기 초)
SERVOS = [
    (8, 180, 0, 3),
    (9, 0, 15, 3),
    (10, 0, 60, 1),
]
TOGETHER = False    # True: 3개 동시에 / False: 하나씩 차례로

TRIG_PIN = 14
ECHO_PIN = 15
TOUCH_CM = 3        # 이 거리 이하면 "닿음" (센서 특성상 2~4 추천)
RELEASE_CM = 6      # 이 거리보다 멀어져야 다음 감지 (떨림 방지)
CONFIRM = 2         # 연속 몇 번 "닿음"이어야 동작할지
SHOW_DISTANCE = True

MIN_MS = 0.6        # 0도 펄스
MAX_MS = 2.4        # 180도 펄스
STEP = 5            # 한 번에 움직이는 각도
DELAY = 0.02        # 각도 간격(초), 클수록 천천히
PAUSE = 0.5         # 서보 사이 대기(초)
# --------------------------

trig = Pin(TRIG_PIN, Pin.OUT, value=0)
echo = Pin(ECHO_PIN, Pin.IN, Pin.PULL_DOWN)
led = Pin("LED", Pin.OUT)


# ---------------- 초음파 ----------------
def measure_once():
    """거리(cm) 또는 None(측정 실패)"""
    trig.value(0)
    sleep_us(5)
    trig.value(1)
    sleep_us(15)
    trig.value(0)
    t = time_pulse_us(echo, 1, 60000)
    if t < 0:
        return None
    cm = t / 58.0
    if cm > 400:
        return None                     # 반사파 못 받음 (허공)
    return cm                           # 0~2cm 값도 "아주 가까움"으로 사용


def distance_cm():
    """3번 재서 가운데 값, 전부 실패하면 None"""
    vals = []
    for _ in range(3):
        d = measure_once()
        if d is not None:
            vals.append(d)
        sleep_ms(60)
    if not vals:
        return None
    vals.sort()
    return vals[len(vals) // 2]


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
armed = True
hits = 0
print("준비 완료 - 물체가 센서에 닿으면({}cm 이하) 서보가 돕니다".format(TOUCH_CM))

try:
    sleep(1)
    while True:
        d = distance_cm()
        if SHOW_DISTANCE:
            print("거리:", "측정 안 됨" if d is None else "{:.1f} cm".format(d))

        if d is not None and d <= TOUCH_CM:
            hits += 1
        else:
            hits = 0

        if armed and hits >= CONFIRM:
            print(">> 물체 닿음 - 서보 동작")
            led.on()
            run_servos()
            led.off()
            print(">> 동작 끝 - 물체가 떨어지면 다음 감지 준비")
            armed = False
            hits = 0

        if not armed and d is not None and d > RELEASE_CM:
            print("물체 떨어짐 - 다음 감지 대기")
            armed = True

        sleep_ms(50)

except KeyboardInterrupt:
    print("정지")
finally:
    for s in servos:
        s.pwm.deinit()
