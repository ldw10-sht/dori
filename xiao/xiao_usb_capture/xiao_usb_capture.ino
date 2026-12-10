/* XIAO ESP32S3 Sense - USB 케이블로 학습용 사진 보내기 (Wi-Fi 필요 없음)
 *
 * PC의 usb_capture.py 가 'C' 를 보내면 사진 한 장을 찍어서
 *   "IMG <바이트 수>\n" + JPEG 데이터
 * 형식으로 USB 시리얼로 보냄
 *
 * 판별 코드(xiao_to_pico_1)와 같은 카메라 설정(QVGA 320x240, JPEG 화질 12)으로 찍어서
 * 학습 사진과 실제 판별 사진이 같은 모습이 되게 함
 */

#include "esp_camera.h"

#define ROTATE_180  1   // 1: 화면을 180도 돌림 (판별 코드와 꼭 같은 값으로)

// ---------------- XIAO ESP32S3 Sense 카메라 핀 ----------------
#define PWDN_GPIO_NUM     -1
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM     10
#define SIOD_GPIO_NUM     40
#define SIOC_GPIO_NUM     39
#define Y9_GPIO_NUM       48
#define Y8_GPIO_NUM       11
#define Y7_GPIO_NUM       12
#define Y6_GPIO_NUM       14
#define Y5_GPIO_NUM       16
#define Y4_GPIO_NUM       18
#define Y3_GPIO_NUM       17
#define Y2_GPIO_NUM       15
#define VSYNC_GPIO_NUM    38
#define HREF_GPIO_NUM     47
#define PCLK_GPIO_NUM     13

static bool camera_ok = false;

static bool camera_init() {
    camera_config_t config = {};
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.ledc_timer = LEDC_TIMER_0;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size = FRAMESIZE_QVGA;     // 판별 코드와 같은 320x240
    config.jpeg_quality = 12;               // 판별 코드와 같은 화질
    config.fb_count = 2;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.grab_mode = CAMERA_GRAB_LATEST;  // 항상 가장 최근 화면

    if (esp_camera_init(&config) != ESP_OK) {
        return false;
    }

    sensor_t *s = esp_camera_sensor_get();
    if (s->id.PID == OV3660_PID) {          // 판별 코드와 같은 보정
        s->set_vflip(s, 1);
        s->set_brightness(s, 1);
        s->set_saturation(s, 0);
    }
#if ROTATE_180                              // 판별 코드와 같은 방향
    s->set_vflip(s, !s->status.vflip);
    s->set_hmirror(s, !s->status.hmirror);
#endif
    return true;
}

static void send_photo() {
    if (!camera_ok) {
        Serial.print("ERR camera\n");
        return;
    }
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
        Serial.print("ERR capture\n");
        return;
    }
    Serial.printf("IMG %u\n", (unsigned)fb->len);
    Serial.write(fb->buf, fb->len);
    Serial.flush();
    esp_camera_fb_return(fb);
}

void setup() {
    Serial.begin(115200);
    Serial.setTxTimeoutMs(2000);            // PC가 읽는 동안 사진 데이터가 버려지지 않게
    delay(500);
    Serial.print("BOOT\n");
    camera_ok = camera_init();
    Serial.print(camera_ok ? "READY\n" : "ERR camera\n");
}

void loop() {
    while (Serial.available()) {
        char c = Serial.read();
        if (c == 'C') {
            send_photo();
        } else if (c == 'P') {              // 연결 확인
            Serial.print(camera_ok ? "OK camera\n" : "ERR camera\n");
        }
    }
    delay(1);
}
