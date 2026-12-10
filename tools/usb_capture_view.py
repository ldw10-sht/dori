"""XIAO ESP32S3 Sense - 화면을 보면서 USB로 촬영 (Wi-Fi 필요 없음)

사용법:
    python usb_capture_view.py
    python usb_capture_view.py --port COM6 --interval 1

키 조작 (미리보기 창을 클릭한 상태에서):
    1 / 2 / 3 : 클래스 선택 (background / label / no_label)
    Space     : 지금 화면 한 장 저장
    A         : 자동 촬영 켜기/끄기 (interval 초마다 저장)
    Q / Esc   : 종료

Arduino IDE의 Serial Monitor는 꼭 닫아야 합니다 (포트를 같이 쓸 수 없음).
사진은 dataset/<클래스>/<클래스>.<번호>.jpg 로 저장됩니다 (XIAO가 보낸 JPEG 그대로).
"""
import argparse
import os
import sys
import time

import cv2
import numpy as np

from usb_capture import CLASSES, check, grab, next_index, open_port

KEYS = {ord("1"): 0, ord("2"): 1, ord("3"): 2}
COLORS = [(200, 200, 200), (80, 200, 80), (80, 80, 230)]   # BGR


def count_jpg(folder):
    if not os.path.isdir(folder):
        return 0
    return len([n for n in os.listdir(folder) if n.endswith(".jpg")])


def save(data, out, label):
    folder = os.path.join(out, label)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "{}.{:03d}.jpg".format(label, next_index(folder, label)))
    with open(path, "wb") as f:
        f.write(data)
    return path


def draw(frame, label_ix, auto, counts, flash):
    view = cv2.resize(frame, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
    h, w = view.shape[:2]
    # 판별에 쓰이는 영역(가운데 정사각형) 표시
    side = min(h, w)
    x0 = (w - side) // 2
    cv2.rectangle(view, (x0, 0), (x0 + side - 1, side - 1), (0, 255, 255), 1)

    cv2.rectangle(view, (0, 0), (w, 58), (0, 0, 0), -1)
    label = CLASSES[label_ix]
    cv2.putText(view, "[{}] {}".format(label_ix + 1, label), (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, COLORS[label_ix], 2)
    mode = "AUTO ON" if auto else "AUTO OFF"
    cv2.putText(view, mode, (w - 130, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65,
                (0, 0, 255) if auto else (180, 180, 180), 2)
    summary = "  ".join("{}:{}".format(c, counts[c]) for c in CLASSES)
    cv2.putText(view, summary, (10, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.putText(view, "1/2/3 class  Space save  A auto  Q quit", (10, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    if flash:
        cv2.rectangle(view, (0, 0), (w - 1, h - 1), (255, 255, 255), 6)
    return view


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM6", help="XIAO 포트 (예: COM6)")
    ap.add_argument("--interval", type=float, default=1.0, help="자동 촬영 간격(초)")
    ap.add_argument("--out", default="dataset", help="저장 폴더")
    args = ap.parse_args()

    try:
        s = open_port(args.port)
    except Exception as e:
        print("{} 포트를 열 수 없습니다: {}".format(args.port, e))
        print("- Arduino IDE의 Serial Monitor를 닫았는지 확인")
        sys.exit(1)
    status = check(s)
    if status != "OK camera":
        print("XIAO 응답:", status or "(없음)")
        print("- XIAO에 xiao_usb_capture.ino 를 올렸는지 확인")
        sys.exit(1)
    print("연결 확인: {} 카메라 OK - 미리보기 창에서 키를 누르세요".format(args.port))

    counts = {c: count_jpg(os.path.join(args.out, c)) for c in CLASSES}
    label_ix = 1
    auto = False
    last_auto = 0.0
    flash_until = 0.0
    win = "XIAO capture"
    cv2.namedWindow(win)

    while True:
        try:
            data = grab(s)
        except Exception as e:
            print("  촬영 실패, 재시도:", e)
            time.sleep(0.3)
            continue
        frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            continue

        now = time.time()
        save_now = auto and now - last_auto >= args.interval

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break
        if key in KEYS:
            label_ix = KEYS[key]
            print("클래스:", CLASSES[label_ix])
        elif key == ord(" "):
            save_now = True
        elif key in (ord("a"), ord("A")):
            auto = not auto
            last_auto = 0.0
            print("자동 촬영", "켜짐" if auto else "꺼짐")

        if save_now:
            label = CLASSES[label_ix]
            path = save(data, args.out, label)
            counts[label] += 1
            last_auto = now
            flash_until = now + 0.12
            print("  저장:", path)

        cv2.imshow(win, draw(frame, label_ix, auto, counts, now < flash_until))
        if cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) < 1:
            break

    cv2.destroyAllWindows()
    s.close()
    print("총:", ", ".join("{} {}장".format(c, counts[c]) for c in CLASSES))


if __name__ == "__main__":
    main()
