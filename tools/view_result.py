"""XIAO 판별 결과 보기 - 판별 결과와 확률을 큰 글씨로 실시간 표시

사용법:
    python view_result.py
    python view_result.py --port COM6

XIAO에 xiao_to_pico_1.ino (판별 코드)가 올라가 있어야 합니다.
Arduino IDE의 Serial Monitor는 꼭 닫아야 합니다 (포트를 같이 쓸 수 없음).
창을 클릭한 상태에서 Q 또는 Esc 로 종료합니다.
"""
import argparse
import sys
import time

import cv2
import numpy as np
import serial

LABELS = ["background", "label", "no_label"]
COLORS = {"label": (80, 200, 80), "no_label": (80, 80, 230), "background": (180, 180, 180)}   # BGR
W, H = 640, 360


def draw(probs, top, ms, age):
    img = np.full((H, W, 3), 30, np.uint8)
    if top is None:
        cv2.putText(img, "waiting for XIAO...", (30, 190), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (200, 200, 200), 2)
        return img
    cv2.putText(img, top, (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 2.2, COLORS.get(top, (255, 255, 255)), 4)
    cv2.putText(img, "{:.0f}%".format(probs.get(top, 0) * 100), (W - 170, 90),
                cv2.FONT_HERSHEY_SIMPLEX, 1.6, (255, 255, 255), 3)
    for i, name in enumerate(LABELS):
        y = 150 + i * 60
        p = probs.get(name, 0.0)
        cv2.putText(img, name, (30, y + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (230, 230, 230), 2)
        cv2.rectangle(img, (220, y), (220 + 300, y + 36), (70, 70, 70), -1)
        cv2.rectangle(img, (220, y), (220 + int(300 * p), y + 36), COLORS[name], -1)
        cv2.putText(img, "{:.3f}".format(p), (535, y + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (230, 230, 230), 2)
    status = "{}   updated {:.1f}s ago".format(ms, age)
    cv2.putText(img, status, (30, H - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (160, 160, 160), 1)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM6", help="XIAO 포트 (예: COM6)")
    args = ap.parse_args()

    try:
        s = serial.Serial(args.port, 115200, timeout=0.2)
    except serial.SerialException as e:
        print("{} 포트를 열 수 없습니다: {}".format(args.port, e))
        print("- Arduino IDE의 Serial Monitor를 닫았는지 확인")
        sys.exit(1)

    probs, cur = {}, {}
    top, ms, last = None, "", time.time()
    win = "XIAO result"
    cv2.namedWindow(win)
    print("판별 결과를 보는 중 - 창에서 Q 또는 Esc 로 종료")

    try:
        while True:
            for raw in s.readlines():
                text = raw.decode(errors="ignore").strip()
                if text.startswith("Predictions"):
                    cur = {}
                    if "Classification:" in text:
                        ms = "classification " + text.split("Classification:")[-1].split(",")[0].strip()
                elif ":" in text and text.split(":")[0].strip() in LABELS:
                    name, val = text.split(":", 1)
                    try:
                        cur[name.strip()] = float(val)
                    except ValueError:
                        pass
                elif text.startswith("-> Pico:"):
                    parts = text.split(":", 1)[1].strip().split(",")
                    top = parts[0]
                    probs = dict(cur) if cur else {top: float(parts[1])}
                    last = time.time()
                    print("판별: {:<10} {}".format(top, "  ".join(
                        "{} {:.3f}".format(n, probs.get(n, 0.0)) for n in LABELS)))

            cv2.imshow(win, draw(probs, top, ms, time.time() - last))
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) < 1:
                break
    except KeyboardInterrupt:
        pass
    finally:
        s.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
