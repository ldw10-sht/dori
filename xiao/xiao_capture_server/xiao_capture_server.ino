/* XIAO ESP32S3 Sense - 학습용 사진 촬영 서버
 *
 * 1) 아래 WIFI_SSID / WIFI_PASSWORD 를 입력하고 업로드
 * 2) 시리얼 모니터(115200)에 나오는 주소를 브라우저로 열면 실시간 미리보기
 * 3) PC에서 capture.py --ip <주소> 로 자동 촬영
 *
 * 판별 코드(xiao_to_pico_1)와 같은 카메라 설정(QVGA 320x240, JPEG)으로 찍어서
 * 학습 사진과 실제 판별 사진이 같은 모습이 되게 함
 */

#include "esp_camera.h"
#include <WiFi.h>
#include "esp_http_server.h"

// ================= Wi-Fi (꼭 바꾸세요, 2.4GHz만 가능) =================
const char *WIFI_SSID = "";
const char *WIFI_PASSWORD = "";
// =====================================================================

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

static httpd_handle_t server = NULL;

static const char INDEX_HTML[] = R"rawliteral(<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>XIAO 촬영</title>
<style>body{margin:0;background:#111;color:#eee;font-family:sans-serif;text-align:center}
img{width:100%;max-width:640px;image-rendering:pixelated;margin-top:12px}
p{margin:8px}</style></head><body>
<p>XIAO 카메라 미리보기 (실제 학습 사진과 같은 화면)</p>
<img id="v" src="/capture">
<p>촬영은 PC에서 capture.py 로 하세요</p>
<script>
const v=document.getElementById('v');
function next(){v.src='/capture?t='+Date.now();}
v.onload=()=>setTimeout(next,300);
v.onerror=()=>setTimeout(next,1000);
</script></body></html>)rawliteral";

static esp_err_t index_handler(httpd_req_t *req) {
    httpd_resp_set_type(req, "text/html; charset=utf-8");
    return httpd_resp_send(req, INDEX_HTML, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t capture_handler(httpd_req_t *req) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
        Serial.println("촬영 실패");
        httpd_resp_send_500(req);
        return ESP_FAIL;
    }
    httpd_resp_set_type(req, "image/jpeg");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    esp_err_t res = httpd_resp_send(req, (const char *)fb->buf, fb->len);
    esp_camera_fb_return(fb);
    return res;
}

static void start_server() {
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    httpd_uri_t index_uri = { .uri = "/", .method = HTTP_GET, .handler = index_handler, .user_ctx = NULL };
    httpd_uri_t capture_uri = { .uri = "/capture", .method = HTTP_GET, .handler = capture_handler, .user_ctx = NULL };
    if (httpd_start(&server, &config) == ESP_OK) {
        httpd_register_uri_handler(server, &index_uri);
        httpd_register_uri_handler(server, &capture_uri);
    }
}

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

    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("카메라 초기화 실패 0x%x (Tools > PSRAM > OPI PSRAM 확인)\n", err);
        return false;
    }

    sensor_t *s = esp_camera_sensor_get();
    if (s->id.PID == OV3660_PID) {          // 판별 코드와 같은 보정
        s->set_vflip(s, 1);
        s->set_brightness(s, 1);
        s->set_saturation(s, 0);
    }
    return true;
}

void setup() {
    Serial.begin(115200);
    unsigned long t0 = millis();
    while (!Serial && millis() - t0 < 3000) {
        delay(10);
    }

    if (!camera_init()) {
        return;
    }
    Serial.println("카메라 준비 완료");

    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial.print("Wi-Fi 연결 중");
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println();

    start_server();
}

void loop() {
    // 시리얼 모니터를 늦게 열어도 주소를 볼 수 있게 5초마다 출력
    if (WiFi.status() == WL_CONNECTED) {
        Serial.printf("미리보기: http://%s   /   촬영: python capture.py --ip %s\n",
                      WiFi.localIP().toString().c_str(), WiFi.localIP().toString().c_str());
    } else {
        Serial.println("Wi-Fi 끊김 - 재연결 중");
        WiFi.reconnect();
    }
    delay(5000);
}
