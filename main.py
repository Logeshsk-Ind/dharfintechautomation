import csv
import json
import logging
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import pyautogui

from config import (
    DOWNLOAD_DIR, OUTPUT_DIR, LOG_DIR, STATE_DIR,
    SEARCH_KEYWORD, START_PIN, END_PIN,
    REFERENCE_SCREEN_WIDTH, REFERENCE_SCREEN_HEIGHT,
    SEARCH_BAR, SEARCH_BUTTON, SAVE_BUTTON,
    RESULT_WAIT_SECONDS, DOWNLOAD_TIMEOUT_SECONDS,
    FILE_STABLE_SECONDS, CLICK_PAUSE_SECONDS,
    OVERWRITE_EXISTING, REQUIRE_MANUAL_START_CONFIRMATION,
)

STATE_FILE = STATE_DIR / "progress.json"
LOG_FILE = LOG_DIR / "automation.log"
SUMMARY_FILE = BASE_DIR_SUMMARY = (LOG_DIR / "extraction_summary.csv")

for folder in (DOWNLOAD_DIR, OUTPUT_DIR, LOG_DIR, STATE_DIR):
    folder.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=str(LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

pyautogui.FAILSAFE = True  # Move mouse to top-left to abort immediately.
pyautogui.PAUSE = CLICK_PAUSE_SECONDS


def scaled(point):
    """Scale screenshot coordinates to the current screen resolution."""
    width, height = pyautogui.size()
    x = round(point[0] * width / REFERENCE_SCREEN_WIDTH)
    y = round(point[1] * height / REFERENCE_SCREEN_HEIGHT)
    return x, y


def load_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            logging.exception("Could not read progress file; starting a fresh state.")
    return {"completed": [], "failed": [], "last_run": None}


def save_state(state):
    state["last_run"] = datetime.now().isoformat(timespec="seconds")
    temp = STATE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temp.replace(STATE_FILE)


def file_snapshot():
    """Return current CSV file signatures, including same-name files."""
    result = {}
    try:
        for path in DOWNLOAD_DIR.glob("*.csv"):
            try:
                stat = path.stat()
                result[str(path.resolve())] = (stat.st_mtime_ns, stat.st_size)
            except OSError:
                continue
    except OSError:
        logging.exception("Cannot read download folder: %s", DOWNLOAD_DIR)
    return result


def has_partial_download():
    patterns = ("*.crdownload", "*.part", "*.tmp", "*.download")
    return any(list(DOWNLOAD_DIR.glob(pattern)) for pattern in patterns)


def wait_for_csv(before):
    """Wait for a new/changed CSV and ensure its size remains stable."""
    deadline = time.monotonic() + DOWNLOAD_TIMEOUT_SECONDS
    last_candidate = None
    last_size = None
    stable_since = None

    while time.monotonic() < deadline:
        current = file_snapshot()
        changed = []

        for file_name, signature in current.items():
            if before.get(file_name) != signature:
                path = Path(file_name)
                if path.is_file() and path.stat().st_size > 0:
                    changed.append(path)

        if changed and not has_partial_download():
            candidate = max(changed, key=lambda p: p.stat().st_mtime_ns)
            try:
                size = candidate.stat().st_size
            except OSError:
                time.sleep(1)
                continue

            if candidate == last_candidate and size == last_size:
                if stable_since is not None and time.monotonic() - stable_since >= FILE_STABLE_SECONDS:
                    return candidate
            else:
                last_candidate = candidate
                last_size = size
                stable_since = time.monotonic()
        else:
            last_candidate = None
            last_size = None
            stable_since = None

        time.sleep(1)

    return None


def validate_csv(path):
    """Check that the download is a readable CSV, without assuming its columns."""
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError("Downloaded CSV is missing or empty.")

    # Try common encodings. Read a sample only; preserve the original CSV bytes.
    sample = path.read_bytes()[:8192]
    decoded = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded = sample.decode(encoding)
            break
        except UnicodeDecodeError:
            pass

    if decoded is None:
        raise ValueError("CSV sample could not be decoded.")

    try:
        dialect = csv.Sniffer().sniff(decoded[:4096], delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","

    rows = list(csv.reader(decoded.splitlines(), delimiter=delimiter))
    if not rows:
        raise ValueError("CSV has no readable rows.")

    return len(rows), len(rows[0])


def run_search(pin):
    query = f"{SEARCH_KEYWORD} in {pin}"
    print(f"  Search query: {query}")

    pyautogui.click(*scaled(SEARCH_BAR))
    pyautogui.hotkey("ctrl", "a")
    pyautogui.write(query, interval=0.035)
    pyautogui.click(*scaled(SEARCH_BUTTON))

    print(f"  Waiting {RESULT_WAIT_SECONDS}s for results...")
    time.sleep(RESULT_WAIT_SECONDS)


def export_pin(pin):
    before = file_snapshot()
    pyautogui.click(*scaled(SAVE_BUTTON))

    print("  Save clicked; waiting for CSV download...")
    downloaded = wait_for_csv(before)

    if downloaded is None:
        raise TimeoutError(
            f"No new/changed CSV detected in {DOWNLOAD_DIR} "
            f"within {DOWNLOAD_TIMEOUT_SECONDS} seconds."
        )

    row_count, column_count = validate_csv(downloaded)
    destination = OUTPUT_DIR / f"{pin}.csv"

    if destination.exists():
        if not OVERWRITE_EXISTING:
            raise FileExistsError(
                f"{destination} already exists. It was not overwritten."
            )
        destination.unlink()

    # Move only after the download is stable and readable.
    shutil.move(str(downloaded), str(destination))
    return destination, row_count, column_count


def append_summary(pin, status, file_path="", rows="", columns="", message=""):
    new_file = not SUMMARY_FILE.exists()
    with SUMMARY_FILE.open("a", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        if new_file:
            writer.writerow([
                "timestamp", "pin_code", "status",
                "file_path", "sample_rows", "sample_columns", "message"
            ])
        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),
            pin, status, str(file_path), rows, columns, message
        ])


def main():
    if not DOWNLOAD_DIR.exists():
        raise FileNotFoundError(f"Download folder does not exist: {DOWNLOAD_DIR}")

    state = load_state()
    screen = pyautogui.size()

    print("=" * 62)
    print("DHAR FINTECH | CAR MECHANICS CSV AUTOMATION")
    print("=" * 62)
    print(f"Screen: {screen.width} x {screen.height}")
    print(f"Downloads: {DOWNLOAD_DIR}")
    print(f"Output:   {OUTPUT_DIR}")
    print(f"PIN range: {START_PIN} to {END_PIN} ({END_PIN - START_PIN + 1} searches)")
    print()
    print("Before continuing:")
    print("  1. Open the scraper and maximize its window.")
    print("  2. Confirm its CSV download folder is the Downloads folder above.")
    print("  3. Keep the app visible and do not use the mouse/keyboard during the run.")
    print("  4. Check that the first test search returns the expected business results.")
    print()
    print("Emergency stop: move the mouse to the top-left screen corner.")
    if REQUIRE_MANUAL_START_CONFIRMATION:
        input("When the application is ready, press ENTER to start...")

    completed_set = set(state.get("completed", []))

    for pin in range(START_PIN, END_PIN + 1):
        pin_text = str(pin)
        destination = OUTPUT_DIR / f"{pin_text}.csv"

        if pin_text in completed_set and destination.exists():
            print(f"[SKIP] {pin_text} already completed.")
            continue

        if destination.exists() and not OVERWRITE_EXISTING:
            print(f"[SKIP] {pin_text}: output file already exists.")
            if pin_text not in state["completed"]:
                state["completed"].append(pin_text)
                save_state(state)
            continue

        print(f"\n[{pin_text}] Starting")
        logging.info("Starting PIN %s", pin_text)

        try:
            run_search(pin)
            output_file, rows, columns = export_pin(pin)

            if pin_text not in state["completed"]:
                state["completed"].append(pin_text)
            state["failed"] = [p for p in state.get("failed", []) if p != pin_text]
            save_state(state)

            append_summary(pin_text, "success", output_file, rows, columns)
            logging.info("PIN %s saved to %s", pin_text, output_file)
            print(f"[SUCCESS] {output_file.name} | sample rows: {rows}, columns: {columns}")

        except KeyboardInterrupt:
            print("\nStopped by user. Progress has been saved.")
            save_state(state)
            break

        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            logging.exception("PIN %s failed", pin_text)

            if pin_text not in state.setdefault("failed", []):
                state["failed"].append(pin_text)
            save_state(state)
            append_summary(pin_text, "failed", message=message)

            try:
                screenshot = LOG_DIR / f"error_{pin_text}_{int(time.time())}.png"
                pyautogui.screenshot().save(screenshot)
                print(f"  Error screenshot: {screenshot}")
            except Exception:
                logging.exception("Could not capture error screenshot")

            print(f"[FAILED] {pin_text}: {message}")
            print("Continuing to the next PIN code...")

    print("\n" + "=" * 62)
    print("RUN SUMMARY")
    print("=" * 62)
    print(f"Completed PINs recorded: {len(set(state.get('completed', [])))}")
    print(f"Failed PINs recorded:    {len(set(state.get('failed', [])))}")
    print(f"CSV folder:              {OUTPUT_DIR}")
    print(f"Summary report:          {SUMMARY_FILE}")
    print(f"Log file:                {LOG_FILE}")
    print("Run the script again to resume; completed PINs are skipped.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Fatal error: {error}")
        logging.exception("Fatal automation error")
        sys.exit(1)
