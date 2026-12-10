# Pico W 웹 서버: 같은 Wi-Fi의 폰/PC 브라우저에서 거리 확인 + LED 제어 (MicroPython)
# 초음파 자동 감지(5cm 이내면 LED 3초)와 웹 수동 제어를 둘 다 지원
import network
import time
import uasyncio as asyncio
from machine import Pin, time_pulse_us

SSID = ""          # Wi-Fi 이름 (2.4GHz)
PASSWORD = ""      # Wi-Fi 비밀번호

TRIG = Pin(16, Pin.OUT)
ECHO = Pin(17, Pin.IN)
led = Pin("LED", Pin.OUT)

DETECT_CM = 5
LED_ON_MS = 3000

auto_mode = True      # True: 초음파 자동, False: 웹에서 수동 제어
distance = None
led_until = None


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(SSID, PASSWORD)
    for _ in range(20):
        if wlan.isconnected():
            break
        print("와이파이 연결 중...")
        time.sleep(1)
    if not wlan.isconnected():
        raise RuntimeError("와이파이 연결 실패 (SSID/비밀번호, 2.4GHz 여부 확인)")
    ip = wlan.ifconfig()[0]
    print("접속 주소: http://" + ip)
    return ip


def get_distance_cm():
    TRIG.low()
    time.sleep_us(2)
    TRIG.high()
    time.sleep_us(10)
    TRIG.low()
    duration = time_pulse_us(ECHO, 1, 30000)
    if duration < 0:
        return None
    return duration * 0.0343 / 2


async def sensor_loop():
    global distance, led_until
    while True:
        distance = get_distance_cm()
        if auto_mode:
            now = time.ticks_ms()
            if led_until is None:
                if distance is not None and distance <= DETECT_CM:
                    led.on()
                    led_until = time.ticks_add(now, LED_ON_MS)
            elif time.ticks_diff(now, led_until) >= 0:
                led.off()
                led_until = None
        await asyncio.sleep_ms(100)


def page():
    d = "측정 불가" if distance is None else "{:.1f} cm".format(distance)
    mode = "자동(초음파)" if auto_mode else "수동"
    state = "ON" if led.value() else "OFF"
    return """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="1">
<title>Pico W</title>
<style>
body{font-family:sans-serif;text-align:center;margin-top:30px}
a{display:inline-block;margin:6px;padding:14px 24px;background:#2d6cdf;color:#fff;border-radius:8px;text-decoration:none}
</style></head><body>
<h2>Pico W 제어</h2>
<p>거리: <b>%s</b></p>
<p>LED: <b>%s</b> / 모드: <b>%s</b></p>
<a href="/on">LED 켜기</a><a href="/off">LED 끄기</a><br>
<a href="/auto">자동 모드</a>
</body></html>""" % (d, state, mode)


async def handle(reader, writer):
    global auto_mode, led_until
    try:
        request_line = await reader.readline()
        while True:                       # 나머지 헤더 버리기
            line = await reader.readline()
            if not line or line == b"\r\n":
                break
        parts = request_line.split()
        path = parts[1].decode() if len(parts) > 1 else "/"

        if path in ("/on", "/off", "/auto"):
            if path == "/on":
                auto_mode = False
                led_until = None
                led.on()
            elif path == "/off":
                auto_mode = False
                led_until = None
                led.off()
            else:
                auto_mode = True
                led_until = None
                led.off()
            writer.write("HTTP/1.0 303 See Other\r\nLocation: /\r\n\r\n")
        else:
            writer.write("HTTP/1.0 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n\r\n")
            writer.write(page())
        await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()


async def main():
    connect_wifi()
    asyncio.create_task(sensor_loop())
    await asyncio.start_server(handle, "0.0.0.0", 80)
    while True:
        await asyncio.sleep(1)


led.off()
asyncio.run(main())
