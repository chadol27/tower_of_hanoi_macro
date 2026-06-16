import sys
import time
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Lock
from typing import Any, Dict, Generator, List, Optional, Tuple

import pyautogui
import yaml
from pynput import keyboard


INTERRUPT_POLL_SECONDS = 0.1
CONFIG_PATH = Path("config.yml")
MODE_MOUSE = "MOUSE"
MODE_KEYBOARD = "KEYBOARD"
VALID_MODES = {MODE_MOUSE, MODE_KEYBOARD}

CONFIRM_BUTTON_PERCENT = (0.50, 0.92)
PEG_PERCENTAGES = {
    1: (0.17, 0.50),
    2: (0.50, 0.50),
    3: (0.83, 0.50),
}


@dataclass(frozen=True)
class MacroConfig:
    mode: str
    after_move_delay_seconds: float
    hold_click_delay_seconds: float
    after_click_delay_seconds: float
    after_confirm_button_delay_seconds: float
    keyboard_hold_delay_seconds: float
    after_key_press_delay_seconds: float


class SpaceController:
    def __init__(self) -> None:
        self.start_event = Event()
        self.stop_event = Event()
        self._lock = Lock()
        self._space_down = False
        self._listener: Optional[keyboard.Listener] = None

    def start_interrupt_thread(self) -> None:
        if self._listener is not None:
            return

        self._listener = keyboard.Listener(
            on_press=self.on_press,
            on_release=self.on_release,
        )
        self._listener.start()

    def stop_interrupt_thread(self) -> None:
        if self._listener is None:
            return

        self._listener.stop()
        self._listener.join(timeout=1.0)
        self._listener = None

    def on_press(self, key: keyboard.Key) -> None:
        if key != keyboard.Key.space:
            return

        with self._lock:
            if self._space_down:
                return
            self._space_down = True

            if not self.start_event.is_set():
                self.start_event.set()
            else:
                self.stop_event.set()

    def on_release(self, key: keyboard.Key) -> None:
        if key == keyboard.Key.space:
            with self._lock:
                self._space_down = False


def read_non_negative_number(config: Dict[str, Any], key: str) -> float:
    if key not in config:
        raise ValueError(f"Missing required config value: {key}")

    value = config[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Config value must be a number: {key}")

    if value < 0:
        raise ValueError(f"Config value must be greater than or equal to 0: {key}")

    return float(value)


def read_mode(config: Dict[str, Any]) -> str:
    key = "mode"
    if key not in config:
        raise ValueError(f"Missing required config value: {key}")

    value = config[key]
    if not isinstance(value, str):
        raise ValueError(f"Config value must be MOUSE or KEYBOARD: {key}")

    mode = value.upper()
    if mode not in VALID_MODES:
        raise ValueError(f"Config value must be MOUSE or KEYBOARD: {key}")

    return mode


def load_config(config_path: Path = CONFIG_PATH) -> MacroConfig:
    if not config_path.is_file():
        raise ValueError(f"Config file not found: {config_path}")

    try:
        with config_path.open("r", encoding="utf-8") as config_file:
            raw_config = yaml.safe_load(config_file)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in {config_path}: {exc}") from exc

    if not isinstance(raw_config, dict):
        raise ValueError(f"Config file must contain YAML key/value pairs: {config_path}")

    return MacroConfig(
        mode=read_mode(raw_config),
        after_move_delay_seconds=read_non_negative_number(
            raw_config,
            "after_move_delay_seconds",
        ),
        hold_click_delay_seconds=read_non_negative_number(
            raw_config,
            "hold_click_delay_seconds",
        ),
        after_click_delay_seconds=read_non_negative_number(
            raw_config,
            "after_click_delay_seconds",
        ),
        after_confirm_button_delay_seconds=read_non_negative_number(
            raw_config,
            "after_confirm_button_delay_seconds",
        ),
        keyboard_hold_delay_seconds=read_non_negative_number(
            raw_config,
            "keyboard_hold_delay_seconds",
        ),
        after_key_press_delay_seconds=read_non_negative_number(
            raw_config,
            "after_key_press_delay_seconds",
        ),
    )


def read_disk_count() -> int:
    while True:
        raw_value = input("Enter disk count: ").strip()
        try:
            disk_count = int(raw_value)
        except ValueError:
            print("Please enter a number.")
            continue

        if disk_count <= 0:
            print("Please enter a number greater than or equal to 1.")
            continue

        return disk_count


def parse_disk_count_argument(args: List[str]) -> Optional[int]:
    if not args:
        return None

    if len(args) > 1:
        raise ValueError("Usage: python main.py [disk_count]")

    try:
        disk_count = int(args[0])
    except ValueError as exc:
        raise ValueError("disk_count must be a number.") from exc

    if disk_count <= 0:
        raise ValueError("disk_count must be greater than or equal to 1.")

    return disk_count


def percent_to_screen(percent_xy: Tuple[float, float]) -> Tuple[int, int]:
    width, height = pyautogui.size()
    x_percent, y_percent = percent_xy
    return round(width * x_percent), round(height * y_percent)


def build_positions() -> Tuple[Tuple[int, int], Dict[int, Tuple[int, int]]]:
    confirm_position = percent_to_screen(CONFIRM_BUTTON_PERCENT)
    peg_positions = {
        peg_number: percent_to_screen(percent_xy)
        for peg_number, percent_xy in PEG_PERCENTAGES.items()
    }
    return confirm_position, peg_positions


def hanoi_moves(
    disk_count: int,
    source: int = 1,
    auxiliary: int = 2,
    target: int = 3,
) -> Generator[Tuple[int, int], None, None]:
    if disk_count == 1:
        yield source, target
        return

    yield from hanoi_moves(disk_count - 1, source, target, auxiliary)
    yield source, target
    yield from hanoi_moves(disk_count - 1, auxiliary, source, target)


def build_hanoi_move_list(
    disk_count: int,
    source: int = 1,
    auxiliary: int = 2,
    target: int = 3,
) -> List[Tuple[int, int]]:
    moves: List[Tuple[int, int]] = []

    def append_moves(count: int, src: int, aux: int, dst: int) -> None:
        if count == 1:
            moves.append((src, dst))
            return

        append_moves(count - 1, src, dst, aux)
        moves.append((src, dst))
        append_moves(count - 1, aux, src, dst)

    append_moves(disk_count, source, auxiliary, target)
    return moves


def interruptible_sleep(seconds: float, stop_event: Event) -> bool:
    if seconds <= 0:
        return not stop_event.is_set()

    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if stop_event.is_set():
            return False
        time.sleep(min(INTERRUPT_POLL_SECONDS, deadline - time.monotonic()))
    return not stop_event.is_set()


def click_position(
    position: Tuple[int, int],
    stop_event: Event,
    config: MacroConfig,
    after_click_delay_seconds: Optional[float] = None,
) -> bool:
    if stop_event.is_set():
        return False

    if after_click_delay_seconds is None:
        after_click_delay_seconds = config.after_click_delay_seconds

    x, y = position
    pyautogui.moveTo(x, y)
    if not interruptible_sleep(config.after_move_delay_seconds, stop_event):
        return False

    pyautogui.mouseDown(x=x, y=y, button="left")
    if not interruptible_sleep(config.hold_click_delay_seconds, stop_event):
        pyautogui.mouseUp(x=x, y=y, button="left")
        return False

    pyautogui.mouseUp(x=x, y=y, button="left")
    return interruptible_sleep(after_click_delay_seconds, stop_event)


def press_peg_key(peg_number: int, stop_event: Event, config: MacroConfig) -> bool:
    if stop_event.is_set():
        return False

    key = str(peg_number)
    pyautogui.keyDown(key)
    if not interruptible_sleep(config.keyboard_hold_delay_seconds, stop_event):
        pyautogui.keyUp(key)
        return False

    pyautogui.keyUp(key)
    return interruptible_sleep(config.after_key_press_delay_seconds, stop_event)


def select_peg(
    peg_number: int,
    peg_positions: Dict[int, Tuple[int, int]],
    stop_event: Event,
    config: MacroConfig,
) -> bool:
    if config.mode == MODE_KEYBOARD:
        return press_peg_key(peg_number, stop_event, config)

    return click_position(peg_positions[peg_number], stop_event, config)


def run_macro(disk_count: int, controller: SpaceController, config: MacroConfig) -> bool:
    confirm_position, peg_positions = build_positions()

    print("Press the space bar to start.")
    controller.start_event.wait()

    print("Started. Press the space bar again to stop.")

    if not click_position(
        confirm_position,
        controller.stop_event,
        config,
        config.after_confirm_button_delay_seconds,
    ):
        return False

    moves = build_hanoi_move_list(disk_count)
    for source, target in moves:
        if controller.stop_event.is_set():
            return False

        if not select_peg(source, peg_positions, controller.stop_event, config):
            return False
        if not select_peg(target, peg_positions, controller.stop_event, config):
            return False

    return True


def main() -> int:
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0
    pyautogui.MINIMUM_DURATION = 0
    pyautogui.MINIMUM_SLEEP = 0

    try:
        config = load_config()
    except ValueError as exc:
        print(exc)
        return 2

    try:
        disk_count = parse_disk_count_argument(sys.argv[1:])
    except ValueError as exc:
        print(exc)
        return 2

    if disk_count is None:
        disk_count = read_disk_count()

    controller = SpaceController()
    controller.start_interrupt_thread()

    try:
        completed = run_macro(disk_count, controller, config)
    except pyautogui.FailSafeException:
        print("Stopped by PyAutoGUI failsafe.")
        completed = False
    finally:
        controller.stop_interrupt_thread()

    if completed:
        print("Completed.")
        return 0

    print("Stopped.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
