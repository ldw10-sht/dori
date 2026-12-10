# XIAO 판별 결과로 서보 3개 + 리니어 모터를 구동하는 피코 WH 코드 (MicroPython)
#
# [동작]
#  label    (라벨 있음) : GP8 180->0도 -> 5초 대기 -> 180도 복귀 -> 다음 판별
#  no_label (라벨 없음) : GP9 180->120도 -> GP8 180->0도 -> 3초 대기 -> 둘 다 복귀
#                          -> 리니어 최대로 내림 -> 최소로 올림
#                          -> GP12 0->60도 -> 0도 복귀 -> 다음 판별
#  background (아무것도 없음) : 동작 안 함, 라벨 있음/없음이 나올 때까지 계속 판별
#  background 확률이 BG_BLOCK(0.1) 이상이면 1등이 label/no_label 이어도 동작 안 함
#  키보드(Thonny 셸) : 1 + Enter = 라벨 있음 동작 / 2 + Enter = 라벨 없음 동작
#
# [재무장] 동작이 끝나면 아래 중 하나가 되면 다음 물체를 받음
#  1) background 가 EMPTY_THRESHOLD 이상으로 수신됨
#  2) 동작이 끝난 뒤 COOLDOWN_MS 가 지남
#
# [배선]
#  XIAO D6(TX) -> Pico GP17 (UART0 RX) / XIAO D7(RX) -> Pico GP16 (UART0 TX) / GND 공통
#  서보 신호선 : GP8, GP9, GP12
#  리니어 모터 드라이버 : RPWM = GP5, LPWM = GP4

import sys
import select
from machine import Pin, PWM, UART
from time import sleep, sleep_ms, ticks_ms, ticks_diff

# ================= 설정 (필요하면 여기만 바꾸세요) =================
LABEL_YES = "label"        # 라벨 있음
LABEL_NO = "no_label"      # 라벨 없음
LABEL_EMPTY = "background" # 아무것도 없음
THRESHOLD = 0.70           # 이 확률 이상일 때만 인정
EMPTY_THRESHOLD = 0.30     # background는 이 확률만 넘어도 "비었다"고 인정
BG_BLOCK = 0.10            # 1등이 label/no_label 이어도 background 확률이 이 값 이상이면 동작 안 함
CONFIRM_COUNT = 3          # 같은 결과가 연속 몇 번 나와야 동작할지 (오판 방지)
COOLDOWN_MS = 5000         # 동작이 끝난 뒤 이 시간이 지나면 무조건 다음 물체를 받음

# UART (XIAO 통신)
UART_ID = 0
UART_TX_PIN = 16           # Pico GP16 -> XIAO D7(RX)
UART_RX_PIN = 17           # Pico GP17 <- XIAO D6(TX)
UART_BAUD = 115200
SHOW_RX = True             # 받은 판별 결과를 화면에 출력

# 서보 (핀, 기본 위치, 돌아갈 위치)
SERVO_8 = (8, 180, 0)      # 라벨 있음/없음 모두
SERVO_9 = (9, 180, 120)    # 라벨 없음일 때만
SERVO_12 = (12, 0, 60)     # 라벨 없음, 리니어 동작 뒤

HOLD_LABEL = 5             # 라벨 있음: GP8이 0도에서 기다리는 시간(초)
HOLD_NO_LABEL = 3          # 라벨 없음: GP9/GP8이 돈 상태로 기다리는 시간(초)
HOLD_12 = 1                # GP12가 60도에서 기다리는 시간(초)

MIN_MS = 0.6               # 0도 펄스
MAX_MS = 2.4               # 180도 펄스
STEP = 5                   # 한 번에 움직이는 각도
DELAY = 0.02               # 각도 간격(초), 클수록 천천히
SERVO_PAUSE = 0.3          # 동작 사이 대기(초)

# 리니어 모터 (RPWM/LPWM 드라이버)
RPWM_PIN = 5               # GP5, 정방향
LPWM_PIN = 4               # GP4, 역방향
DOWN_IS_FORWARD = True     # True: 정방향 = 내려옴 / 반대로 움직이면 False
EXTEND_TIME = 6.0          # 최대까지 내려가는 시간(초), 실제 행정보다 넉넉하게
RETRACT_TIME = 6.5         # 최소까지 올라오는 시간(초), 넉넉하게
LINEAR_HOLD = 1            # 최대 위치에서 멈추는 시간(초)

TIMEOUT_MS = 20000         # 이 시간 동안 XIAO 데이터가 없으면 경고
# =================================================================

uart = UART(UART_ID, baudrate=UART_BAUD, tx=Pin(UART_TX_PIN), rx=Pin(UART_RX_PIN))
led = Pin("LED", Pin.OUT)


# ---------------- 서보 ----------------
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


def go(s):
    print("  GP{} 서보: {}도 -> {}도".format(s.pin, s.home, s.target))
    move_all([(s, s.target)])
    sleep(SERVO_PAUSE)


s8 = Servo(*SERVO_8)
s9 = Servo(*SERVO_9)
s12 = Servo(*SERVO_12)


# ---------------- 리니어 모터 ----------------
RPWM = Pin(RPWM_PIN, Pin.OUT, value=0)
LPWM = Pin(LPWM_PIN, Pin.OUT, value=0)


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


def linear_down_and_up():
    print("  리니어 모터 최대로 내림")
    linear_down()
    sleep(EXTEND_TIME)
    linear_stop()
    sleep(LINEAR_HOLD)
    print("  리니어 모터 최소로 올림")
    linear_up()
    sleep(RETRACT_TIME)
    linear_stop()
    sleep(SERVO_PAUSE)


# ---------------- 동작 순서 ----------------
def sequence_label():
    print(">> 라벨 있음: 동작 시작")
    go(s8)
    print("  {}초 대기".format(HOLD_LABEL))
    sleep(HOLD_LABEL)
    print("  GP8 복귀")
    move_all([(s8, s8.home)])
    print(">> 라벨 있음: 동작 종료")


def sequence_no_label():
    print(">> 라벨 없음: 동작 시작")
    go(s9)                      # GP9 먼저
    go(s8)                      # 그다음 GP8
    print("  {}초 대기".format(HOLD_NO_LABEL))
    sleep(HOLD_NO_LABEL)
    print("  GP9, GP8 복귀")
    move_all([(s9, s9.home), (s8, s8.home)])
    sleep(SERVO_PAUSE)

    linear_down_and_up()

    go(s12)
    sleep(HOLD_12)
    print("  GP12 복귀")
    move_all([(s12, s12.home)])
    print(">> 라벨 없음: 동작 종료")


# ---------------- XIAO 수신 ----------------
buf = b""
last_rx = ticks_ms()
warned = False


def flush_uart():
    """동작하는 동안 쌓인 예전 판별 결과는 버림"""
    global buf
    while uart.any():
        uart.read()
    buf = b""


def read_xiao():
    """XIAO에서 받은 줄들을 (라벨, 확률, background 확률) 목록으로 돌려줌"""
    global buf, last_rx, warned
    results = []
    n = uart.any()
    if not n:
        return results
    buf += uart.read(n)
    last_rx = ticks_ms()
    warned = False
    while b"\n" in buf:
        line, buf = buf.split(b"\n", 1)
        try:
            parts = line.decode().strip().split(",")
        except UnicodeError:
            continue
        if len(parts) < 2:
            continue
        if parts[0] == "READY":
            print("XIAO 카메라 준비 완료")
            continue
        if parts[0] == "ERROR":
            print("XIAO 오류:", parts[1])
            continue
        try:
            score = float(parts[1])
            if len(parts) >= 3:
                bg = float(parts[2])
            else:
                bg = score if parts[0] == LABEL_EMPTY else 0.0
            results.append((parts[0], score, bg))
            if SHOW_RX:
                print("수신:", parts[0], parts[1], "/ background", "{:.3f}".format(bg))
        except ValueError:
            pass
    if len(buf) > 256:
        buf = b""
    return results


# ---------------- 키보드 입력 (Thonny 셸) ----------------
key_poll = select.poll()
key_poll.register(sys.stdin, select.POLLIN)


def read_key():
    """셸에 입력한 글자를 하나 돌려줌 (입력이 없으면 None)"""
    if key_poll.poll(0):
        return sys.stdin.read(1)
    return None


# ---------------- 시작 ----------------
linear_stop()
print("준비 완료 - XIAO 판별 결과를 기다리는 중...")
print("셸에서 1 + Enter: 라벨 있음 동작 / 2 + Enter: 라벨 없음 동작")

armed = True        # True일 때만 동작 (같은 물체로 두 번 동작하지 않게)
last_label = None
same_count = 0
done_ms = ticks_ms()

try:
    while True:
        # 키보드로 직접 동작시키기 (XIAO 판별과 상관없이 바로 실행)
        key = read_key()
        if key in ("1", "2"):
            led.on()
            if key == "1":
                print("[키보드 1] 라벨 있음 동작")
                sequence_label()
            else:
                print("[키보드 2] 라벨 없음 동작")
                sequence_no_label()
            led.off()
            last_label = None
            same_count = 0
            flush_uart()                # 동작하는 동안 쌓인 판별 결과는 버림
            print("셸에서 1 + Enter: 라벨 있음 동작 / 2 + Enter: 라벨 없음 동작")

        for label, score, bg in read_xiao():
            # background가 BG_BLOCK 이상이면 1등이 무엇이든 동작 안 함
            if label != LABEL_EMPTY and bg >= BG_BLOCK:
                last_label = None
                same_count = 0
                continue

            # background: 아무 동작 안 함, 다음 물체 받을 준비
            if label == LABEL_EMPTY:
                if score >= EMPTY_THRESHOLD:
                    if not armed:
                        print("물체 없음 - 다음 물체 대기")
                    armed = True
                    last_label = None
                    same_count = 0
                continue

            if score < THRESHOLD:
                continue

            # 같은 결과가 연속으로 나오는지 셈
            if label == last_label:
                same_count += 1
            else:
                last_label = label
                same_count = 1

            if not armed or same_count < CONFIRM_COUNT:
                continue

            led.on()
            if label == LABEL_YES:
                sequence_label()
            elif label == LABEL_NO:
                sequence_no_label()
            led.off()

            armed = False
            last_label = None
            same_count = 0
            flush_uart()
            done_ms = ticks_ms()        # 동작이 끝난 시각 기록
            break

        # background를 못 잡아도, 동작이 끝난 뒤 쿨다운이 지나면 재무장
        if not armed and ticks_diff(ticks_ms(), done_ms) > COOLDOWN_MS:
            print("쿨다운 종료 - 다음 물체 대기")
            armed = True
            last_label = None
            same_count = 0
            flush_uart()

        if not warned and ticks_diff(ticks_ms(), last_rx) > TIMEOUT_MS:
            print("XIAO 데이터 없음 - 배선(TX<->RX 교차, GND)과 XIAO 전원을 확인하세요")
            warned = True

        sleep_ms(10)

except KeyboardInterrupt:
    print("정지")
finally:
    linear_stop()
    for s in (s8, s9, s12):
        s.pwm.deinit()
