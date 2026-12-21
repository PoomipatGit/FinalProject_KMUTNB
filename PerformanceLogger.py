
import csv
import time
from pathlib import Path
from datetime import datetime


class PerformanceLogger:

    def __init__(self, folder="PerformanceLogs"):

        self.folder = Path(__file__).resolve().parent / folder
        self.folder.mkdir(parents=True, exist_ok=True)

        self.file = None
        self.writer = None
        self.start_time = None
        self.previous_time = None
        self.active = False
        self.file_path = None

    def start(self, mode="CP"):

        if self.active:
            self.stop()

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        self.file_path = self.folder / (
            f"{mode}_{timestamp}.csv"
        )

        self.file = open(
            self.file_path,
            "w",
            newline="",
            encoding="utf-8"
        )

        self.writer = csv.writer(self.file)

        self.writer.writerow([
            "Time_s",
            "dt_s",
            "Mode",
            "Voltage_ref_V",
            "Current_ref_A",
            "Power_ref_W",
            "Voltage_meas_V",
            "Current_meas_A",
            "Power_meas_W",
            "Power_error_W",
            "Resistance_est_Ohm",
            "Regulation_mode"
        ])

        self.start_time = time.monotonic()
        self.previous_time = None
        self.active = True

        print(f"[LOGGER]: Started -> {self.file_path}")

    def log(
        self,
        mode,
        voltage_ref,
        current_ref,
        power_ref,
        voltage,
        current,
        regulation_mode
    ):

        if not self.active:
            return

        now = time.monotonic()

        elapsed = now - self.start_time

        dt = (
            now - self.previous_time
            if self.previous_time is not None
            else 0.0
        )

        self.previous_time = now

        power = voltage * current
        error = power_ref - power

        resistance = (
            voltage / current
            if abs(current) > 0.001
            else None
        )

        self.writer.writerow([
            round(elapsed, 6),
            round(dt, 6),
            mode,
            voltage_ref,
            current_ref,
            power_ref,
            voltage,
            current,
            round(power, 4),
            round(error, 4),
            round(resistance, 4)
            if resistance is not None else "",
            regulation_mode
        ])

        self.file.flush()

    def stop(self):

        if self.file is not None:
            self.file.close()

            print(
                f"[LOGGER]: Saved -> {self.file_path}"
            )

        self.file = None
        self.writer = None
        self.active = False
