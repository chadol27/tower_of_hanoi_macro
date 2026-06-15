# Tower of Hanoi Mouse Macro

Python mouse macro for solving a Tower of Hanoi website by clicking the
confirmation button once, then clicking source and target pegs for each move.

## Setup

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `python` is not available, install Python for Windows first and enable the
option that adds Python to PATH.

## Run

```powershell
python main.py
```

Or pass the disk count as the first argument:

```powershell
python main.py 5
```

1. Enter the number of disks.
2. Put the browser or game screen in the intended full-screen layout.
3. Press the space bar once to start.
4. Press the space bar again to stop the macro.

The space-bar interrupt listener runs separately from the mouse macro loop, so
the stop key can be detected while the macro is waiting between clicks.

## Click Reliability

The macro uses a human-like click sequence:

1. Move the mouse to the target.
2. Hold the left mouse button briefly.
3. Release the button.
4. Wait before the next click.

If the website still misses clicks, increase these values in `main.py`:

- `AFTER_MOVE_DELAY_SECONDS`
- `HOLD_CLICK_DELAY_SECONDS`
- `AFTER_CLICK_DELAY_SECONDS`
- `AFTER_CONFIRM_BUTTON_DELAY_SECONDS`

`pyautogui.PAUSE` is set to `0` in the program so PyAutoGUI does not add its
default delay after every mouse command.

## Click Positions

All positions are calculated from the current screen size.

- Confirmation button: `(50%, 92%)`
- Peg 1: `(17%, 50%)`
- Peg 2: `(50%, 50%)`
- Peg 3: `(83%, 50%)`

The target peg is peg 3, so the macro solves from peg 1 to peg 3.
