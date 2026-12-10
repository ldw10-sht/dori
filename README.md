# PET병 라벨 판별 분리 장치

창의융합대회 출품작입니다. 카메라가 PET병에 라벨이 붙어 있는지 AI로 판별하고, 결과에 따라 서보 모터와 리니어 모터가 병을 다르게 처리합니다.

- **판별**: Seeed XIAO ESP32S3 Sense 카메라 + Edge Impulse 이미지 분류 모델 (`label` / `no_label` / `background`)
- **구동**: Raspberry Pi Pico WH (MicroPython) + 서보 3개 + 리니어 액추에이터
- **판별 속도**: 사진 1장에 약 0.18초 (처음 6.2초에서 줄임, [시행착오 기록](docs/TRIAL_AND_ERROR.md) 참고)

## 동작 흐름

```mermaid
flowchart LR
    CAM[XIAO 카메라<br/>320x240 촬영] --> AI[Edge Impulse 모델<br/>96x96 분류]
    AI -->|UART 115200<br/>label,확률,background 확률| PICO[Pico WH]
    PICO -->|label| A[GP8 서보 180→0도<br/>5초 후 복귀]
    PICO -->|no_label| B[GP9 → GP8 서보<br/>3초 후 복귀]
    B --> C[리니어 모터<br/>끝까지 내림 → 올림]
    C --> D[GP12 서보 0→60도<br/>복귀]
    PICO -->|background| E[아무 동작 안 함]
```

| XIAO 판별 | 피코 동작 |
|---|---|
| `label` (라벨 있음) | GP8 서보 180도 → 0도, 5초 대기, 180도로 복귀 |
| `no_label` (라벨 없음) | GP9 서보 180도 → 120도, 그다음 GP8 서보 180도 → 0도, 3초 대기 후 함께 복귀 → 리니어 모터 끝까지 내렸다가 올림 → GP12 서보 0도 → 60도 → 복귀 |
| `background` (아무것도 없음) | 동작하지 않고 계속 판별 |

오작동을 막는 장치:
- 같은 결과가 **3번 연속**(`CONFIRM_COUNT`) 나와야 동작합니다.
- 1등이 `label`이나 `no_label`이어도 **background 확률이 0.1 이상**(`BG_BLOCK`)이면 동작하지 않습니다.
- 한 번 동작한 뒤에는 빈 화면이 보이거나 5초가 지나야 다음 물체를 받습니다.
- 시연용으로 Thonny 셸에서 `1`(라벨 있음), `2`(라벨 없음)를 입력하면 판별과 상관없이 바로 동작합니다.

## 하드웨어

| 부품 | 역할 |
|---|---|
| Seeed XIAO ESP32S3 Sense | 카메라 촬영, AI 판별, 결과를 피코로 전송 |
| Raspberry Pi Pico WH | 서보·리니어 모터 제어 |
| 서보 모터 3개 (GP8, GP9, GP12) | 병 분류 동작 |
| 리니어 액추에이터 + BTS7960 계열 드라이버 (GP5, GP4) | 라벨 없는 병 누르기 |

배선은 [docs/WIRING.md](docs/WIRING.md)에 정리했습니다.

## 폴더 구조

```
pet-label-sorter/
├── xiao/                         XIAO ESP32S3 Sense (Arduino)
│   ├── xiao_to_pico/             ★ 최종 판별 코드 (피코로 결과 전송)
│   ├── xiao_usb_capture/         학습용 사진을 USB로 보내는 코드
│   └── xiao_capture_server/      학습용 사진을 Wi-Fi로 보내는 코드 (첫 시도)
├── pico/                         Raspberry Pi Pico WH (MicroPython)
│   ├── main.py                   ★ 최종 구동 코드
│   └── tests/                    서보·리니어 모터 하나씩 시험하는 코드
├── tools/                        PC용 Python 도구
│   ├── usb_capture_view.py       카메라 화면을 보면서 학습 사진 촬영
│   ├── usb_capture.py            정해진 장수만큼 자동 촬영
│   ├── view_judge.py             카메라 화면 + 판별 결과 실시간 보기
│   ├── view_result.py            판별 확률만 막대그래프로 보기
│   └── wifi_capture.py           Wi-Fi 촬영 서버용 자동 촬영 (첫 시도)
├── history/                      시행착오 과정의 코드
│   ├── xiao/                     화면 전송 기능을 넣기 전 판별 코드
│   ├── pico/                     서보 핀 GP6/8/14 시절 코드, 카메라 없이 한 번 도는 코드
│   ├── pico_uart0_variant/       다른 배선 버전 (UART GP0/GP1, 서보 GP6/8/14, 역방향 서보)
│   ├── ultrasonic/               초음파 센서·스위치로 물체 감지 시도 (최종본에서는 뺌)
│   ├── wifi_app/                 Wi-Fi 원격 제어 웹앱, LED 원격 제어, MIT App Inventor 앱
│   └── mqtt_led/                 Pico W 초음파 LED, 웹 서버, MQTT 스마트폰 연동 연습
└── docs/
    ├── TRIAL_AND_ERROR.md        시행착오와 해결 과정
    ├── WIRING.md                 배선
    └── EDGE_IMPULSE.md           모델 학습·배포 설정과 라이브러리 수정
```

## 실행 방법

### 1. XIAO (판별)
1. Arduino IDE에 esp32 보드 패키지(3.3.x)를 설치합니다.
2. Edge Impulse 프로젝트를 **Arduino library / TensorFlow Lite / int8**로 내려받아 `Sketch → Include Library → Add .ZIP Library`로 설치합니다.
3. [docs/EDGE_IMPULSE.md](docs/EDGE_IMPULSE.md)대로 라이브러리의 tensor arena 크기를 고칩니다.
4. 보드 **XIAO_ESP32S3**, PSRAM **OPI PSRAM**, USB CDC On Boot **Enabled**로 설정하고 `xiao/xiao_to_pico/xiao_to_pico.ino`를 업로드합니다.

### 2. Pico WH (구동)
1. Thonny에서 `pico/main.py`를 열어 피코에 `main.py`로 저장합니다. 전원만 넣어도 자동으로 실행됩니다.
2. 서보·리니어 모터가 따로 잘 도는지는 `pico/tests/`의 코드로 먼저 확인할 수 있습니다.

### 3. PC 도구
```bash
pip install pyserial opencv-python numpy
python tools/view_judge.py --port COM6
```

## 학습 데이터

| 클래스 | 휴대폰 사진 | XIAO 카메라 사진 | 합계 |
|---|---|---|---|
| label | 697 | 200 | 897 |
| no_label | 431 | 200 | 631 |
| background | 101 | 200 | 301 |

처음에는 휴대폰 사진(4000×3000)으로만 학습했다가, 실제 XIAO 카메라에서는 거의 `no_label`로만 판별되는 문제가 생겨 XIAO로 600장을 다시 찍어 넣었습니다. 사진 파일은 저장소에 넣지 않았습니다(배경에 사람이 찍힌 사진이 있음).

## 참고
- Wi-Fi가 들어가는 코드(`xiao/xiao_capture_server`, `tools/wifi_capture.py`, `history/wifi_app`)는 **Wi-Fi 이름과 비밀번호를 비워 두었습니다.** 쓰려면 직접 채우세요.
- Edge Impulse 모델 라이브러리는 용량과 라이선스 때문에 저장소에 넣지 않았습니다.
