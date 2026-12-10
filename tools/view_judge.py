"""XIAO 판별 화면 보기 - 카메라 화면과 판별 결과를 실시간으로 표시

사용법:
    python view_judge.py
    python view_judge.py --port COM6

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

COLORS = {"label": (80, 200, 80), "no_label": (80, 80, 230), "background": (200, 200, 200)}   # BGR


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM6", help="XIAO 포트 (예: COM6)")
    args = ap.parse_args()

    try:
        s = serial.Serial(args.port, 115200, timeout=2)
    except serial.SerialException as e:
        print("{} 포트를 열 수 없습니다: {}".format(args.port, e))
        print("- Arduino IDE의 Serial Monitor를 닫았는지 확인")
        sys.exit(1)
    time.sleep(1.0)
    s.reset_input_buffer()
    s.write(b"V")                       # 판별 화면 전송 켜기

    frame = None
    result = ("waiting...", 0.0)
    ms = ""
    win = "XIAO judge"
    cv2.namedWindow(win)
    print("판별 화면을 보는 중 - 창에서 Q 또는 Esc 로 종료")

    try:
        while True:
            line = s.readline()
            if line.startswith(b"IMG "):
                try:
                    size = int(line.split()[1])
                except (IndexError, ValueError):
                    continue
                data = s.read(size)
                img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                if img is not None:
                    frame = img
            else:
                text = line.decode(errors="ignore").strip()
                if text.startswith("-> Pico:"):
                    try:
                        parts = text.split(":", 1)[1].strip().split(",")
                        result = (parts[0], float(parts[1]))
                        bg = " / background {}".format(parts[2]) if len(parts) > 2 else ""
                        print("판별: {} {:.3f}{}".format(parts[0], result[1], bg))
                    except (ValueError, IndexError):
                        pass
                elif text.startswith("Predictions"):
                    ms = text.split("Classification:")[-1].split(",")[0].strip() if "Classification:" in text else ""

            if frame is not None:
                view = cv2.resize(frame, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
                h, w = view.shape[:2]
                side = min(h, w)
                x0 = (w - side) // 2
                cv2.rectangle(view, (x0, 0), (x0 + side - 1, side - 1), (0, 255, 255), 1)
                label, score = result
                color = COLORS.get(label, (255, 255, 255))
                cv2.rectangle(view, (0, 0), (w, 50), (0, 0, 0), -1)
                cv2.putText(view, "{}  {:.0f}%".format(label, score * 100), (10, 35),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 2)
                cv2.putText(view, ms, (w - 130, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)
                cv2.imshow(win, view)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if frame is not None and cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) < 1:
                break
    except KeyboardInterrupt:
        pass
    finally:
        try:
            s.write(b"v")               # 판별 화면 전송 끄기
        except serial.SerialException:
            pass
        s.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
