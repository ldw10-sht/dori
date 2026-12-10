# [시행착오 기록] 피코 코드 v1 - 서보 핀 GP6 / GP8 / GP14, 리니어 GP18 / GP19
# 이후 서보 핀을 8, 9, 10 으로 옮겼고(v2), 최종본(pico/main.py)에서는 8, 9, 12 와 리니어 GP5 / GP4 를 씀
#
# XIAO 판별 결과로 서보 3개 + 리니어 모터를 구동하는 피코 WH 코드 (MicroPython)
#
# [동작]
#  label    (라벨 있음) : 서보 A -> 2초 후 서보 B -> 종료
#  no_label (라벨 없음) : 서보 A -> 서보 B -> 리니어 최대로 내림 -> 3초 대기
#                          -> 리니어 0으로 복귀 -> 서보 C -> 종료
#  background (아무것도 없음) : 동작 안 함, 다음 물체를 받을 준비
#
# [서보] A(GP6): 180 -> 0도 / B(GP8): 0 -> 15도 / C(GP14): 0 -> 60도
#        A, B는 회전한 위치에서 3초 대기 후 기본 위치로 복귀
# [재무장] 동작이 끝나면 아래 중 하나가 되면 다음 물체를 받음
#  1) background 가 EMPTY_THRESHOLD 이상으로 수신됨
#  2) 동작이 끝난 뒤 COOLDOWN_MS 가 지남
#
# [배선]
#  XIAO D6(TX) -> Pico GP17 (UART0 RX) / XIAO D7(RX) -> Pico GP16 (UART0 TX) / GND 공통
#  서보 신호선 : GP6, GP8, GP14
#  리니어 모터 드라이버 : RPWM = GP18, LPWM = GP19

from machine import Pin, PWM, UART
from time import sleep, sleep_ms, ticks_ms, ticks_diff

# ================= 설정 (필요하면 여기만 바꾸세요) =================
LABEL_YES = "label"        # 라벨 있음
LABEL_NO = "no_label"      # 라벨 없음
LABEL_EMPTY = "background" # 아무것도 없음
THRESHOLD = 0.70           # 이 확률 이상일 때만 인정
EMPTY_THRESHOLD = 0.30     # background는 이 확률만 넘어도 "비었다"고 인정
CONFIRM_COUNT = 3          # 같은 결과가 연속 몇 번 나와야 동작할지 (오판 방지)
COOLDOWN_MS = 5000         # 동작이 끝난 뒤 이 시간이 지나면 무조건 다음 물체를 받음

# UART (XIAO 통신)
UART_ID = 0
UART_TX_PIN = 16           # Pico GP16 -> XIAO D7(RX)
UART_RX_PIN = 17           # Pico GP17 <- XIAO D6(TX)
UART_BAUD = 115200
SHOW_RX = True             # 받은 판별 결과를 화면에 출력

# 서보 핀
SERVO_A_PIN = 6            # 첫 번째 서보
SERVO_B_PIN = 8            # 두 번째 서보
SERVO_C_PIN = 14           # 세 번째 서보 (라벨 없음일 때만)

# 서보 기본(대기) 위치
HOME_A = 180
HOME_B = 0
HOME_C = 0

# 서보 회전량(도)과 방향 (+1: 각도 증가 방향, -1: 각도 감소 방향)
DEG_A = 180                # A: 180 -> 0 (180도 회전)
DEG_B = 15                 # B: 0 -> 15
DEG_C = 60                 # C: 0 -> 60
DIR_A = -1
DIR_B = 1
DIR_C = 1

# 서보 동작 후 대기(초): 회전한 위치에서 이만큼 멈췄다가 기본 위치로 복귀
HOLD_A = 3
HOLD_B = 3
HOLD_C = 0

MIN_MS = 0.6               # 0도 펄스
MAX_MS = 2.4               # 180도 펄스
STEP = 5                   # 한 번에 움직이는 각도 (B처럼 작게 움직이면 2~3 추천)
DELAY = 0.02               # 각도 간격(초), 클수록 천천히
RETURN_TO_HOME = True      # True: 돈 뒤 다시 기본 위치로 복귀 / False: 돌린 채로 둠
SERVO_PAUSE = 0.3          # 서보 동작 사이 대기(초)

# 리니어 모터 (RPWM/LPWM 드라이버)
RPWM_PIN = 18              # GP18, 정방향
LPWM_PIN = 19              # GP19, 역방향
DOWN_IS_FORWARD = True     # True: 정방향 = 내려옴 / 반대로 움직이면 False
EXTEND_TIME = 6.0          # 최대까지 내려가는 시간(초), 실제 행정보다 넉넉하게
RETRACT_TIME = 6.5         # 0까지 올라오는 시간(초), 넉넉하게
HOLD_TIME = 3              # 최대 위치에서 멈추는 시간(초)

TIMEOUT_MS = 20000         # 이 시간 동안 XIAO 데이터가 없으면 경고
# =================================================================

uart = UART(UART_ID, baudrate=UART_BAUD, tx=Pin(UART_TX_PIN), rx=Pin(UART_RX_PIN))
led = Pin("LED", Pin.OUT)


# ---------------- 서보 ----------------
def make_servo(pin):
    s = PWM(Pin(pin))
    s.freq(50)
    return s


servo_a = make_servo(SERVO_A_PIN)
servo_b = make_servo(SERVO_B_PIN)
servo_c = make_servo(SERVO_C_PIN)
servo_angle = {}


def set_angle(servo, angle):
    angle = max(0, min(180, angle))
    pulse_ms = MIN_MS + (MAX_MS - MIN_MS) * angle / 180
    servo.duty_u16(int(pulse_ms / 20 * 65535))
    servo_angle[id(servo)] = angle


def move(servo, end):
    start = servo_angle.get(id(servo), end)
    if start == end:
        set_angle(servo, end)
        return
    step = STEP if end > start else -STEP
    for a in range(start, end + step, step):
        set_angle(servo, a)
        sleep(DELAY)
    set_angle(servo, end)


def turn(servo, name, home, direction, degrees, hold):
    """서보 한 번 돌리기: 기본 위치 -> 회전 -> hold초 대기 -> 기본 위치 복귀"""
    target = max(0, min(180, home + direction * degrees))
    print("  서보", name, "회전 ({}도 -> {}도)".format(home, target))
    move(servo, target)
    if hold > 0:
        print("  서보", name, "{}초 대기".format(hold))
        sleep(hold)
    else:
        sleep(SERVO_PAUSE)
    if RETURN_TO_HOME:
        move(servo, home)
        sleep(SERVO_PAUSE)


def turn_a():
    turn(servo_a, "GP{}".format(SERVO_A_PIN), HOME_A, DIR_A, DEG_A, HOLD_A)


def turn_b():
    turn(servo_b, "GP{}".format(SERVO_B_PIN), HOME_B, DIR_B, DEG_B, HOLD_B)


def turn_c():
    turn(servo_c, "GP{}".format(SERVO_C_PIN), HOME_C, DIR_C, DEG_C, HOLD_C)


# ---------------- 리니어 모터 ----------------
RPWM = Pin(RPWM_PIN, Pin.OUT, value=0)
LPWM = Pin(LPWM_PIN, Pin.OUT, value=0)


def forward():
    LPWM.value(0)
    RPWM.value(1)


def reverse():
    RPWM.value(0)
    LPWM.value(1)


def linear_stop():
    RPWM.value(0)
    LPWM.value(0)


def linear_extend():            # 내려옴
    if DOWN_IS_FORWARD:
        forward()
    else:
        reverse()


def linear_retract():           # 올라감
    if DOWN_IS_FORWARD:
        reverse()
    else:
        forward()


def linear_down_and_up():
    print("  리니어 모터 최대로 내림")
    linear_extend()
    sleep(EXTEND_TIME)
    linear_stop()
    print("  {}초 대기".format(HOLD_TIME))
    sleep(HOLD_TIME)
    print("  리니어 모터 0으로 복귀")
    linear_retract()
    sleep(RETRACT_TIME)
    linear_stop()


# ---------------- 동작 순서 ----------------
def sequence_label():
    print(">> 라벨 있음: 동작 시작")
    turn_a()
    sleep(2)
    turn_b()
    print(">> 라벨 있음: 동작 종료")


def sequence_no_label():
    print(">> 라벨 없음: 동작 시작")
    turn_a()
    turn_b()
    linear_down_and_up()
    turn_c()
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
    """XIAO에서 받은 줄들을 (라벨, 확률) 목록으로 돌려줌"""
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
        if len(parts) != 2:
            continue
        if parts[0] == "READY":
            print("XIAO 카메라 준비 완료")
            continue
        if parts[0] == "ERROR":
            print("XIAO 오류:", parts[1])
            continue
        try:
            results.append((parts[0], float(parts[1])))
            if SHOW_RX:
                print("수신:", parts[0], parts[1])
        except ValueError:
            pass
    if len(buf) > 256:
        buf = b""
    return results


# ---------------- 시작 ----------------
linear_stop()
set_angle(servo_a, HOME_A)
set_angle(servo_b, HOME_B)
set_angle(servo_c, HOME_C)

print("준비 완료 - XIAO 판별 결과를 기다리는 중...")

armed = True        # True일 때만 동작 (같은 물체로 두 번 동작하지 않게)
last_label = None
same_count = 0
done_ms = ticks_ms()

try:
    while True:
        for label, score in read_xiao():
            # background가 잡히면 즉시 재무장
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
            flush_uart()                # 쿨다운 중 쌓인 예전 결과 버림

        if not warned and ticks_diff(ticks_ms(), last_rx) > TIMEOUT_MS:
            print("XIAO 데이터 없음 - 배선(TX<->RX 교차, GND)과 XIAO 전원을 확인하세요")
            warned = True

        sleep_ms(10)

except KeyboardInterrupt:
    print("정지")
finally:
    linear_stop()
    for s in (servo_a, servo_b, servo_c):
        s.deinit()
