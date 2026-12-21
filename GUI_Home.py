import tkinter as tk
from tkinter import ttk
import pandas as pd
import queue
import threading
import time

# Import all page classes
from homePage import homePage
from batterytest import BatteryTestpage
from Canconfig import Canconfigpage
from warningmessagePage import WarningmessagePage
from canlogPage import CanlogPage
from batterysimulationPage import Batterysimulationpage
from canMessageSetup import canMessageSetup
from canSequencePage import canSequencePage
from canMessageCommand import canMessageCommand
from OperationPage import OperationPage

from BackGroundWorker_main import ConstantTelemetryWorker


class bidirectional_DC_supply_app(tk.Tk):
	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self.title("Power Supply Control System")
		self.geometry("950x570")

		# --- 1. Thread-Safe Communication Queues ---
		self.command_queue = queue.Queue()   # GUI -> Worker
		self.can_log_queue = queue.Queue()   # Worker -> GUI

		# --- 2. Global Shared Data Dictionary ---
		self.shared_data = {
			"system_stage": "Standby",
			"operation_direction": "Source",
			"active_category": "Fixed",
			"mode": "Fixed",
			"control_sub_mode": "CV",
			"active_regulation_mode": "Standby",
			"Operation_page": "HomePage",
			"is_running": False,
			"set_voltage": 0.0,
			"set_current": 0.0,
			"set_power": 0.0,
			"active_sequence_path": "",
			"battery_model_file_path": "",
			"battery_sim_sequence_path": "",
			"battery_model": {},
			"can_status": "Disconnected",
			"error_log": [],
		}
		self.shared_commands_df = pd.DataFrame()

		# --- 2. Navigation History Tracking ---
		self.page_history = []       # Stack storing visited page references
		self.current_page = None     # Reference to the active page on screen

		# --- 3. Master Page Container Frame ---
		container = tk.Frame(self)
		container.pack(side="top", fill="both", expand=True)
		container.grid_rowconfigure(0, weight=1)
		container.grid_columnconfigure(0, weight=1)

		# --- 4. Instantiate & Stack All Pages ---
		self.frames = {}
		pages = (
			homePage,
			OperationPage,
			BatteryTestpage,
			Batterysimulationpage,
			WarningmessagePage,
			CanlogPage,
			Canconfigpage,
			canMessageSetup,
			canSequencePage,
			canMessageCommand,
		
		)

		for F in pages:
			frame = F(parent=container, controller=self)
			self.frames[F] = frame
			frame.grid(row=0, column=0, sticky="nsew")

		# Load initial landing page without recording it in history
		self.show_frame(homePage, record_history=False)

		# 2. Launch Background Worker
		# Launch Background Worker with Queues
		self.worker = ConstantTelemetryWorker(
			shared_data=self.shared_data,
			data_queue=self.can_log_queue,
		)
		self.worker.command_queue = self.command_queue
		self.worker.start()
		

		# 3. Clean Shutdown Hook
		self.protocol("WM_DELETE_WINDOW", self.on_close)

	# -------------------------------------------------------------------------
	# Navigation & Page Tracking Methods
	# -------------------------------------------------------------------------

	def show_frame(self, cont, record_history=True):
		"""
		Raises the target frame to the front and pushes the previous 
		page onto the history stack.
		"""
		# Resolve string names (e.g. "sourcePage") to actual class references
		if isinstance(cont, str):
			for page_class in self.frames:
				if page_class.__name__ == cont:
					cont = page_class
					break

		if cont not in self.frames:
			print(f"[NAV ERROR]: Frame '{cont}' not found in registered pages.")
			return

		# Record the current page to history before switching
		if record_history and self.current_page is not None and self.current_page != cont:
			self.page_history.append(self.current_page)

		# 1. Resolve and store the active pointer
		self.current_page = cont
		target_frame = self.frames[cont]

		# 2. Raise the frame to the front
		target_frame.tkraise()

		# 3. Trigger immediate sync if the page supports it (e.g., Batterysimulationpage)
		if hasattr(target_frame, "sync_from_shared_data"):
			target_frame.sync_from_shared_data()

		# Track which operational page is currently active
		op_page_map = {
			OperationPage: "OperationPage",
			BatteryTestpage: "BatteryTestpage",
			Batterysimulationpage: "Batterysimulationpage",
		}
		if cont in op_page_map:
			self.shared_data["Operation_page"] = op_page_map[cont]

		# Track which operational page is currently active
		op_page_map = {
			OperationPage: "OperationPage",
			BatteryTestpage: "BatteryTestpage",
			Batterysimulationpage: "Batterysimulationpage",
		}
		if cont in op_page_map:
			self.shared_data["Operation_page"] = op_page_map[cont]

	def go_back(self):
		"""Pops the most recent page from history and raises it."""
		if self.page_history:
			prev_page = self.page_history.pop()
			# Navigate back without pushing to the stack again
			self.show_frame(prev_page, record_history=False)
			print(f"[NAV INFO]: Returned to -> {prev_page.__name__}")
		else:
			print("[NAV INFO]: History stack is empty. Already at initial page.")

	def update_shared_commands(self, df: pd.DataFrame):
		"""Stores global commands and distributes them across registered pages."""
		self.shared_commands_df = df
		
		# 1. Update Sequence Page dropdown if active
		seq_page = self.frames.get(canSequencePage)
		if seq_page and hasattr(seq_page, "update_command_dataframe"):
			seq_page.update_command_dataframe(self.shared_commands_df)

		# 2. Update any other consuming pages (e.g., batterySimulationPage, loadPage, etc.)
		for page_class in (Batterysimulationpage, OperationPage):
					page = self.frames.get(page_class)
					if page and hasattr(page, "receive_commands_dataframe"):
						page.receive_commands_dataframe(self.shared_commands_df)

		print(self.shared_commands_df)

	def get_registered_commands(self) -> pd.DataFrame:
		"""Pulls directly from canMessageCommand on demand."""
		cmd_page = self.frames.get(canMessageCommand)
		if cmd_page and hasattr(cmd_page, "get_dataframe"):
			return cmd_page.get_dataframe()
		return self.shared_commands_df

	def on_close(self):
		if hasattr(self, "worker"):
			self.worker.stop()
		self.destroy()
if __name__ == "__main__":
	app = bidirectional_DC_supply_app()
	app.mainloop()