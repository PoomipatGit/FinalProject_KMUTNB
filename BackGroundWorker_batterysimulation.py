import threading
import time

from BatteryModel import BatteryModel

class BatterySimulationWorker:
    def __init__(self, shared_data: dict):

        # Shared data (GUI / Gateway)
        self.shared_data = shared_data

        # Battery Model
        self.battery_model = BatteryModel()

        # Worker control
        self.is_running = False
        self.thread = None
        self.stop_event = threading.Event()

        # CAN communication
        self.can_driver = None

        # Time control
        self.update_interval = 0.1
        self.previous_time = None