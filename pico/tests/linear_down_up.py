# 리니어 모터만: 최대로 내림 -> 잠깐 대기 -> 최소로 올림 -> 종료 (MicroPython)
from machine import Pin
from time import sleep

# 최종본 배선: RPWM = GP5, LPWM = GP4 (처음에는 GP18 / GP19 를 썼음)
RPWM = Pin(5, Pin.OUT, value=0)    # 정방향
LPWM = Pin(4, Pin.OUT, value=0)    # 역방향

DOWN_IS_FORWARD = True   # 반대로 움직이면 False
EXTEND_TIME = 6.0        # 최대까지 내려가는 시간(초), 넉넉하게
RETRACT_TIME = 6.5       # 최소까지 올라오는 시간(초), 넉넉하게
HOLD_TIME = 1            # 최대 위치에서 멈추는 시간(초)
REPEAT = False           # True면 계속 반복


def stop():
    RPWM.value(0)
    LPWM.value(0)


def down():
    if DOWN_IS_FORWARD:
        LPWM.value(0)
        RPWM.value(1)
    else:
        RPWM.value(0)
        LPWM.value(1)


def up():
    if DOWN_IS_FORWARD:
        RPWM.value(0)
        LPWM.value(1)
    else:
        LPWM.value(0)
        RPWM.value(1)


try:
    stop()
    sleep(0.5)
    while True:
        print("리니어 모터 최대로 내림")
        down()
        sleep(EXTEND_TIME)
        stop()

        print("{}초 대기".format(HOLD_TIME))
        sleep(HOLD_TIME)

        print("리니어 모터 최소로 올림")
        up()
        sleep(RETRACT_TIME)
        stop()

        if not REPEAT:
            break
        sleep(1)
    print("완료")
except KeyboardInterrupt:
    print("정지")
finally:
    stop()
