# [시행착오 기록] GP15 핀 자체가 정상인지 확인
# GP15(보드 20번 핀)를 점퍼선으로 3V3(36번 핀)에 대면 1, 떼면 0이 나와야 정상
from machine import Pin
from time import sleep

echo = Pin(15, Pin.IN, Pin.PULL_DOWN)
print("GP15를 3V3에 대면 1, 떼면 0이 나와야 합니다")
while True:
    print("GP15 =", echo.value())
    sleep(0.3)
