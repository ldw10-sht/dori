# Pico W + 초음파 센서 + 스마트폰(MQTT) LED 제어

라벨 판별 장치와 별개로, Pico W를 Wi-Fi와 스마트폰으로 제어하는 방법을 익히려고 만든 코드입니다. 순서대로 발전시켰습니다.

| 파일 | 내용 |
|---|---|
| `1_ultrasonic_led_5cm.py` | 초음파 센서 5cm 안에 물체가 있으면 내장 LED 3초 켜기 (Wi-Fi 없음) |
| `2_wifi_web_ultrasonic_led.py` | Pico W 웹 서버. 같은 Wi-Fi의 브라우저에서 거리 보기, LED 켜기/끄기/자동 |
| `3_mqtt_ultrasonic_led.py` | MQTT로 스마트폰 앱과 연동. 거리값 전송 + LED on/off/auto 명령 |
| `4_mqtt_led_only.py` | 초음파 없이 MQTT로 LED만 켜고 끄기 |
| `5_wifi_diagnose.py` | Wi-Fi 연결 오류 진단 (주변 Wi-Fi 목록, 상태 코드) |
| `6_mqtt_led_standalone.py` | 노트북 없이 전원만으로 동작. LED 깜빡임으로 상태 표시, 문제 시 자동 재부팅 |

> Wi-Fi 이름·비밀번호는 비워 두었고, MQTT 토픽과 Client ID의 `CHANGE-ME`는 남들이 추측하기 어려운 값으로 바꿔서 쓰세요.

## 배선 (HC-SR04)

| HC-SR04 | Pico W | 물리 핀 |
|---|---|---|
| VCC | VBUS (5V) | 40번 |
| GND | GND | 38번 |
| Trig | GP16 | 21번 |
| Echo | 전압 분배(1kΩ/2kΩ) 거쳐 GP17 | 22번 |

LED는 Pico W 내장 LED(`Pin("LED")`)를 씁니다. Pico W에서는 `Pin(25)`가 아니라 `Pin("LED")`이어야 합니다.

## Wi-Fi를 쓸 때 쓰면 안 되는 핀

헤더 핀으로 나와 있는 GP0~GP22, GP26~GP28은 Wi-Fi와 상관없이 쓸 수 있습니다. Wi-Fi 칩(CYW43439)이 보드 안에서 쓰는 핀은 GP23(WL_ON), GP24(WL_D), GP25(WL_CS), GP29(WL_CLK, ADC3 공용)입니다.

## 스마트폰 연동 방법 비교

| 방법 | 필요한 앱 | 집 밖에서 제어 |
|---|---|---|
| 웹 서버 (`2_`) | 없음 (브라우저) | 안 됨 (같은 Wi-Fi만) |
| MQTT (`3_`, `4_`, `6_`) | IoT MQTT Panel (안드로이드) / MQTTool, EasyMQTT (아이폰) | 됨 |

```
[스마트폰 앱]  ⇄  [MQTT 브로커 (인터넷)]  ⇄  [Pico W]
```

## MQTT 라이브러리 설치 (셋 중 하나)

1. **Thonny**: 도구 → 패키지 관리 → `umqtt.simple` 검색 → 설치. Pico에 `lib/umqtt/simple.py`가 생기면 성공입니다.
2. **Pico W에서 직접**: Wi-Fi에 연결한 뒤 셸에서 `import mip; mip.install("umqtt.simple")`
3. **PC 터미널**: `pip install mpremote` 후 `mpremote mip install umqtt.simple`

`ImportError: no module named 'umqtt'`가 나오면 설치가 안 된 것이고, `no module named 'network'`가 나오면 Pico W용 펌웨어가 아닌 것입니다.

## IoT MQTT Panel 설정

- **연결**: Broker `broker.hivemq.com`, Port `1883`, Client ID는 Pico와 **다른 값**
- **Switch 패널**:

| 항목 | 값 |
|---|---|
| Disable dashboard prefix topic | 체크 (토픽 앞에 접두어가 붙지 않게) |
| Topic | `CHANGE-ME/pico/led` (코드와 대소문자까지 같게) |
| Subscribe Topic | 비워 두기 |
| Payload on / off | `on` / `off` |
| Retain | 체크 안 함 |
| QoS | 0 |

MQTT에는 데이터베이스가 없습니다. 앱에서 이름을 묻는 칸(Connection, Dashboard, Panel name)은 아무 이름이나 넣으면 됩니다.

## 시행착오

- **Wi-Fi 연결 오류**: `5_wifi_diagnose.py`로 원인을 찾았습니다. 상태 코드 -2는 Wi-Fi를 못 찾음(5GHz, 이름 오타), -3은 비밀번호 틀림입니다.
  - 아이폰 핫스팟은 "호환성 최대화"를 켜야 2.4GHz로 동작합니다. 이름의 아포스트로피가 특수문자(’)인 경우가 많아 영어 이름으로 바꾸는 것이 안전합니다.
  - 학교·카페처럼 로그인 화면이 뜨는 Wi-Fi는 쓸 수 없습니다.
- **노트북 없이 동작**: `main.py`로 저장하면 전원만 넣어도 실행됩니다. print를 볼 수 없어서 LED 깜빡임으로 상태를 보이게 했습니다(`6_`).
- **보조배터리**: Pico W는 전류를 적게 써서 일부 보조배터리가 자동으로 꺼집니다.
- **공개 브로커**: `broker.hivemq.com`은 누구나 쓰는 테스트 서버라, 토픽 이름을 알면 남도 명령을 보낼 수 있습니다. 계속 쓰려면 HiveMQ Cloud나 Adafruit IO 같은 개인 브로커(TLS, 8883 포트)를 씁니다.
