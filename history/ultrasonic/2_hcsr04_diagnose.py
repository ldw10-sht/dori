# [시행착오 기록] 초음파 센서 진단 (GP14 = TRIG, GP15 = ECHO)
# TRIG / ECHO 선이 바뀌었는지까지 자동으로 확인
from machine import Pin, time_pulse_us
from time import sleep, sleep_us


def test(trig_pin, echo_pin):
    trig = Pin(trig_pin, Pin.OUT, value=0)
    echo = Pin(echo_pin, Pin.IN)
    print("\n[TRIG=GP{}, ECHO=GP{}]".format(trig_pin, echo_pin))
    print("  대기 중 ECHO 값:", echo.value(), "(정상은 0)")
    ok = 0
    for _ in range(5):
        trig.value(0)
        sleep_us(2)
        trig.value(1)
        sleep_us(10)
        trig.value(0)
        t = time_pulse_us(echo, 1, 30000)
        if t == -2:
            print("  응답 없음 (ECHO 신호가 안 들어옴)")
        elif t == -1:
            print("  신호가 너무 김 (ECHO가 계속 HIGH)")
        else:
            print("  거리: {:.1f} cm".format(t / 58.0))
            ok += 1
        sleep(0.2)
    return ok


a = test(14, 15)
b = test(15, 14)      # TRIG/ECHO 선이 바뀌었는지 확인

print("\n===== 결과 =====")
if a:
    print("정상입니다. 원래 코드를 그대로 쓰면 됩니다.")
elif b:
    print("TRIG와 ECHO 선이 바뀌어 있습니다. 두 선을 서로 바꿔 꽂으세요.")
else:
    print("둘 다 실패 - 전원(VBUS 5V), 핀 위치, 전압 분배 저항을 확인하세요.")
