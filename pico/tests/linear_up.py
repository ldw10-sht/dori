# 리니어 모터 올리기만 (LPWM 쪽 배선 테스트)
from machine import Pin
from time import sleep

# 최종본 배선: RPWM = GP5, LPWM = GP4 (처음에는 GP18 / GP19 를 썼음)
RPWM = Pin(5, Pin.OUT, value=0)    # 정방향
LPWM = Pin(4, Pin.OUT, value=0)    # 역방향

UP_TIME = 12.0      # 넉넉하게


def stop():
    RPWM.value(0)
    LPWM.value(0)


try:
    stop()
    sleep(0.5)
    print("리니어 모터 올리는 중 (LPWM ON)")
    RPWM.value(0)
    LPWM.value(1)
    sleep(UP_TIME)
    print("완료")
except KeyboardInterrupt:
    print("정지")
finally:
    stop()
