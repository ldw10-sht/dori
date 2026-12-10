# [시행착오 기록] 초음파 센서(GP14/15)로 10cm 안에 물체가 감지되면 서보 3개(GP8/9/10) 구동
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
DETECT_CM = 10      # 이 거리 안에 들어오면 동작
RELEASE_CM = 13     # 이 거리보다 멀어져야 다음 감지 (떨림 방지)
CONFIRM = 3         # 연속 몇 번 감지돼야 동작할지 (오작동 방지)
SHOW_DISTANCE = True

MIN_MS = 0.6        # 0도 펄스
MAX_MS = 2.4        # 180도 펄스
STEP = 5            # 한 번에 움직이는 각도
DELAY = 0.02        # 각도 간격(초), 클수록 천천히
PAUSE = 0.5         # 서보 사이 대기(초)
# --------------------------

trig = Pin(TRIG_PIN, Pin.OUT, value=0)
echo = Pin(ECHO_PIN, Pin.IN)
led = Pin("LED", Pin.OUT)


def distance_cm():
    """거리(cm)를 돌려줌. 측정 실패 시 None"""
    trig.value(0)
    sleep_us(2)
    trig.value(1)
    sleep_us(10)
    trig.value(0)
    t = time_pulse_us(echo, 1, 30000)   # 최대 30ms (약 5m)
    if t < 0:
        return None
    return t / 58.0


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
print("준비 완료 - {}cm 안에 물체를 놓으면 서보가 돕니다".format(DETECT_CM))

try:
    sleep(1)
    while True:
        d = distance_cm()
        if SHOW_DISTANCE:
            print("거리:", "측정 실패" if d is None else "{:.1f} cm".format(d))

        if d is not None and d <= DETECT_CM:
            hits += 1
        else:
            hits = 0

        if armed and hits >= CONFIRM:
            print(">> 감지됨 ({:.1f} cm) - 서보 동작".format(d))
            led.on()
            run_servos()
            led.off()
            print(">> 동작 끝 - 물체를 치우면 다음 감지 준비")
            armed = False
            hits = 0

        if not armed and (d is None or d > RELEASE_CM):
            print("물체 치워짐 - 다음 감지 대기")
            armed = True

        sleep_ms(100)

except KeyboardInterrupt:
    print("정지")
finally:
    for s in servos:
        s.pwm.deinit()
