# Dhar Fintech – Car Mechanics Desktop CSV Automation

This project automates the visible Search and Save controls in the desktop app shown in the supplied screenshot.

## What it does

- Searches `car mechanics in <PIN>` for PIN codes 600017 through 600100.
- Clicks Search, waits for results, then clicks Save.
- Detects a new or changed CSV in the configured Downloads folder.
- Waits for the file to stop changing, then validates and moves it to:
  `C:\Dhar Fintech\Car_Mechanics\<PIN>.csv`
- Tracks completed and failed PIN codes in a JSON progress file.
- Writes a log and extraction summary CSV.
- Skips completed PINs when restarted.

## Requirements

- Windows 10/11
- Python 3
- The desktop application open, maximized, and ready
- The application configured to download CSVs to the Windows Downloads folder

## Setup

1. Extract this folder to a writable location, for example `C:\DharFintechAutomation`.
2. Run `setup.bat`.
3. Open `config.py` and confirm the download folder, coordinates, wait time, and PIN range.
4. Open the target application and maximize it.
5. Run `get_coordinates.py` if your screen geometry differs from the screenshot.
6. Run `run.bat`.

## Coordinate note

The supplied screenshot is 1234 x 990. The initial control points are:
- Search field: (435, 444)
- Search button: (1074, 444)
- Save button: (1117, 704)

Coordinates are scaled to the current display resolution. This scaling assumes the application is maximized and the layout scales proportionally. If the app is not maximized, recalibrate.

## First run: test only one PIN

In `config.py`, temporarily set:
```python
START_PIN = 600017
END_PIN = 600017
```
Run the automation and inspect `C:\Dhar Fintech\Car_Mechanics\600017.csv`.
Only restore the full range after verifying the search and export are correct.

## Resume

Run `run.bat` again. PIN codes recorded as completed and whose output CSV exists are skipped. Failed PIN codes are attempted again.

## Important limitations

- The application UI and download behavior can change. The script uses fixed wait times and screenshot-derived coordinates; it is not a guaranteed integration with the application's internals.
- The script assumes CSV downloads appear directly in the configured Downloads folder.
- If the app downloads a different file type, saves elsewhere, asks for a confirmation, or displays a dialog, adapt the script before running the full range.
- Do not run multiple instances simultaneously.
- The script does not bypass CAPTCHAs, access controls, rate limits, or other restrictions.
- Collect and use business information only where authorized and in compliance with the application's terms and applicable privacy/data-protection laws.
- The supplied application is an unofficial activated build; its safety and legitimacy have not been verified. Scan it and consider using a trusted, licensed copy before entering credentials or running it.

## Emergency stop

PyAutoGUI's fail-safe is enabled: move the mouse pointer to the top-left corner of the screen to trigger an emergency stop.
