import subprocess
import time
import signal
import random
import sys
import os
from datetime import datetime
from collections import namedtuple

MIN_DURATION = 30 * 60
MAX_DURATION = 90 * 60
COOLDOWN = 2

# Pre-compute hex values once to avoid repeated conversion
ClusterRange = namedtuple('ClusterRange', ['start', 'end', 'start_int', 'end_int'])

CLUSTERS = [
    ("c000000000000000", "c0ffffffffffffffff"),
    ("c100000000000000", "c1ffffffffffffffff"),
    ("c200000000000000", "c2ffffffffffffffff"),
    ("c300000000000000", "c3ffffffffffffffff"),
    ("c400000000000000", "c4ffffffffffffffff"),
    ("c500000000000000", "c5ffffffffffffffff"),
    ("c600000000000000", "c6ffffffffffffffff"),
    ("c700000000000000", "c7ffffffffffffffff"),
    ("c800000000000000", "c8ffffffffffffffff"),
    ("c900000000000000", "c9ffffffffffffffff"),
    ("ca00000000000000", "caffffffffffffffff"),
    ("cb00000000000000", "cbffffffffffffffff"),
    ("cc00000000000000", "ccffffffffffffffff"),
    ("cd00000000000000", "cdffffffffffffffff"),
    ("ce00000000000000", "ceffffffffffffffff"),
    ("cf00000000000000", "cfffffffffffffffff"),
    ("a000000000000000", "a0ffffffffffffffff"),
    ("a100000000000000", "a1ffffffffffffffff"),
    ("a200000000000000", "a2ffffffffffffffff"),
    ("a300000000000000", "a3ffffffffffffffff"),
    ("a400000000000000", "a4ffffffffffffffff"),
    ("a500000000000000", "a5ffffffffffffffff"),
    ("a600000000000000", "a6ffffffffffffffff"),
    ("a700000000000000", "a7ffffffffffffffff"),
    ("a800000000000000", "a8ffffffffffffffff"),
    ("a900000000000000", "a9ffffffffffffffff"),
    ("aa00000000000000", "aaffffffffffffffff"),
    ("ab00000000000000", "abffffffffffffffff"),
    ("ac00000000000000", "acffffffffffffffff"),
    ("ad00000000000000", "adffffffffffffffff"),
    ("ae00000000000000", "aeffffffffffffffff"),
    ("af00000000000000", "afffffffffffffffff"),
    ("b000000000000000", "b0ffffffffffffffff"),
    ("b100000000000000", "b1ffffffffffffffff"),
    ("b200000000000000", "b2ffffffffffffffff"),
    ("b300000000000000", "b3ffffffffffffffff"),
    ("b400000000000000", "b4ffffffffffffffff"),
    ("b500000000000000", "b5ffffffffffffffff"),
    ("b600000000000000", "b6ffffffffffffffff"),
    ("b700000000000000", "b7ffffffffffffffff"),
    ("b800000000000000", "b8ffffffffffffffff"),
    ("b900000000000000", "b9ffffffffffffffff"),
    ("ba00000000000000", "baffffffffffffffff"),
    ("bb00000000000000", "bbffffffffffffffff"),
    ("bc00000000000000", "bcffffffffffffffff"),
    ("bd00000000000000", "bdffffffffffffffff"),
    ("be00000000000000", "beffffffffffffffff"),
    ("bf00000000000000", "bfffffffffffffffff")
]

# Pre-process clusters once at startup with cached int conversions
PROCESSED_CLUSTERS = [
    ClusterRange(start, end, int(start, 16), int(end, 16)) 
    if int(start, 16) <= int(end, 16)
    else ClusterRange(end, start, int(end, 16), int(start, 16))
    for start, end in CLUSTERS
]

BASE_CMD = (
    "./keyhunt",
    "-m", "address",
    "-f", "tests/72.txt",
    "-l", "compress",
    "-R",
    "-s", "64",
    "-t", "12",
    "-n", "8192",
    "-q"
)

LOG_FILE = "cluster_runs.log"

# Global state for graceful shutdown
_log_file_handle = None
_running = True


def setup_signal_handlers():
    """Setup graceful shutdown handlers"""
    def signal_handler(signum, frame):
        global _running
        _running = False
        log("⚠️  Shutdown signal received, finishing current cluster...")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


def log(msg):
    """Buffered logging for better performance"""
    global _log_file_handle
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    
    try:
        if _log_file_handle is None:
            _log_file_handle = open(LOG_FILE, "a", buffering=1)
        _log_file_handle.write(line + "\n")
    except IOError as e:
        print(f"Warning: Failed to write log: {e}", file=sys.stderr)


def cleanup_log():
    """Ensure log file is properly closed"""
    global _log_file_handle
    if _log_file_handle:
        try:
            _log_file_handle.close()
        except:
            pass
        _log_file_handle = None


def run_cluster(cluster_range):
    """Execute cluster scan with optimized process handling"""
    duration = random.randint(MIN_DURATION, MAX_DURATION)
    range_str = f"{cluster_range.start}:{cluster_range.end}"
    cmd = BASE_CMD + ("-r", range_str)

    log(f"🚀 START {range_str} | {duration//60} min")

    try:
        # Use more efficient subprocess creation
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            preexec_fn=os.setsid if hasattr(os, 'setsid') else None
        )
        start_time = time.perf_counter()
        
        # More precise timing using perf_counter
        while time.perf_counter() - start_time < duration and _running:
            try:
                process.wait(timeout=min(1.0, duration - (time.perf_counter() - start_time)))
                # Process completed early - capture output
                stdout, stderr = process.communicate()
                if stdout.strip():
                    log(f"📤 stdout: {stdout.strip()}")
                if stderr.strip():
                    log(f"📤 stderr: {stderr.strip()}")
                log(f"✅ Process completed early")
                break
            except subprocess.TimeoutExpired:
                continue

        if process.poll() is None:
            log("⏹️  Stopping keyhunt...")
            process.send_signal(signal.SIGINT)

            try:
                process.wait(timeout=15)
                stdout, stderr = process.communicate()
                if stdout.strip():
                    log(f"📤 stdout: {stdout.strip()}")
                if stderr.strip():
                    log(f"📤 stderr: {stderr.strip()}")
                log("✅ Clean exit")
            except subprocess.TimeoutExpired:
                log("⚠️  Force killing...")
                try:
                    if hasattr(os, 'killpg'):
                        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                    else:
                        process.kill()
                except:
                    pass
                stdout, stderr = process.communicate()
                if stdout.strip():
                    log(f"📤 stdout: {stdout.strip()}")
                if stderr.strip():
                    log(f"📤 stderr: {stderr.strip()}")

    except Exception as e:
        log(f"❌ Error: {type(e).__name__}: {e}")
        try:
            process.kill()
        except:
            pass

    log(f"✔️  DONE {range_str}\n")
    
    # Check if key was found
    if os.path.exists("KEYFOUNDKEYFOUND.txt"):
        try:
            with open("KEYFOUNDKEYFOUND.txt", "r") as f:
                content = f.read().strip()
                if content:
                    log(f"🎉 KEY FOUND! Results: {content}")
        except:
            pass
    
    if _running:
        time.sleep(COOLDOWN)


def main():
    """Main orchestration loop"""
    setup_signal_handlers()
    
    try:
        log("🔥 Cluster Runner Started")

        cycle_count = 0
        while _running:
            # Shuffle indices instead of copying and shuffling list
            indices = list(range(len(PROCESSED_CLUSTERS)))
            random.shuffle(indices)

            cycle_count += 1
            log(f"🔁 Cycle {cycle_count} started ({len(PROCESSED_CLUSTERS)} clusters)")

            for idx in indices:
                if not _running:
                    break
                run_cluster(PROCESSED_CLUSTERS[idx])

    except KeyboardInterrupt:
        log("⚠️  Interrupted")
    finally:
        cleanup_log()


if __name__ == "__main__":
    main()