import subprocess
import time
import signal
import random
import sys
import os
from datetime import datetime
from collections import namedtuple

MIN_DURATION = 20 * 60
MAX_DURATION = 40 * 60
COOLDOWN = 5

# Pre-compute hex values once to avoid repeated conversion
ClusterRange = namedtuple('ClusterRange', ['start', 'end', 'start_int', 'end_int'])

CLUSTERS = [
    ("b10000000000000000", "b4ffffffffffffffff"),
    ("b50000000000000000", "b9ffffffffffffffff"),
    ("ba0000000000000000", "bfffffffffffffffff"),

    ("a10000000000000000", "a4ffffffffffffffff"),
    ("a50000000000000000", "a9fffffffffffffff"),
    ("aa0000000000000000", "afffffffffffffffff"),

    ("c10000000000000000", "c4ffffffffffffffff"),
    ("c50000000000000000", "c9ffffffffffffffff"),
    ("ca0000000000000000", "cfffffffffffffffff")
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
    "-n", "4096",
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
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            preexec_fn=os.setsid if hasattr(os, 'setsid') else None
        )
        start_time = time.perf_counter()
        
        # More precise timing using perf_counter
        while time.perf_counter() - start_time < duration and _running:
            try:
                process.wait(timeout=min(1.0, duration - (time.perf_counter() - start_time)))
                log(f"✅ Process completed early")
                break
            except subprocess.TimeoutExpired:
                continue

        if process.poll() is None:
            log("⏹️  Stopping keyhunt...")
            process.send_signal(signal.SIGINT)

            try:
                process.wait(timeout=15)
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

    except Exception as e:
        log(f"❌ Error: {type(e).__name__}: {e}")
        try:
            process.kill()
        except:
            pass

    log(f"✔️  DONE {range_str}\n")
    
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