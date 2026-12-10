# [시행착오 기록] GP6 서보와 GP14 서보가 같이 돈다고 해서, 하나씩 따로 움직여 보는 테스트
# GP6을 움직일 때 두 서보가 같이 돌면 배선 문제(같은 브레드보드 줄, 신호선 바뀜)
from machine import Pin, PWM
from time import sleep


def make_servo(pin):
    s = PWM(Pin(pin))
    s.freq(50)
    return s


def set_angle(servo, angle):
    pulse_ms = 0.6 + (2.4 - 0.6) * angle / 180
    servo.duty_u16(int(pulse_ms / 20 * 65535))


a = make_servo(6)
c = make_servo(14)
set_angle(a, 0)
set_angle(c, 0)
sleep(1)

print("GP6만 90도")
set_angle(a, 90)
sleep(2)
set_angle(a, 0)
sleep(1)

print("GP14만 90도")
set_angle(c, 90)
sleep(2)
set_angle(c, 0)
print("끝")
