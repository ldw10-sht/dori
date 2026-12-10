# =====================================================================
#  PET 병 라벨 분류기 - Raspberry Pi Pico WH (MicroPython)
#  XIAO 판별 + 서보/리니어 구동 + Wi-Fi 웹앱(시작/정지) + 초음파 감지 알림 + 오류 알림
#
# [동작]
#  label    (라벨 있음) : 서보 A(GP6)만 회전 -> 3초 대기 -> 원위치 (서보 B는 안 움직임)
#  no_label (라벨 없음) : 서보 B(GP8) 회전 -> 서보 A(GP6) 회전 -> 3초 대기
#                          -> B, A 동시에 원위치 -> 리니어 최대로 내림 -> 3초 대기
#                          -> 리니어 0으로 복귀 -> 서보 C(GP14) 동작
#  background (아무것도 없음) : 동작 안 함, 다음 물체를 받을 준비
#
# [앱]  휴대폰을 같은 Wi-Fi에 연결하고 브라우저에서 http://<피코 IP> 접속
#       시작/정지, 상태, 마지막 판별, 초음파 거리, 최근 기록 확인
# [알림] ntfy 앱으로 관리자 휴대폰에 푸시 알림 (초음파 감지, 오류, 복구)
#
# [배선]
#  XIAO D6(TX) -> Pico GP17 (UART0 RX) / XIAO D7(RX) -> Pico GP16 (UART0 TX) / GND 공통
#  서보 신호선 : GP6, GP8, GP14
#  리니어 모터 드라이버 : RPWM = GP18, LPWM = GP19
#  초음파 센서(HC-SR04) : TRIG = GP2, ECHO = GP3 (ECHO는 분압 저항으로 3.3V로 낮출 것)
# =====================================================================

import gc
import json
import time
import network
import rp2
import asyncio
from machine import Pin, PWM, UART, time_pulse_us
from time import ticks_ms, ticks_diff, ticks_add, sleep_us

# ================= Wi-Fi / 알림 설정 (꼭 바꾸세요) =================
WIFI_SSID = ""
WIFI_PASSWORD = ""
NTFY_SERVER = "https://ntfy.sh"
NTFY_TOPIC = ""   # 영문/숫자/-만, 남이 못 맞히게 길게
DEVICE_NAME = "PET 분류기"
AUTO_START = False         # True: 전원이 켜지면 바로 시작 / False: 앱에서 시작을 눌러야 시작
NOTIFY_START_STOP = True   # 시작/정지할 때도 알림 보내기

# ================= 판별 설정 =================
LABEL_YES = "label"        # 라벨 있음
LABEL_NO = "no_label"      # 라벨 없음
LABEL_EMPTY = "background" # 아무것도 없음
THRESHOLD = 0.70           # 이 확률 이상일 때만 인정
EMPTY_THRESHOLD = 0.30     # background는 이 확률만 넘어도 "비었다"고 인정
CONFIRM_COUNT = 3          # 같은 결과가 연속 몇 번 나와야 동작할지 (오판 방지)
COOLDOWN_MS = 5000         # 동작이 끝난 뒤 이 시간이 지나면 무조건 다음 물체를 받음
XIAO_TIMEOUT_MS = 20000    # 이 시간 동안 XIAO 데이터가 없으면 오류 알림

# UART (XIAO 통신)
UART_ID = 0
UART_TX_PIN = 16           # Pico GP16 -> XIAO D7(RX)
UART_RX_PIN = 17           # Pico GP17 <- XIAO D6(TX)
UART_BAUD = 115200
SHOW_RX = True             # 받은 판별 결과를 쉘에 출력

# ================= 서보 설정 =================
SERVO_A_PIN = 6
SERVO_B_PIN = 8
SERVO_C_PIN = 14

HOME_A = 180               # 기본(대기) 위치
HOME_B = 0
HOME_C = 0

DEG_A = 180                # A: 180 -> 0
DEG_B = 25                 # B: 0 -> 25
DEG_C = 90                 # C: 0 -> 90
DIR_A = -1                 # +1: 각도 증가 방향, -1: 각도 감소 방향
DIR_B = 1
DIR_C = 1

HOLD_BEFORE_RETURN = 3     # 회전한 뒤 원위치로 복귀하기까지 대기(초)

MIN_MS = 0.6               # 0도 펄스
MAX_MS = 2.4               # 180도 펄스
STEP = 5                   # 한 번에 움직이는 각도
DELAY = 0.02               # 각도 간격(초), 클수록 천천히
SERVO_PAUSE = 0.3          # 서보 동작 사이 대기(초)

# ================= 리니어 모터 설정 =================
RPWM_PIN = 18
LPWM_PIN = 19
DOWN_IS_FORWARD = True     # 반대로 움직이면 False
EXTEND_TIME = 6.0          # 최대까지 내려가는 시간(초)
RETRACT_TIME = 6.5         # 0까지 올라오는 시간(초)
HOLD_TIME = 3              # 최대 위치에서 멈추는 시간(초)

# ================= 초음파 센서 설정 =================
TRIG_PIN = 2
ECHO_PIN = 3
DETECT_CM = 10             # 이 거리(cm) 이하이면 "감지"
DETECT_CONFIRM = 3         # 연속 몇 번 감지되어야 알림 보낼지 (오감지 방지)
ULTRA_INTERVAL_MS = 200    # 측정 간격
ULTRA_COOLDOWN_MS = 60000  # 한 번 알림 후 이 시간 동안은 다시 알리지 않음
ULTRA_FAIL_LIMIT = 10      # 연속 이 횟수만큼 응답이 없으면 센서 오류 알림
# =====================================================================


# ---------------- 상태 ----------------
state = {
    "name": DEVICE_NAME,
    "running": False,
    "phase": "부팅 중",
    "busy": False,
    "error": None,
    "xiao": "확인 중",
    "last_label": None,
    "last_score": 0,
    "distance": None,
    "ultra_ok": True,
    "n_label": 0,
    "n_no_label": 0,
    "ip": None,
    "events": [],
}
pending_home = False
time_synced = False
notify_queue = []


def now_str():
    if time_synced:
        t = time.localtime(time.time() + 9 * 3600)   # 한국 시간
        return "{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(t[1], t[2], t[3], t[4], t[5])
    return "+{}s".format(ticks_ms() // 1000)


def log_event(msg, level="info"):
    print("[{}] {}".format(level, msg))
    state["events"].insert(0, {"t": now_str(), "lv": level, "msg": msg})
    del state["events"][30:]


def set_phase(text):
    state["phase"] = text
    print("  -", text)


def notify(title, message, priority=3, tags=None):
    """알림을 큐에 넣음 (실제 전송은 notifier 작업이 함)"""
    notify_queue.append((title, message, priority, tags or []))
    del notify_queue[:-10]


def report_error(msg, stop=True):
    state["error"] = msg
    log_event(msg, "error")
    notify("오류 발생", msg, 5, ["rotating_light"])
    if stop:
        state["running"] = False
        linear_stop()
        set_phase("오류로 정지됨")


# ---------------- 하드웨어 ----------------
uart = UART(UART_ID, baudrate=UART_BAUD, tx=Pin(UART_TX_PIN), rx=Pin(UART_RX_PIN))
led = Pin("LED", Pin.OUT)
trig = Pin(TRIG_PIN, Pin.OUT, value=0)
echo = Pin(ECHO_PIN, Pin.IN)


def make_servo(pin):
    s = PWM(Pin(pin))
    s.freq(50)
    return s


servo_a = make_servo(SERVO_A_PIN)
servo_b = make_servo(SERVO_B_PIN)
servo_c = make_servo(SERVO_C_PIN)
servo_angle = {}

RPWM = Pin(RPWM_PIN, Pin.OUT, value=0)
LPWM = Pin(LPWM_PIN, Pin.OUT, value=0)


def linear_stop():
    RPWM.value(0)
    LPWM.value(0)


def forward():
    LPWM.value(0)
    RPWM.value(1)


def reverse():
    RPWM.value(0)
    LPWM.value(1)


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


def set_angle(servo, angle):
    angle = max(0, min(180, angle))
    pulse_ms = MIN_MS + (MAX_MS - MIN_MS) * angle / 180
    servo.duty_u16(int(pulse_ms / 20 * 65535))
    servo_angle[id(servo)] = angle


# ---------------- 정지 가능한 대기/이동 ----------------
class Stopped(Exception):
    pass


async def wait(sec, abortable=True):
    """sec초 대기. 도중에 정지 명령이 오면 Stopped 예외"""
    end = ticks_add(ticks_ms(), int(sec * 1000))
    while True:
        if abortable and not state["running"]:
            raise Stopped()
        left = ticks_diff(end, ticks_ms())
        if left <= 0:
            return
        await asyncio.sleep_ms(min(left, 50))


async def move(servo, end):
    start = servo_angle.get(id(servo), end)
    if start == end:
        set_angle(servo, end)
        return
    step = STEP if end > start else -STEP
    for a in range(start, end, step):
        set_angle(servo, a)
        await wait(DELAY)
    set_angle(servo, end)


async def move_together(pairs):
    """여러 서보를 동시에 이동. pairs = [(서보, 목표각도), ...]"""
    starts = [servo_angle.get(id(s), e) for s, e in pairs]
    dist = max(abs(e - st) for (s, e), st in zip(pairs, starts))
    n = max(1, (dist + STEP - 1) // STEP)
    for i in range(1, n + 1):
        for (s, e), st in zip(pairs, starts):
            set_angle(s, int(st + (e - st) * i / n))
        await wait(DELAY)
    for s, e in pairs:
        set_angle(s, e)


def target_of(home, direction, degrees):
    return max(0, min(180, home + direction * degrees))


# ---------------- 동작 단위 ----------------
async def go_a():
    set_phase("서보 A(GP{}) 회전".format(SERVO_A_PIN))
    await move(servo_a, target_of(HOME_A, DIR_A, DEG_A))
    await wait(SERVO_PAUSE)


async def go_b():
    set_phase("서보 B(GP{}) 회전".format(SERVO_B_PIN))
    await move(servo_b, target_of(HOME_B, DIR_B, DEG_B))
    await wait(SERVO_PAUSE)


async def back_a():
    set_phase("서보 A 원위치")
    await move(servo_a, HOME_A)
    await wait(SERVO_PAUSE)


async def back_both():
    set_phase("서보 B, A 동시에 원위치")
    await move_together([(servo_b, HOME_B), (servo_a, HOME_A)])
    await wait(SERVO_PAUSE)


async def turn_c():
    set_phase("서보 C(GP{}) 회전".format(SERVO_C_PIN))
    await move(servo_c, target_of(HOME_C, DIR_C, DEG_C))
    await wait(SERVO_PAUSE)
    await move(servo_c, HOME_C)
    await wait(SERVO_PAUSE)


async def linear_down_and_up():
    set_phase("리니어 모터 최대로 내림")
    linear_extend()
    try:
        await wait(EXTEND_TIME)
    finally:
        linear_stop()
    set_phase("리니어 최대 위치에서 {}초 대기".format(HOLD_TIME))
    await wait(HOLD_TIME)
    set_phase("리니어 모터 0으로 복귀")
    linear_retract()
    try:
        await wait(RETRACT_TIME)
    finally:
        linear_stop()


async def homing():
    """시작할 때 모든 장치를 기본 위치로"""
    set_phase("원점 복귀 중")
    linear_stop()
    await move_together([(servo_a, HOME_A), (servo_b, HOME_B), (servo_c, HOME_C)])
    linear_retract()
    try:
        await wait(RETRACT_TIME)
    finally:
        linear_stop()


async def sequence_label():
    """라벨 있음: 서보 A만 동작 (B는 안 움직임)"""
    await go_a()
    set_phase("{}초 대기".format(HOLD_BEFORE_RETURN))
    await wait(HOLD_BEFORE_RETURN)
    await back_a()


async def sequence_no_label():
    """라벨 없음: B -> A -> 3초 대기 -> B, A 동시 복귀 -> 리니어 -> C"""
    await go_b()
    await go_a()
    set_phase("{}초 대기".format(HOLD_BEFORE_RETURN))
    await wait(HOLD_BEFORE_RETURN)
    await back_both()
    await linear_down_and_up()
    await turn_c()


async def guarded(func):
    """동작을 실행하고, 정지/오류를 안전하게 처리. 정상 완료면 True"""
    try:
        await func()
        return True
    except Stopped:
        linear_stop()
        set_phase("정지됨")
        log_event("정지 명령으로 동작을 중단했습니다", "warn")
        return False
    except Exception as e:
        linear_stop()
        report_error("동작 중 오류: {}".format(e))
        return False


# ---------------- XIAO 수신 ----------------
buf = b""
last_rx = ticks_ms()


def flush_uart():
    """동작하는 동안 쌓인 예전 판별 결과는 버림"""
    global buf, last_rx
    if uart.any():
        last_rx = ticks_ms()
    while uart.any():
        uart.read()
    buf = b""


def read_xiao():
    """XIAO에서 받은 줄들을 (라벨, 확률) 목록으로 돌려줌"""
    global buf, last_rx
    results = []
    n = uart.any()
    if not n:
        return results
    buf += uart.read(n)
    last_rx = ticks_ms()
    while b"\n" in buf:
        line, buf = buf.split(b"\n", 1)
        try:
            parts = line.decode().strip().split(",")
        except UnicodeError:
            continue
        if len(parts) != 2:
            continue
        if parts[0] == "READY":
            state["xiao"] = "정상"
            log_event("XIAO 카메라 준비 완료")
            continue
        if parts[0] == "ERROR":
            state["xiao"] = "오류"
            report_error("XIAO 오류: {}".format(parts[1]), stop=False)
            continue
        try:
            score = float(parts[1])
        except ValueError:
            continue
        results.append((parts[0], score))
        state["xiao"] = "정상"
        state["last_label"] = parts[0]
        state["last_score"] = score
        if SHOW_RX:
            print("수신:", parts[0], parts[1])
    if len(buf) > 256:
        buf = b""
    return results


# ---------------- 메인 제어 작업 ----------------
async def controller():
    global pending_home, last_rx
    armed = True
    last_label = None
    same_count = 0
    done_ms = ticks_ms()
    xiao_lost = False

    while True:
        results = read_xiao()

        # XIAO 통신 감시
        if ticks_diff(ticks_ms(), last_rx) > XIAO_TIMEOUT_MS:
            if not xiao_lost:
                xiao_lost = True
                state["xiao"] = "응답 없음"
                report_error("XIAO 카메라 데이터가 {}초 동안 없습니다 (전원/배선 확인)".format(
                    XIAO_TIMEOUT_MS // 1000), stop=False)
        elif xiao_lost:
            xiao_lost = False
            state["xiao"] = "정상"
            log_event("XIAO 카메라 통신 복구")
            notify("복구", "XIAO 카메라 통신이 복구되었습니다.", 3, ["white_check_mark"])

        if not state["running"]:
            armed = True
            last_label = None
            same_count = 0
            await asyncio.sleep_ms(50)
            continue

        # 시작 직후: 원점 복귀
        if pending_home:
            pending_home = False
            state["busy"] = True
            ok = await guarded(homing)
            state["busy"] = False
            flush_uart()
            last_rx = ticks_ms()
            armed = True
            last_label = None
            same_count = 0
            if ok:
                set_phase("판별 대기 중")
            continue

        for label, score in results:
            # background가 잡히면 즉시 재무장
            if label == LABEL_EMPTY:
                if score >= EMPTY_THRESHOLD:
                    if not armed:
                        set_phase("판별 대기 중")
                    armed = True
                    last_label = None
                    same_count = 0
                continue

            if label not in (LABEL_YES, LABEL_NO) or score < THRESHOLD:
                continue

            if label == last_label:
                same_count += 1
            else:
                last_label = label
                same_count = 1

            if not armed or same_count < CONFIRM_COUNT:
                continue

            state["busy"] = True
            led.on()
            if label == LABEL_YES:
                log_event("라벨 있음 판별 - 동작 시작")
                if await guarded(sequence_label):
                    state["n_label"] += 1
            else:
                log_event("라벨 없음 판별 - 동작 시작")
                if await guarded(sequence_no_label):
                    state["n_no_label"] += 1
            led.off()
            state["busy"] = False

            armed = False
            last_label = None
            same_count = 0
            flush_uart()
            last_rx = ticks_ms()        # 동작 중엔 수신을 안 했으므로 통신 감시 초기화
            done_ms = ticks_ms()
            if state["running"]:
                set_phase("다음 물체 대기 (쿨다운)")
            break

        # background를 못 잡아도, 동작이 끝난 뒤 쿨다운이 지나면 재무장
        if not armed and ticks_diff(ticks_ms(), done_ms) > COOLDOWN_MS:
            armed = True
            last_label = None
            same_count = 0
            flush_uart()
            set_phase("판별 대기 중")

        await asyncio.sleep_ms(10)


# ---------------- 초음파 센서 ----------------
def read_distance_cm():
    """거리(cm). 범위 밖이면 None, 센서 응답이 없으면 -2"""
    trig.value(0)
    sleep_us(2)
    trig.value(1)
    sleep_us(10)
    trig.value(0)
    t = time_pulse_us(echo, 1, 30000)
    if t == -2:
        return -2          # 에코가 아예 안 옴 = 배선/전원 문제
    if t < 0:
        return None        # 너무 멀어서 범위 밖
    return t * 0.0343 / 2


async def ultrasonic_task():
    near = 0
    fails = 0
    last_alert = None
    while True:
        d = read_distance_cm()
        if d == -2:
            fails += 1
            state["distance"] = None
            if fails == ULTRA_FAIL_LIMIT:
                state["ultra_ok"] = False
                report_error("초음파 센서 응답 없음 (배선/전원 확인)", stop=False)
        else:
            if not state["ultra_ok"]:
                state["ultra_ok"] = True
                log_event("초음파 센서 복구")
            fails = 0
            state["distance"] = None if d is None else round(d, 1)
            near = near + 1 if (d is not None and d <= DETECT_CM) else 0
            if near == DETECT_CONFIRM:
                if last_alert is None or ticks_diff(ticks_ms(), last_alert) > ULTRA_COOLDOWN_MS:
                    last_alert = ticks_ms()
                    msg = "초음파 센서 감지 ({:.1f} cm)".format(d)
                    log_event(msg, "warn")
                    notify("초음파 감지", msg, 4, ["warning"])
        await asyncio.sleep_ms(ULTRA_INTERVAL_MS)


# ---------------- 알림 (ntfy) ----------------
def send_ntfy(title, message, priority, tags):
    import urequests
    gc.collect()
    body = json.dumps({
        "topic": NTFY_TOPIC,
        "title": "[{}] {}".format(DEVICE_NAME, title),
        "message": "{}\n({})".format(message, now_str()),
        "priority": priority,
        "tags": tags,
    })
    r = urequests.post(NTFY_SERVER, data=body.encode(),
                       headers={"Content-Type": "application/json"})
    r.close()


async def notifier():
    while True:
        # 서보/리니어가 움직이는 중에는 전송(1~2초 걸림)을 미뤄 동작 타이밍을 지킴
        if notify_queue and wlan.isconnected() and not state["busy"]:
            item = notify_queue.pop(0)
            try:
                send_ntfy(*item)
            except Exception as e:
                print("알림 전송 실패:", e)
        await asyncio.sleep_ms(300)


# ---------------- Wi-Fi ----------------
rp2.country("KR")
wlan = network.WLAN(network.STA_IF)


def wifi_connect(timeout_s=15):
    wlan.active(True)
    try:
        wlan.config(pm=0xa11140)    # 절전 끄기 (앱 응답 빠르게)
    except Exception:
        pass
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    t0 = ticks_ms()
    while not wlan.isconnected() and ticks_diff(ticks_ms(), t0) < timeout_s * 1000:
        time.sleep_ms(200)
    if wlan.isconnected():
        state["ip"] = wlan.ifconfig()[0]
    return wlan.isconnected()


def sync_time():
    global time_synced
    try:
        import ntptime
        ntptime.settime()
        time_synced = True
    except Exception as e:
        print("시간 동기화 실패:", e)


async def wifi_task():
    while True:
        await asyncio.sleep(10)
        if wlan.isconnected():
            continue
        state["ip"] = None
        log_event("Wi-Fi 끊김 - 재연결 시도", "warn")
        try:
            wlan.disconnect()
        except Exception:
            pass
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        for _ in range(75):
            if wlan.isconnected():
                break
            await asyncio.sleep_ms(200)
        if wlan.isconnected():
            state["ip"] = wlan.ifconfig()[0]
            log_event("Wi-Fi 재연결: {}".format(state["ip"]))
            notify("Wi-Fi 재연결", "앱 주소: http://{}".format(state["ip"]), 3, ["wifi"])


# ---------------- 명령 ----------------
def cmd_start():
    global pending_home
    if state["running"]:
        return
    state["running"] = True
    state["error"] = None
    pending_home = True
    log_event("시작 명령")
    if NOTIFY_START_STOP:
        notify("시작", "작품 구동을 시작했습니다.", 2, ["arrow_forward"])


def cmd_stop():
    if not state["running"]:
        return
    state["running"] = False
    linear_stop()
    set_phase("정지됨")
    log_event("정지 명령", "warn")
    if NOTIFY_START_STOP:
        notify("정지", "작품 구동을 정지했습니다.", 2, ["stop_button"])


# ---------------- 웹 앱 ----------------
HTML = """<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes">
<title>PET 분류기</title><style>
:root{--bg:#f4f5f7;--card:#fff;--tx:#1d1f23;--mu:#6b7280;--ok:#16a34a;--warn:#d97706;--err:#dc2626;--line:#e5e7eb}
@media (prefers-color-scheme:dark){:root{--bg:#111318;--card:#1b1e25;--tx:#e8eaee;--mu:#9aa1ad;--line:#2a2e37}}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:var(--bg);color:var(--tx)}
main{max-width:560px;margin:0 auto;padding:16px}h1{font-size:20px;margin:4px 0 12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:12px}
.big{font-size:22px;font-weight:700}.row{display:flex;gap:8px;margin-bottom:12px}
button{flex:1;font-size:17px;font-weight:700;padding:14px;border:0;border-radius:10px;color:#fff}
#bs{background:var(--ok)}#bx{background:var(--err)}
.sub{background:transparent;color:var(--tx);border:1px solid var(--line);font-weight:500;font-size:14px;padding:10px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.k{font-size:12px;color:var(--mu)}
.v{font-size:16px;font-weight:600;margin-top:2px}
.dot{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px;background:var(--mu)}
#err{display:none;border-color:var(--err);color:var(--err);font-weight:600}
ul{list-style:none;padding:0;margin:0;font-size:13px}li{padding:6px 0;border-bottom:1px solid var(--line)}
.t{color:var(--mu);margin-right:6px}.error{color:var(--err)}.warn{color:var(--warn)}
</style></head><body><main>
<h1 id="nm">PET 분류기</h1>
<div class="card"><div class="k">상태</div><div class="big"><span class="dot" id="dot"></span><span id="st">연결 중...</span></div>
<div class="k" id="ph" style="margin-top:6px"></div></div>
<div class="card" id="err"></div>
<div class="row"><button id="bs" onclick="cmd('start')">시작</button><button id="bx" onclick="cmd('stop')">정지</button></div>
<div class="card grid">
<div><div class="k">XIAO 카메라</div><div class="v" id="xi">-</div></div>
<div><div class="k">마지막 판별</div><div class="v" id="lb">-</div></div>
<div><div class="k">초음파 거리</div><div class="v" id="ds">-</div></div>
<div><div class="k">처리 수 (라벨 / 무라벨)</div><div class="v" id="ct">-</div></div>
</div>
<div class="card"><div class="k" style="margin-bottom:6px">최근 기록</div><ul id="ev"></ul></div>
<div class="row"><button class="sub" onclick="cmd('test')">알림 테스트</button><button class="sub" onclick="cmd('clear')">오류 표시 지우기</button></div>
</main><script>
const $=id=>document.getElementById(id);
const LB={label:'라벨 있음',no_label:'라벨 없음',background:'비어 있음'};
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;');
async function cmd(c){if(c==='stop'||c==='start'){$('st').textContent='명령 전송 중...'}
try{await fetch('/api/'+c,{method:'POST'})}catch(e){}poll()}
async function poll(){try{const s=await (await fetch('/api/status',{cache:'no-store'})).json();
$('nm').textContent=s.name;$('st').textContent=s.running?'동작 중':'정지됨';
$('dot').style.background=s.error?'var(--err)':(s.running?'var(--ok)':'var(--mu)');
$('ph').textContent=s.phase;const e=$('err');
if(s.error){e.style.display='block';e.textContent='오류: '+s.error}else{e.style.display='none'}
$('xi').textContent=s.xiao;
$('lb').textContent=s.last_label?(LB[s.last_label]||s.last_label)+' ('+Math.round(s.last_score*100)+'%)':'-';
$('ds').textContent=!s.ultra_ok?'센서 오류':(s.distance==null?'범위 밖':s.distance+' cm');
$('ct').textContent=s.n_label+' / '+s.n_no_label;
$('ev').innerHTML=s.events.map(v=>'<li class="'+v.lv+'"><span class="t">'+esc(v.t)+'</span>'+esc(v.msg)+'</li>').join('');
}catch(x){$('st').textContent='연결 끊김 (같은 Wi-Fi인지 확인)';$('dot').style.background='var(--err)'}}
poll();setInterval(poll,1500);
</script></body></html>"""
HTML_BYTES = HTML.encode()
del HTML

STATUS_TEXT = {200: "OK", 404: "Not Found", 405: "Method Not Allowed"}


async def respond(writer, code, ctype, body):
    if isinstance(body, str):
        body = body.encode()
    head = ("HTTP/1.1 {} {}\r\nContent-Type: {}\r\nContent-Length: {}\r\n"
            "Cache-Control: no-store\r\nConnection: close\r\n\r\n").format(
        code, STATUS_TEXT.get(code, "OK"), ctype, len(body))
    writer.write(head.encode())
    writer.write(body)
    await writer.drain()


def status_json():
    s = dict(state)
    s.pop("busy")
    return json.dumps(s)


async def handle(reader, writer):
    try:
        line = await reader.readline()
        parts = line.decode().split()
        if len(parts) < 2:
            return
        method, path = parts[0], parts[1].split("?")[0]
        while True:                     # 헤더는 읽고 버림
            h = await reader.readline()
            if not h or h == b"\r\n":
                break

        if path == "/":
            await respond(writer, 200, "text/html; charset=utf-8", HTML_BYTES)
        elif path == "/api/status":
            await respond(writer, 200, "application/json", status_json())
        elif path.startswith("/api/"):
            if method != "POST":
                await respond(writer, 405, "application/json", '{"ok":false}')
                return
            cmd = path[5:]
            if cmd == "start":
                cmd_start()
            elif cmd == "stop":
                cmd_stop()
            elif cmd == "test":
                notify("알림 테스트", "알림이 정상적으로 도착했습니다.", 3, ["bell"])
                log_event("알림 테스트 전송")
            elif cmd == "clear":
                state["error"] = None
            else:
                await respond(writer, 404, "application/json", '{"ok":false}')
                return
            await respond(writer, 200, "application/json", '{"ok":true}')
        else:
            await respond(writer, 404, "text/plain", "not found")
    except Exception as e:
        print("웹 요청 오류:", e)
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


# ---------------- 시작 ----------------
async def supervise(name, func, stop_on_error):
    """작업이 예외로 죽으면 오류 알림을 보내고 다시 시작"""
    while True:
        try:
            await func()
        except Exception as e:
            linear_stop()
            report_error("{} 작업 오류: {}".format(name, e), stop=stop_on_error)
            await asyncio.sleep(2)


async def main():
    linear_stop()
    set_angle(servo_a, HOME_A)
    set_angle(servo_b, HOME_B)
    set_angle(servo_c, HOME_C)

    if wifi_connect():
        sync_time()
        log_event("Wi-Fi 연결: http://{}".format(state["ip"]))
        notify("작품 켜짐", "앱 주소: http://{}".format(state["ip"]), 3, ["rocket"])
    else:
        log_event("Wi-Fi 연결 실패 - 앱/알림 없이 동작", "error")

    asyncio.create_task(supervise("제어", controller, True))
    asyncio.create_task(supervise("초음파", ultrasonic_task, False))
    asyncio.create_task(supervise("알림", notifier, False))
    asyncio.create_task(supervise("Wi-Fi", wifi_task, False))
    await asyncio.start_server(handle, "0.0.0.0", 80)

    set_phase("정지됨 - 앱에서 시작을 누르세요")
    if AUTO_START:
        cmd_start()

    while True:
        await asyncio.sleep(3600)


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("정지")
finally:
    linear_stop()
    for s in (servo_a, servo_b, servo_c):
        s.deinit()
