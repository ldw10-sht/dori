# =====================================================================
#  Pico WH - Wi-Fi 웹앱으로 LED 켜기/끄기 (MicroPython)
#  main.py(작품 원격제어)와 같은 방식: 피코가 웹앱을 띄우고 휴대폰 브라우저로 접속
#
#  휴대폰을 같은 Wi-Fi에 연결 -> 브라우저에서 http://<피코 IP> 접속
# =====================================================================

import time
import network
import rp2
import asyncio
from machine import Pin
from time import ticks_ms, ticks_diff

# ================= 설정 (꼭 바꾸세요) =================
WIFI_SSID = ""
WIFI_PASSWORD = ""

LED_PIN = "LED"            # 피코 내장 LED / 외부 LED를 쓰면 핀 번호로 (예: 20)
ACTIVE_HIGH = True         # 외부 LED가 LOW일 때 켜지는 배선이면 False

# 노트북 없이 쓸 때 피코 주소를 알아내는 방법 (하나 이상 쓰세요)
HOSTNAME = "pico-led"      # 주소창에 http://pico-led.local 로 접속 (지원하는 기기만)
STATIC_IP = ""             # 고정 IP를 쓰려면 예: "192.168.0.200" (빈 칸이면 자동)
GATEWAY = "192.168.0.1"    # 고정 IP를 쓸 때 공유기 주소
NTFY_TOPIC = ""            # ntfy 토픽을 넣으면 켜질 때 접속 주소를 휴대폰으로 알림
# =====================================================

led = Pin(LED_PIN, Pin.OUT)
led_on = False


def set_led(on):
    global led_on
    led_on = on
    led.value(1 if on == ACTIVE_HIGH else 0)
    print("LED", "켜짐" if on else "꺼짐")


# ---------------- Wi-Fi ----------------
rp2.country("KR")
wlan = network.WLAN(network.STA_IF)


try:
    network.hostname(HOSTNAME)
except Exception:
    pass


def wifi_connect(timeout_s=15):
    wlan.active(True)
    if STATIC_IP:
        wlan.ifconfig((STATIC_IP, "255.255.255.0", GATEWAY, "8.8.8.8"))
    try:
        wlan.config(pm=0xa11140)    # 절전 끄기 (응답 빠르게)
    except Exception:
        pass
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    t0 = ticks_ms()
    while not wlan.isconnected() and ticks_diff(ticks_ms(), t0) < timeout_s * 1000:
        time.sleep_ms(200)
    return wlan.isconnected()


def blink(times, ms=150):
    """노트북이 없을 때 상태 표시용 LED 깜빡임"""
    for _ in range(times):
        led.value(1 if ACTIVE_HIGH else 0)
        time.sleep_ms(ms)
        led.value(0 if ACTIVE_HIGH else 1)
        time.sleep_ms(ms)


def notify_ip(ip):
    if not NTFY_TOPIC:
        return
    try:
        import urequests
        r = urequests.post("https://ntfy.sh/" + NTFY_TOPIC,
                           data="LED 제어 주소: http://{}".format(ip).encode())
        r.close()
    except Exception as e:
        print("알림 전송 실패:", e)


# ---------------- 웹 앱 ----------------
HTML = """<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes">
<title>LED 제어</title><style>
:root{--bg:#f4f5f7;--card:#fff;--tx:#1d1f23;--mu:#6b7280;--on:#f59e0b;--line:#e5e7eb}
@media (prefers-color-scheme:dark){:root{--bg:#111318;--card:#1b1e25;--tx:#e8eaee;--mu:#9aa1ad;--line:#2a2e37}}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:var(--bg);color:var(--tx)}
main{max-width:420px;margin:0 auto;padding:16px}h1{font-size:20px;margin:4px 0 12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:12px;text-align:center}
.bulb{width:90px;height:90px;border-radius:50%;margin:6px auto 12px;background:var(--line);transition:.2s}
.bulb.on{background:var(--on);box-shadow:0 0 30px var(--on)}
.big{font-size:22px;font-weight:700}.row{display:flex;gap:8px}
button{flex:1;font-size:17px;font-weight:700;padding:14px;border:0;border-radius:10px;color:#fff}
#b1{background:#16a34a}#b0{background:#4b5563}
</style></head><body><main>
<h1>LED 제어</h1>
<div class="card"><div class="bulb" id="bulb"></div><div class="big" id="st">연결 중...</div></div>
<div class="row"><button id="b1" onclick="cmd('on')">켜기</button><button id="b0" onclick="cmd('off')">끄기</button></div>
</main><script>
const $=id=>document.getElementById(id);
function show(s){$('st').textContent=s.on?'켜짐':'꺼짐';$('bulb').className='bulb'+(s.on?' on':'')}
async function cmd(c){try{show(await (await fetch('/api/'+c,{method:'POST'})).json())}catch(e){$('st').textContent='연결 끊김'}}
async function poll(){try{show(await (await fetch('/api/status',{cache:'no-store'})).json())}catch(e){$('st').textContent='연결 끊김 (같은 Wi-Fi인지 확인)'}}
poll();setInterval(poll,2000);
</script></body></html>"""
HTML_BYTES = HTML.encode()
del HTML


async def respond(writer, code, ctype, body):
    if isinstance(body, str):
        body = body.encode()
    head = ("HTTP/1.1 {} {}\r\nContent-Type: {}\r\nContent-Length: {}\r\n"
            "Cache-Control: no-store\r\nConnection: close\r\n\r\n").format(
        code, "OK" if code == 200 else "Error", ctype, len(body))
    writer.write(head.encode())
    writer.write(body)
    await writer.drain()


def status_json():
    return '{"on":true}' if led_on else '{"on":false}'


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
        elif path in ("/api/on", "/api/off", "/api/toggle") and method == "POST":
            if path == "/api/on":
                set_led(True)
            elif path == "/api/off":
                set_led(False)
            else:
                set_led(not led_on)
            await respond(writer, 200, "application/json", status_json())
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


async def wifi_task():
    """Wi-Fi가 끊기면 다시 연결"""
    while True:
        await asyncio.sleep(10)
        if wlan.isconnected():
            continue
        print("Wi-Fi 끊김 - 재연결 시도")
        try:
            wlan.disconnect()
        except Exception:
            pass
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        for _ in range(75):
            if wlan.isconnected():
                print("Wi-Fi 재연결: http://{}".format(wlan.ifconfig()[0]))
                break
            await asyncio.sleep_ms(200)


async def main():
    set_led(False)
    time.sleep(2)                       # 전원 연결 직후 안정화
    if wifi_connect():
        ip = wlan.ifconfig()[0]
        print("Wi-Fi 연결 완료 - 휴대폰 브라우저에서 접속: http://{}".format(ip))
        blink(3)                        # 3번 깜빡임 = 연결 성공
        notify_ip(ip)
    else:
        print("Wi-Fi 연결 실패 - SSID/비밀번호와 2.4GHz 여부를 확인하세요 (10초마다 재시도)")
        blink(10, 60)                   # 빠르게 10번 = 연결 실패, 자동 재시도
    asyncio.create_task(wifi_task())
    await asyncio.start_server(handle, "0.0.0.0", 80)
    while True:
        await asyncio.sleep(3600)


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("정지")
finally:
    set_led(False)
