# 리니어 모터 내리기만 (MicroPython)
from machine import Pin
from time import sleep

# 최종본 배선: RPWM = GP5, LPWM = GP4 (처음에는 GP18 / GP19 를 썼음)
RPWM = Pin(5, Pin.OUT, value=0)    # 정방향
LPWM = Pin(4, Pin.OUT, value=0)    # 역방향

DOWN_IS_FORWARD = True   # 올라가면 False로
DOWN_TIME = 8.0          # 끝까지 내려가는 시간(초), 넉넉하게


def stop():
    RPWM.value(0)
    LPWM.value(0)


try:
    stop()
    sleep(0.5)
    print("리니어 모터 내리는 중...")
    if DOWN_IS_FORWARD:
        LPWM.value(0)
        RPWM.value(1)
    else:
        RPWM.value(0)
        LPWM.value(1)
    sleep(DOWN_TIME)
    print("완료")
except KeyboardInterrupt:
    print("정지")
finally:
    stop()
