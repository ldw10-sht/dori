# [시행착오 기록] GP6 서보가 안 돌아서 GP6만 움직여 보는 테스트
# 코드의 6번은 GP6(보드 물리 9번 핀)이고, 물리 6번 핀은 GP4 - 핀 번호를 헷갈린 것이 원인 후보
from machine import Pin, PWM
from time import sleep

servo = PWM(Pin(6))
servo.freq(50)


def set_angle(angle):
    pulse_ms = 0.6 + (2.4 - 0.6) * angle / 180
    servo.duty_u16(int(pulse_ms / 20 * 65535))


print("0도")
set_angle(0)
sleep(1.5)
print("90도")
set_angle(90)
sleep(1.5)
print("0도")
set_angle(0)
