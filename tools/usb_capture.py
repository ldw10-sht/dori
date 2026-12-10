"""XIAO ESP32S3 Sense USB 자동 촬영 스크립트 (Wi-Fi 필요 없음)

사용법:
    python usb_capture.py
    python usb_capture.py --port COM6 --interval 1 --count 150

XIAO에 xiao_usb_capture.ino 를 올린 뒤 실행하세요.
Arduino IDE의 Serial Monitor는 꼭 닫아야 합니다 (포트를 같이 쓸 수 없음).

사진은 dataset/<클래스>/<클래스>.<번호>.jpg 로 저장됩니다.
파일명이 '<라벨>.xxx.jpg' 형식이라 Edge Impulse에 업로드하면 라벨이 자동 지정됩니다.
"""
import argparse
import os
import sys
import time

try:
    import serial
except ImportError:
    print("pyserial이 없습니다. 먼저 설치하세요:  python -m pip install pyserial")
    sys.exit(1)

CLASSES = ["background", "label", "no_label"]


def open_port(port):
    s = serial.Serial(port, 115200, timeout=3)
    time.sleep(1.5)                     # 포트를 열 때 보드가 재시작할 수 있음
    s.reset_input_buffer()
    return s


def check(s):
    s.write(b"P")
    line = s.readline().decode(errors="ignore").strip()
    return line


def grab(s):
    s.reset_input_buffer()
    s.write(b"C")
    header = s.readline().decode(errors="ignore").strip()
    if not header.startswith("IMG "):
        raise ValueError("응답 오류: {!r}".format(header))
    size = int(header.split()[1])
    data = s.read(size)
    if len(data) != size or data[:2] != b"\xff\xd8":
        raise ValueError("JPEG 이미지가 아닙니다 ({}/{} 바이트)".format(len(data), size))
    return data


def next_index(folder, label):
    n = 0
    for name in os.listdir(folder):
        if name.startswith(label + "."):
            try:
                n = max(n, int(name.split(".")[1]))
            except (ValueError, IndexError):
                pass
    return n + 1


def choose_label():
    print("\n촬영할 클래스를 고르세요:")
    for i, c in enumerate(CLASSES, 1):
        print("  {}) {}".format(i, c))
    print("  q) 종료")
    while True:
        s = input("> ").strip().lower()
        if s == "q":
            return None
        if s.isdigit() and 1 <= int(s) <= len(CLASSES):
            return CLASSES[int(s) - 1]
        print("1~{} 또는 q 를 입력하세요.".format(len(CLASSES)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM6", help="XIAO 포트 (예: COM6)")
    ap.add_argument("--interval", type=float, default=1.0, help="촬영 간격(초)")
    ap.add_argument("--count", type=int, default=150, help="한 번에 찍을 장수")
    ap.add_argument("--out", default="dataset", help="저장 폴더")
    args = ap.parse_args()

    try:
        s = open_port(args.port)
    except serial.SerialException as e:
        print("{} 포트를 열 수 없습니다: {}".format(args.port, e))
        print("- Arduino IDE의 Serial Monitor를 닫았는지 확인")
        print("- USB 케이블과 포트 번호 확인")
        sys.exit(1)

    status = check(s)
    if status != "OK camera":
        print("XIAO 응답:", status or "(없음)")
        print("- XIAO에 xiao_usb_capture.ino 를 올렸는지 확인")
        print("- 카메라 오류면 Tools > PSRAM > OPI PSRAM 으로 다시 업로드")
        sys.exit(1)
    print("연결 확인: {} 카메라 OK".format(args.port))

    while True:
        label = choose_label()
        if label is None:
            break
        folder = os.path.join(args.out, label)
        os.makedirs(folder, exist_ok=True)

        input("'{}' {}장, {}초 간격. 준비되면 Enter (중단: Ctrl+C) ".format(
            label, args.count, args.interval))

        idx = next_index(folder, label)
        saved = 0
        try:
            while saved < args.count:
                t0 = time.time()
                try:
                    data = grab(s)
                except Exception as e:
                    print("  촬영 실패, 재시도:", e)
                    time.sleep(0.5)
                    continue
                path = os.path.join(folder, "{}.{:03d}.jpg".format(label, idx))
                with open(path, "wb") as f:
                    f.write(data)
                idx += 1
                saved += 1
                print("  [{}/{}] {}".format(saved, args.count, path))
                wait = args.interval - (time.time() - t0)
                if wait > 0:
                    time.sleep(wait)
        except KeyboardInterrupt:
            print("\n중단됨 ({}장 저장)".format(saved))
        print("'{}' 폴더에 총 {}장".format(
            label, len([n for n in os.listdir(folder) if n.endswith(".jpg")])))

    s.close()


if __name__ == "__main__":
    main()
