import time
import pyautogui

print("Move the pointer over a control to read its coordinates.")
print("Press Ctrl+C to quit.")
print("Screen size:", pyautogui.size())

try:
    while True:
        x, y = pyautogui.position()
        print(f"\rX={x:4d}  Y={y:4d}", end="", flush=True)
        time.sleep(0.1)
except KeyboardInterrupt:
    print("\nStopped.")
