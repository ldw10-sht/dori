# Wi-Fi 연결 오류 진단: 주변 Wi-Fi 목록과 연결 상태 코드 확인 (MicroPython)
import network, time, rp2

rp2.country("KR")

SSID = ""          # 확인할 Wi-Fi 이름
PASSWORD = ""      # 비밀번호

wlan = network.WLAN(network.STA_IF)
wlan.active(True)

print("=== 주변 와이파이 목록 ===")
for net in wlan.scan():
    print(net[0].decode(), "/ 채널", net[2], "/ 신호", net[3])

print("\n=== 연결 시도:", SSID, "===")
wlan.connect(SSID, PASSWORD)
for i in range(20):
    s = wlan.status()
    print(i, "상태 코드:", s)
    if s == 3 or s < 0:
        break
    time.sleep(1)

msg = {
    3: "✅ 연결 성공",
    -1: "❌ 연결 실패 (일반 오류)",
    -2: "❌ 와이파이를 못 찾음 (이름 오타 / 5GHz / 너무 멂)",
    -3: "❌ 비밀번호 틀림",
}
print(msg.get(wlan.status(), "❌ 시간 초과 (상태 %d)" % wlan.status()))
if wlan.isconnected():
    print("IP:", wlan.ifconfig()[0])
