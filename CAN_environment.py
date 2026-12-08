
import subprocess
import platform
import shutil


class CANEnvironment:

    def __init__(self, mode, bitrate=125000):

        self.mode = mode
        self.bitrate = bitrate
        self.dump_process = None
        self.managed_channels = []

        if mode == "DEV":
            self.channels = []

        elif mode == "HARDWARE_SIM":
            self.channels = ["can0", "can1"]

        elif mode == "REAL":
            self.channels = ["can0"]

        else:
            raise ValueError(f"Invalid CAN mode: {mode}")

    def run_command(self, command):

        print("[CAN ENV]:", " ".join(command))

        subprocess.run(
            command,
            check=True
        )

    def setup(self):

        if self.mode == "DEV":
            print("[CAN ENV]: Virtual mode - no hardware setup")
            return

        if platform.system() != "Linux":
            raise RuntimeError(
                "Physical CAN requires Linux"
            )

        try:
            for channel in self.channels:

                self.run_command([
                    "sudo", "-n", "ip", "link",
                    "set", channel, "down"
                ])

                self.managed_channels.append(channel)

                self.run_command([
                    "sudo", "-n", "ip", "link",
                    "set", channel, "type", "can",
                    "bitrate", str(self.bitrate)
                ])

                self.run_command([
                    "sudo", "-n", "ip", "link",
                    "set", channel, "up"
                ])

                print(f"[CAN ENV]: {channel} is UP")

        except Exception:
            self.shutdown()
            raise

    def start_dump(self):

        if self.mode == "DEV":
            return

        if not shutil.which("xterm"):
            print("[CAN DUMP]: xterm not installed")
            return

        if not shutil.which("candump"):
            print("[CAN DUMP]: candump not installed")
            return

        if self.dump_process is not None:
            if self.dump_process.poll() is None:
                return

        self.dump_process = subprocess.Popen([
            "xterm",
            "-T", f"CAN Monitor - {self.mode}",
            "-e", "candump", "-tz",
            *self.channels
        ])

        print("[CAN DUMP]: Monitor started")

    def stop_dump(self):

        if self.dump_process is not None:

            if self.dump_process.poll() is None:
                self.dump_process.terminate()

                try:
                    self.dump_process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.dump_process.kill()
                    self.dump_process.wait()

            self.dump_process = None

    def shutdown(self):

        self.stop_dump()

        for channel in self.managed_channels.copy():

            try:
                self.run_command([
                    "sudo", "-n", "ip", "link",
                    "set", channel, "down"
                ])

                self.managed_channels.remove(channel)

                print(f"[CAN ENV]: {channel} is DOWN")

            except subprocess.CalledProcessError as e:
                print(f"[CAN ENV ERROR]: {e}")

