"""XIAO ESP32S3 Sense (CameraWebServer) 자동 촬영 스크립트

사용법:
    python capture.py --ip 192.168.0.50
    python capture.py --ip 192.168.0.50 --interval 1.5 --count 100

사진은 dataset/<클래스>/<클래스>.<번호>.jpg 로 저장됩니다.
파일명이 '<라벨>.xxx.jpg' 형식이라 Edge Impulse에 업로드하면 라벨이 자동 지정됩니다.
표준 라이브러리만 사용하므로 별도 설치가 필요 없습니다.
"""
import argparse
import os
import sys
import time
import urllib.request

CLASSES = ["background", "label", "no_label"]


def grab(ip, timeout=5):
    url = "http://{}/capture".format(ip)
    with urllib.request.urlopen(url, timeout=timeout) as r:
        data = r.read()
    if len(data) < 1000 or data[:2] != b"\xff\xd8":
        raise ValueError("JPEG 이미지가 아닙니다 (len={})".format(len(data)))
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
    ap.add_argument("--ip", required=True, help="XIAO IP 주소 (예: 192.168.0.50)")
    ap.add_argument("--interval", type=float, default=1.5, help="촬영 간격(초)")
    ap.add_argument("--count", type=int, default=100, help="한 번에 찍을 장수")
    ap.add_argument("--out", default="dataset", help="저장 폴더")
    args = ap.parse_args()

    try:
        grab(args.ip)
        print("연결 확인: http://{}/capture OK".format(args.ip))
    except Exception as e:
        print("XIAO에 연결할 수 없습니다:", e)
        print("- IP 확인, PC와 같은 Wi-Fi인지 확인")
        print("- 브라우저에서 스트림(Start Stream)을 켜 두었다면 끄세요")
        sys.exit(1)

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
                    data = grab(args.ip)
                except Exception as e:
                    print("  촬영 실패, 재시도:", e)
                    time.sleep(1)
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


if __name__ == "__main__":
    main()
