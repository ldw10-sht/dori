# [시행착오 기록] UART0 GP0/GP1 + 서보 GP6/GP8/GP14 + 리니어 IN1/IN2(GP16/17) 버전의 출발점
# 주석에는 "서보 GP8 -> GP7" 이라고 적혀 있지만 실제 핀 설정은 6 / 8 / 14 (주석과 코드가 어긋나 있던 상태)
# 모든 서보가 0도 -> 180도로만 돌고, 리니어는 PWM(1kHz)으로 IN1/IN2 를 구동
#
# XIAO 판별 결과로 서보 3개 + 리니어 모터를 구동하는 피코 WH 코드 (MicroPython)
#
# [동작]
#  label    (라벨 있음) : 서보 GP8 -> 2초 후 서보 GP7 -> 종료
#  no_label (라벨 없음) : 서보 GP8 -> 서보 GP7 -> 리니어 최대로 내림 -> 3초 대기
#                          -> 리니어 0으로 복귀 -> 서보 GP14 -> 종료
#  background (아무것도 없음) : 동작 안 함, 다음 물체를 받을 준비
#
# [배선]
#  XIAO D6(TX) -> Pico GP1 (2번 핀) / XIAO D7(RX) -> Pico GP0 (1번 핀) / GND 공통
#  서보 신호선 : GP8, GP7, GP14
#  리니어 모터 드라이버 : IN1 = GP16, IN2 = GP17

from machine import Pin, PWM, UART
from time import sleep, sleep_ms, ticks_ms, ticks_diff

# ================= 설정 (필요하면 여기만 바꾸세요) =================
LABEL_YES = "label"        # 라벨 있음
LABEL_NO = "no_label"      # 라벨 없음
LABEL_EMPTY = "background" # 아무것도 없음
THRESHOLD = 0.70           # 이 확률 이상일 때만 인정
CONFIRM_COUNT = 3          # 같은 결과가 연속 몇 번 나와야 동작할지 (오판 방지)

# 서보
SERVO_A_PIN = 6            # 첫 번째 서보
SERVO_B_PIN = 8            # 두 번째 서보
SERVO_C_PIN = 14           # 세 번째 서보 (라벨 없음일 때만)
MIN_MS = 0.6               # 0도 펄스
MAX_MS = 2.4               # 180도 펄스
HOME_ANGLE = 0             # 대기 위치
TURN_ANGLE = 180           # "돈다" = 이 각도까지 회전
STEP = 5                   # 한 번에 움직이는 각도
DELAY = 0.02               # 각도 간격(초), 클수록 천천히
RETURN_TO_HOME = True      # True: 돈 뒤 다시 0도로 복귀 / False: 돌린 채로 둠
SERVO_PAUSE = 0.3          # 서보 동작 사이 대기(초)

# 리니어 모터 (기존 코드 값)
IN1_PIN = 16
IN2_PIN = 17
EXTEND_TIME = 5.0          # 최대까지 내려가는 데 걸리는 시간(초)
RETRACT_TIME = 5.5         # 0까지 돌아오는 데 걸리는 시간(초), 넉넉하게
HOLD_TIME = 3              # 최대 위치에서 멈추는 시간(초)

TIMEOUT_MS = 20000         # 이 시간 동안 XIAO 데이터가 없으면 경고
# =================================================================

uart = UART(0, baudrate=115200, tx=Pin(0), rx=Pin(1))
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
    start = servo_angle.get(id(servo), HOME_ANGLE)
    if start == end:
        set_angle(servo, end)
        return
    step = STEP if end > start else -STEP
    for a in range(start, end + step, step):
        set_angle(servo, a)
        sleep(DELAY)
    set_angle(servo, end)


def turn(servo, name):
    """서보 한 번 돌리기"""
    print("  서보", name, "회전")
    move(servo, TURN_ANGLE)
    sleep(SERVO_PAUSE)
    if RETURN_TO_HOME:
        move(servo, HOME_ANGLE)
        sleep(SERVO_PAUSE)


# ---------------- 리니어 모터 ----------------
in1 = PWM(Pin(IN1_PIN))
in2 = PWM(Pin(IN2_PIN))
in1.freq(1000)
in2.freq(1000)


def linear_stop():
    in1.duty_u16(0)
    in2.duty_u16(0)


def linear_extend():
    in1.duty_u16(65535)
    in2.duty_u16(0)


def linear_retract():
    in1.duty_u16(0)
    in2.duty_u16(65535)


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
    turn(servo_a, "GP{}".format(SERVO_A_PIN))
    sleep(2)
    turn(servo_b, "GP{}".format(SERVO_B_PIN))
    print(">> 라벨 있음: 동작 종료")


def sequence_no_label():
    print(">> 라벨 없음: 동작 시작")
    turn(servo_a, "GP{}".format(SERVO_A_PIN))
    turn(servo_b, "GP{}".format(SERVO_B_PIN))
    linear_down_and_up()
    turn(servo_c, "GP{}".format(SERVO_C_PIN))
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
        except ValueError:
            pass
    if len(buf) > 256:
        buf = b""
    return results


# ---------------- 시작 ----------------
linear_stop()
for s in (servo_a, servo_b, servo_c):
    set_angle(s, HOME_ANGLE)

print("준비 완료 - XIAO 판별 결과를 기다리는 중...")

armed = True        # True일 때만 동작 (같은 물체로 두 번 동작하지 않게)
last_label = None
same_count = 0

try:
    while True:
        for label, score in read_xiao():
            if score < THRESHOLD:
                continue

            # 같은 결과가 연속으로 나오는지 셈
            if label == last_label:
                same_count += 1
            else:
                last_label = label
                same_count = 1

            # 물체가 치워지면(background) 다음 물체를 받을 준비
            if label == LABEL_EMPTY:
                if not armed:
                    print("물체 없음 - 다음 물체 대기")
                armed = True
                continue

            if not armed or same_count < CONFIRM_COUNT:
                continue

            led.on()
            if label == LABEL_YES:
                sequence_label()
            elif label == LABEL_NO:
                sequence_no_label()
            led.off()

            armed = False       # 물체가 치워질 때까지 다시 동작하지 않음
            last_label = None
            same_count = 0
            flush_uart()
            break

        if not warned and ticks_diff(ticks_ms(), last_rx) > TIMEOUT_MS:
            print("XIAO 데이터 없음 - 배선(TX<->RX 교차, GND)과 XIAO 전원을 확인하세요")
            warned = True

        sleep_ms(10)

except KeyboardInterrupt:
    print("정지")
finally:
    linear_stop()
    for s in (servo_a, servo_b, servo_c, in1, in2):
        s.deinit()
