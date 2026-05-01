import subprocess
import time
import signal
import random
from datetime import datetime

MIN_DURATION = 20 * 60
MAX_DURATION = 40 * 60
COOLDOWN = 5

CLUSTERS = [
    ("b10000000000000000", "b4ffffffffffffffff"),
    ("b50000000000000000", "b9ffffffffffffffff"),
    ("ba0000000000000000", "bfffffffffffffffff"),

    ("910000000000000000", "94ffffffffffffffff"),
    ("950000000000000000", "99ffffffffffffffff"),
    ("9a0000000000000000", "9fffffffffffffffff"),

    ("c10000000000000000", "c4ffffffffffffffff"),
    ("c50000000000000000", "c9ffffffffffffffff"),
    ("ca0000000000000000", "cfffffffffffffffff")
]

BASE_CMD = [
    "./keyhunt",
    "-m", "address",
    "-f", "tests/72.txt",
    "-l", "compress",
    "-R",
    "-s", "64",
    "-t", "12",
    "-n", "4096",
    "-q"
]

LOG_FILE = "cluster_runs.log"


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


def run_cluster(start, end):
    # ✅ ensure correct order
    if int(start, 16) > int(end, 16):
        start, end = end, start

    duration = random.randint(MIN_DURATION, MAX_DURATION)
    cmd = BASE_CMD + ["-r", f"{start}:{end}"]

    log(f"🚀 START {start} → {end} | {duration//60} min")

    process = subprocess.Popen(cmd)

    try:
        time.sleep(duration)

        log("⏹️ Stopping keyhunt...")
        process.send_signal(signal.SIGINT)

        try:
            process.wait(timeout=15)
            log("✅ Clean exit")
        except subprocess.TimeoutExpired:
            log("⚠️ Force killing...")
            process.kill()

    except Exception as e:
        log(f"❌ Error: {e}")
        process.kill()

    log(f"✔️ DONE {start} → {end}\n")
    time.sleep(COOLDOWN)


def main():
    log("🔥 Cluster Runner Started")

    while True:
        clusters = CLUSTERS.copy()
        random.shuffle(clusters)

        log("🔁 New cycle started")

        for start, end in clusters:
            run_cluster(start, end)


if __name__ == "__main__":
    main()