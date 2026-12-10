# Edge Impulse 모델 학습·배포

## 임펄스 설정

| 블록 | 설정 |
|---|---|
| 입력 (Image data) | 96×96, Resize mode: Fit shortest axis, 가운데 기준 |
| 처리 (Image) | Color depth: RGB |
| 학습 (Transfer learning) | MobileNetV2 96×96 0.35 (final layer 16 neurons, dropout 0.1) |
| 학습 횟수 | 30 epoch (처음에는 10), learned optimizer, 데이터 늘리기(augmentation) 켬 |
| 클래스 | background, label, no_label |

XIAO 코드도 320×240 사진의 가운데를 정사각형으로 잘라 96×96으로 줄이기 때문에, 입력 설정은 학습과 같습니다.

## 배포 설정

| 항목 | 값 | 이유 |
|---|---|---|
| Deployment target | Arduino library | |
| Inference engine | **TensorFlow Lite** | EON Compiler는 ESP-NN 가속과 메모리 계산이 맞지 않아 재부팅됨 |
| Model optimization | Quantized (int8) | ESP-NN 가속은 int8 전용 |

## 라이브러리를 설치한 뒤 고칠 곳

ESP32-S3의 ESP-NN 가속은 계산용 공간이 더 필요해서, 그대로 쓰면 `AllocateTensors() failed`가 납니다. 라이브러리 안의 두 파일에서 tensor arena 크기를 **400000**으로 늘립니다. 원래 숫자는 모델마다 다릅니다.

`src/tflite-model/tflite_learn_<프로젝트ID>_<블록ID>.h`
```c
#define EI_CLASSIFIER_TFLITE_LEARN_..._ARENA_SIZE     400000
const size_t tflite_learn_..._arena_size = 400000;
```

`src/model-parameters/model_metadata.h`
```c
#define EI_CLASSIFIER_TFLITE_LARGEST_ARENA_SIZE     400000
```

> 라이브러리를 다시 내려받으면 원래대로 돌아가므로 매번 다시 고쳐야 합니다.

판별 코드(`xiao_to_pico.ino`)에는 모델 계산 메모리를 빠른 내부 RAM에 먼저 잡도록 `ei_malloc`, `ei_calloc`을 다시 정의해 두었습니다.

## 컴파일 (명령줄)

```bash
arduino-cli compile --clean --fqbn "esp32:esp32:XIAO_ESP32S3:PSRAM=opi,CDCOnBoot=default" xiao/xiao_to_pico
arduino-cli upload -p COM6 --fqbn "esp32:esp32:XIAO_ESP32S3:PSRAM=opi,CDCOnBoot=default" xiao/xiao_to_pico
```

- 라이브러리를 바꾼 뒤에는 꼭 `--clean`으로 처음부터 컴파일합니다. 압축 파일에서 푼 라이브러리 파일의 날짜가 예전 컴파일 결과물보다 오래돼, 예전 결과물이 그대로 재사용된 적이 있습니다.
- 이 보드에서 `CDCOnBoot=default`가 USB CDC **켜기**, `CDCOnBoot=cdc`가 **끄기**입니다.
- ESP-NN이 실제로 들어갔는지는 펌웨어의 함수 목록에서 `esp_nn_`으로 시작하는 이름이 있는지로 확인했습니다(`xtensa-esp32s3-elf-nm`).

## 결과

| 설정 | 판별 시간 (1장) |
|---|---|
| EON + ESP-NN | 재부팅 (동작 안 함) |
| ESP-NN 끔 | 6.2초 |
| TensorFlow Lite + ESP-NN + arena 400KB | **0.18초** |
