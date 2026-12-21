import queue
from statistics import mode
import threading
import time
import json 
import importlib.util
import os
import pandas as pd
import math
import can
import re
from CAN_simulator import CANSimulator 
from CAN_environment import CANEnvironment
from PowerController import PowerController
from PerformanceLogger import PerformanceLogger

# ============================================================
# CAN ENVIRONMENT CONFIGURATION
# ============================================================

# Available modes:
# "DEV"          : Software development using virtual CAN
# "HARDWARE_SIM" : CAN0 controller <--> CAN1 simulator
# "REAL"         : CAN0 controller <--> Real NIUERA module

CAN_MODE = "DEV"

CAN_BITRATE = 125000

# ------------------------------------------------------------
# Environment selection
# ------------------------------------------------------------

if CAN_MODE == "DEV":

	CAN_INTERFACE = "virtual"
	CAN_CHANNEL = "test"

	SIMULATOR_ENABLED = True
	SIMULATOR_CHANNEL = "test"

elif CAN_MODE == "HARDWARE_SIM":

	CAN_INTERFACE = "socketcan"
	CAN_CHANNEL = "can0"

	SIMULATOR_ENABLED = True
	SIMULATOR_CHANNEL = "can1"

elif CAN_MODE == "REAL":

	CAN_INTERFACE = "socketcan"
	CAN_CHANNEL = "can0"

	SIMULATOR_ENABLED = False
	SIMULATOR_CHANNEL = None

else:
	raise ValueError(f"Invalid CAN_MODE: {CAN_MODE}")

# ------------------------------------------------------------
# Configuration summary
# ------------------------------------------------------------

print("=" * 50)
print(f"[CAN CONFIG] Mode      : {CAN_MODE}")
print(f"[CAN CONFIG] Interface : {CAN_INTERFACE}")
print(f"[CAN CONFIG] Channel   : {CAN_CHANNEL}")
print(f"[CAN CONFIG] Bitrate   : {CAN_BITRATE}")
print(f"[CAN CONFIG] Simulator : {SIMULATOR_ENABLED}")
print(f"[CAN CONFIG] Sim CH    : {SIMULATOR_CHANNEL}")

if CAN_MODE == "REAL":
	print("[WARNING] REAL HARDWARE CONTROL ENABLED")

print("=" * 50)


def load_driver_class(driver_path: str):
	"""Dynamically loads CanbusProtocol from any selected driver .py file."""
	base_dir = os.path.dirname(os.path.abspath(__file__))
	full_path = driver_path if os.path.isabs(driver_path) else os.path.join(base_dir, driver_path)

	spec = importlib.util.spec_from_file_location("active_can_driver", full_path)
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module.CanbusProtocol

VALUE_CONFIG = {
				"DCV": {
					"package_key": "target_voltage",
				},
				"DCV_lim": {
					"package_key": lambda pkg:
						pkg["limits"]["pos_voltage_limit"],
				},
				"DCA": {
					"package_key": "target_current",
				},

				"DCA_lim": {
					"package_key": lambda pkg:
						pkg["limits"]["pos_current_limit"],
				},
			}

class ConstantTelemetryWorker:

	def __init__(self, shared_data: dict, data_queue: queue.Queue = None):
		self.shared_data = shared_data
		self.data_queue = data_queue
		self.is_running = False
		self.thread = None
		self._last_printed_signature = None
		self.background_warning = []
		self.shared_data["background_warning"] = self.background_warning
		self.can_driver = None
		self._fixed_signature = None
		self._fixed_cont_df = None
		self._fixed_end_df = None
		self._fixed_active = False
		self._fixed_active_mode = None
		self._last_fixed_read = 0.0
		self._fixed_read_interval = 0.1
		self._cc_enter_ratio = 0.98
		self._cc_exit_ratio = 0.95
		# Power regulation controller
		self.power_controller = PowerController()
		self.performance_logger = PerformanceLogger()
		self._cp_signature = None
		self._cp_voltage_cmd = None
		self._cp_current_cmd = None
		self._cp_last_update = None
		self._cp_last_feedback = None
		self.can_simulator = None 
		self._cp_update_df = None
		self.can_environment = CANEnvironment(
			mode=CAN_MODE,
			bitrate=CAN_BITRATE
		)
		
		# Safety shutdown control
		self._shutdown_requested = threading.Event()
		self._shutdown_finished = threading.Event()
		self._shutdown_success = False

		self.shared_data["shutdown_status"] = "Idle"
		self.shared_data["fault_latched"] = False
		self.shared_data["fault_reason"] = ""


	def start(self):

		if self.is_running:
			return

		if self.can_driver is not None or self.can_simulator is not None:
			print("[CAN INIT ERROR]: Existing CAN resources detected")
			return

		try:
			self.can_environment.setup()
			self.can_environment.start_dump()
			# Initialize CAN driver based on selected environment
			DriverClass = load_driver_class(
				"canbusprotocal_niuera.py"
			)

			self.can_driver = DriverClass(
				channel=CAN_CHANNEL,
				bitrate=CAN_BITRATE,
				interface=CAN_INTERFACE
			)

			print(f"[CAN INIT]: Mode = {CAN_MODE}")
			print(f"[CAN INIT]: Driver started on {CAN_CHANNEL}")

			# Start simulator ONLY in simulation environments
			if CAN_MODE in ("DEV", "HARDWARE_SIM"):

				self.can_simulator = CANSimulator(
					channel=SIMULATOR_CHANNEL,
					interface=CAN_INTERFACE
				)

				self.can_simulator.start()

				print(
					f"[SIMULATOR]: Started on "
					f"{SIMULATOR_CHANNEL}"
				)

			elif CAN_MODE == "REAL":

				self.can_simulator = None

				print("[SIMULATOR]: Disabled")
				print("[CAN]: Real hardware mode enabled")

			else:
				raise ValueError(f"Invalid CAN mode: {CAN_MODE}")

		except Exception as e:

			print(f"[CAN INIT ERROR]: {e}")

			self.is_running = False

			if self.can_simulator is not None:
				self.can_simulator.stop()
				self.can_simulator = None

			if self.can_driver is not None:
				self.can_driver.shutdown()
				self.can_driver = None
			self.can_environment.shutdown()

			return

		# Start worker only after CAN initialization succeeds
		self.is_running = True

		self.thread = threading.Thread(
			target=self._run_loop,
			daemon=True
		)

		self.thread.start()

		print("[GATEWAY]: Constant background worker started.")

	def stop(self):

		self.request_safe_shutdown()

		# Wait for the background worker
		finished = self._shutdown_finished.wait(timeout=3.0)

		if not finished:
			self.shared_data["fault_latched"] = True
			self.shared_data["fault_reason"] = "Shutdown timeout"
			self.shared_data["shutdown_status"] = "Failed"

			print("[SAFETY]: Shutdown timeout")
			print("[SAFETY]: Output status unconfirmed")

			return False

		if not self._shutdown_success:
			return False

		if self.thread is not None:
			self.thread.join(timeout=1.0)

			if self.thread.is_alive():
				return False

		if self.can_simulator is not None:
			self.can_simulator.stop()
			self.can_simulator = None

		if self.can_driver is not None:
			self.can_driver.shutdown()
			self.can_driver = None
		
		self.can_environment.shutdown()

		print("[SAFETY]: Worker stopped")

		return True

	def _run_loop(self):
		while self.is_running:
			if self._shutdown_requested.is_set():
				self.process_safe_shutdown()
				break
			try:
				t_start = time.time()

				# Package keys from GUI
				# 0. Drain any immediate one-off GUI commands (Stop, Restart, Ping, etc.)
				cmd_q = getattr(self, "command_queue", None)
				# Temporary Phase 7B test — DEV only
				if CAN_MODE == "DEV" and cmd_q is not None:
					if not getattr(self, "_protection_test_done", False):

						if self.shared_data.get("system_stage") == "Standby":

							self._protection_test_done = True

							cmd_q.put({
								"action": "APPLY_PROTECTION",
								"config": {
									"anti_islanding": True
								}
							})
				if cmd_q is not None:
					while not cmd_q.empty():
						try:
							cmd = cmd_q.get_nowait()
							action = cmd.get("action")

							if action in ("LOAD_DRIVER", "REINIT_CAN", "DISCONNECT_CAN"):
								feedback = (
									f"{action} blocked. "
									f"Environment locked to {CAN_MODE}"
								)

								print(f"[CAN CONFIG]: {feedback}")

								self.shared_data["can_config_feedback"] = feedback
							elif action == "DISCONNECT_CAN":
								if hasattr(self, "can_driver") and self.can_driver:
									self.can_driver.shutdown()
								self.shared_data["can_status"] = "Disconnected"
								self.shared_data["can_config_feedback"] = f"Disconnected {cmd.get('interface', '')}"

							elif action == "CAN_PING":
								# Send read/ping frame via self.can_driver
								self.shared_data["can_config_feedback"] = f"Ping sent to {cmd.get('target_id')}"

							elif action == "CAN_CUSTOM_FRAME":
								# Send raw frame using cmd["arbitration_id"], cmd["data"], cmd["is_extended"]
								self.shared_data["can_config_feedback"] = f"Sent frame ID 0x{cmd['arbitration_id']:X}"

							elif action == "EMERGENCY_STOP":
								self.shared_data["is_running"] = False
								self.shared_data["system_stage"] = "Standby"

							elif action == "APPLY_PROTECTION":
								cfg = cmd.get("config") or self.shared_data.get("protection_settings", {})
								self.apply_protection_settings(cfg)

							cmd_q.task_done()
						except queue.Empty:
							break

				# 1. Package keys from GUI
				current_package = {
					"operation_direction": self.shared_data.get("operation_direction"),
					"mode": self.shared_data.get("mode"),
					"Operation_page": self.shared_data.get("Operation_page"),
					"control_sub_mode": self.shared_data.get("control_sub_mode"),
					"system_stage": self.shared_data.get("system_stage"),
					"is_running": self.shared_data.get("is_running"),
					"active_sequence_csv": self.shared_data.get("active_sequence_csv"),
					"sequence_file_exists": self.shared_data.get("sequence_file_exists"),
					"battery_model_file_path": self.shared_data.get("battery_model_file_path"),
					"battery_model_exists": self.shared_data.get("battery_model_exists"),
					"target_voltage": self.shared_data.get("target_voltage"),
					"target_current": self.shared_data.get("target_current"),
					"target_power": self.shared_data.get("target_power"),
					"step_min": self.shared_data.get("step_min"),
					"step_max": self.shared_data.get("step_max"),
					"step_size": self.shared_data.get("step_size"),
					"step_time_sec": self.shared_data.get("step_time_sec"),
					"sim_voltage": self.shared_data.get("sim_voltage"),
					"sim_current": self.shared_data.get("sim_current"),
					"limits": self.shared_data.get("limits"),
					"battery_test_profile": self.shared_data.get("battery_test_profile"),
					"sim_limits": self.shared_data.get("sim_limits"),
					"target_reactive_power": self.shared_data.get("target_reactive_power"),
					"ac_target_voltage": self.shared_data.get("ac_target_voltage"),
					"ac_target_frequency": self.shared_data.get("ac_target_frequency"),
					"step_total_time_sec": self.shared_data.get("step_total_time_sec"),
					"step_v_cap": self.shared_data.get("step_v_cap"),
				}
				# Only keep values that are present (not None)
				filtered_package = {
					k: v for k, v in current_package.items() if v is not None
				}

				# Print only when incoming package changes
				current_signature = str(filtered_package)
				if current_signature != self._last_printed_signature:
					print(
						"\n================= [WORKER RECEIVED PACKAGE] ================="
					)
					print(json.dumps(filtered_package, indent=4))
					print(
						"==============================================================\n"
					)
					self._last_printed_signature = current_signature

				# Fast loop telemetry updates
				
				"""
				self.shared_data["dc_voltage"] = 48.05
				self.shared_data["dc_current"] = 5.21
				self.shared_data["dc_power"] = round(48.05 * 5.21, 2)
				self.shared_data["can_status"] = "Connected"
				"""
				selected_mode = filtered_package.get("control_sub_mode")
				stage = filtered_package.get("system_stage")

				fixed_source_selected = (
					filtered_package.get("Operation_page") == "OperationPage"
					and filtered_package.get("mode") == "Fixed"
					and filtered_package.get("operation_direction") == "Source"
					and selected_mode in ("CV", "CC", "CP")
				)

				# Detect a change of control mode
				mode_changed = (
					self._fixed_active
					and selected_mode != self._fixed_active_mode
				)

				# Stop output when leaving the active operation
				if self._fixed_active and (
					stage != "Run"
					or not fixed_source_selected
					or mode_changed
				):

					# Require a new Run request before restarting
					self.shared_data["system_stage"] = "Standby"
					self.shared_data["is_running"] = False

					self.stop_fixed_mode()

					# Prevent dispatching the old Run package
					filtered_package["system_stage"] = "Standby"
					filtered_package["is_running"] = False

				# Dispatch operation
				if (
					filtered_package.get("Operation_page") == "OperationPage"
					and not self.shared_data.get("fault_latched", False)
				):
					self.operation_mode(filtered_package)

				#print(f"Running {t_start:.2f} seconds, Current Telemetry: Voltage={self.shared_data['dc_voltage']}, Current={self.shared_data['dc_current']}, Power={self.shared_data['dc_power']}")
				dt = time.time() - t_start
				sleep_time = 0.01 - dt
				time.sleep(sleep_time if sleep_time > 0 else 0.001)


			except Exception as e:
				print(f"[WORKER ERROR]: {e}")
				time.sleep(0.1)

	def operation_mode(self, filtered_package: dict):
		key = (
			filtered_package.get("mode"),
			filtered_package.get("operation_direction"),
			filtered_package.get("control_sub_mode"),
		)
		dispatch_table = {
			("Fixed", "Source", "CV"): self._handle_fixed_source_cv,
			("Fixed", "Source", "CC"): self._handle_fixed_source_cc,
			("Fixed", "Source", "CP"): self._handle_fixed_source_cp,
			#("Fixed", "Sink (On-Grid)", "CV"): self._handle_fixed_sink_ongrid_cv,
		}

		handler = dispatch_table.get(key)
		if handler:
			handler(filtered_package)
		else:
			print(f"[WARNING]: Unsupported operation combination -> {key}")

	def _handle_fixed_source_cv(self, pkg: dict):
		self._handle_fixed_source(pkg, "CV")


	def _handle_fixed_source_cc(self, pkg: dict):
		self._handle_fixed_source(pkg, "CC")

	def _handle_fixed_source(self, pkg: dict, mode: str):
		# Implement logic for Fixed CV Source
		#check all active field if i have all required field or not
		#check file first if the sequence file is correct or not, if not reassign the correct one
		#call df_filler_fixed
			#take sequence file, extract to df, fill the blank with value, translate the default command
				#run_duration value = time to repeat the comman above (cut off at run_duration above)
				#total_run_duration = total time to run the ahole command file above (if not found then loop forever) shut down after done
				#fill in the blank with the HEX value in the target_voltage,target_current,target_power
			#run will be control with background logic

		#call
			#actual can command
		limits = pkg.get("limits") or {}

		if mode == "CV":

			voltage_ref = pkg.get("target_voltage")
			current_ref = limits.get("pos_current_limit")

			voltage_type = "DCV"
			current_type = "DCA_lim"

		elif mode == "CC":

			voltage_ref = limits.get("pos_voltage_limit")
			current_ref = pkg.get("target_current")

			voltage_type = "DCV_lim"
			current_type = "DCA"

		elif mode == "CP":

			voltage_ref = pkg.get("target_voltage")
			current_ref = pkg.get("target_current")

			voltage_type = "DCV"
			current_type = "DCA"

		else:
			raise ValueError(f"Unsupported Fixed Source mode: {mode}")

		base_dir = os.path.dirname(os.path.abspath(__file__))

		expected_file = f"Fixed_src_{mode}.csv"

		expected_path = os.path.join(
			base_dir, "Required", expected_file
		)

		seq_path = pkg.get("active_sequence_csv", "")
		if os.path.basename(str(seq_path)) != expected_file:
			warn_msg = f"Expected '{expected_file}', got '{os.path.basename(str(seq_path))}'. Reassigning to '{expected_file}'."
			print(f"[WARNING]: {warn_msg}")
			self.background_warning.append(warn_msg)
			seq_path = expected_path
			pkg["active_sequence_csv"] = seq_path
			self.shared_data["active_sequence_csv"] = seq_path
		

		if not os.path.exists(seq_path):
			warn_msg = f"Sequence file '{seq_path}' does not exist!"
			print(f"[WARNING]: {warn_msg}")
			self.background_warning.append(warn_msg)
			return
		signature = (
			seq_path,
			voltage_ref,
			current_ref,
			pkg.get("system_stage")
		)


		if signature == self._fixed_signature:
			self.fixed_continuous_reader()
			return

		# Read original CSV
		df_seq = pd.read_csv(seq_path)

		if mode == "CP" and not self._fixed_active:

			self._cp_update_df = df_seq[
				(df_seq["Execution"] == "Init")
				& (
					df_seq["Value"].astype(str).str.strip()
					.isin(["DCV", "DCA"])
				)
			].copy()

			values = (
				self._cp_update_df["Value"]
				.astype(str).str.strip()
			)

			if len(values) != 2 or set(values) != {"DCV", "DCA"}:
				raise ValueError("Invalid CP update templates")
		print("\n========== ORIGINAL DATAFRAME ==========")
		print(df_seq.to_string(index=False))

		# Fill DataFrame
		try:
			df_filled = self.df_filler_fixed(df_seq, pkg)
			df_init = df_filled[
				df_filled["Execution"] == "Init"
			].copy()

			df_cont = df_filled[
				df_filled["Execution"] == "Continuous"
			].copy()

			df_end = df_filled[
				df_filled["Execution"] == "End"
			].copy()
			print("\n===== INIT =====")
			print(df_init.to_string(index=False))

			print("\n===== CONTINUOUS =====")
			print(df_cont.to_string(index=False))

			print("\n===== END =====")
			print(df_end.to_string(index=False))
			df_init = df_filled[
				df_filled["Execution"] == "Init"
			].copy()

			df_cont = df_filled[
				df_filled["Execution"] == "Continuous"
			].copy()

			df_end = df_filled[
				df_filled["Execution"] == "End"
			].copy()
			print("\n===== INIT =====")
			print(df_init.to_string(index=False))

			print("\n===== CONTINUOUS =====")
			print(df_cont.to_string(index=False))

			print("\n===== END =====")
			print(df_end.to_string(index=False))
		except (ValueError, TypeError, KeyError, OverflowError) as e:
			warn_msg = f"Sequence preparation failed: {e}"
			print(f"[WARNING]: {warn_msg}")
			self.background_warning.append(warn_msg)
			return

		print("\n========== FILLED DATAFRAME ==========")
		print(df_filled.to_string(index=False))

		# Check system stage before sending
		print("Stage:", pkg.get("system_stage"))
		print("Driver:", self.can_driver)
		if pkg.get("system_stage") != "Run":
			self._fixed_signature = signature
			print("[CAN]: Output disabled - Monitoring only")
			return

		# Check CAN connection
		if self.can_driver is None:
			print("[CAN]: Driver not initialized")
			return
		print("Starting CAN transmission")
		# Send CAN commands
		# First startup
		if not self._fixed_active:

			print(f"[FIXED {mode}]: Starting output")

			self._fixed_end_df = df_end.copy()

			try:
				df_response = self.send_fixed_dataframe(df_init)
			except Exception:
				self.shared_data["system_stage"] = "Standby"
				self.shared_data["is_running"] = False
				self.safe_power_off()
				raise

			self._fixed_active = True
			self._fixed_active_mode = mode

		# Update setpoints while running
		# Update setpoints while running
		else:

			if self._fixed_signature is None:
				raise RuntimeError("Missing active signature")

			old_path, old_voltage, old_current, _ = (
				self._fixed_signature
			)

			if old_path != seq_path:
				raise RuntimeError(
					"Stop output before changing sequence"
				)

			changed_values = []

			if voltage_ref != old_voltage:
				changed_values.append(voltage_type)

			if current_ref != old_current:
				changed_values.append(current_type)

			if not changed_values:
				self.fixed_continuous_reader()
				return

			df_update = df_init[
				df_init["Value"].astype(str).str.strip()
				.isin(changed_values)
			].copy()

			# Verify command completeness
			update_values = (
				df_update["Value"].astype(str).str.strip()
			)

			if (
				set(update_values) != set(changed_values)
				or len(update_values) != len(changed_values)
			):
				raise ValueError(
					"Missing or duplicate live update command"
				)

			# Validate ALL commands before transmission
			for index, row in df_update.iterrows():

				if str(row["TxRx"]).strip().upper() != "TX":
					raise ValueError(
						f"Invalid live update direction at row {index}"
					)

				self.can_driver.validate_live_update(
					can_id=row["Identifier"],
					payload=row["CAN Data"],
					value_type=str(row["Value"]).strip()
				)

			# Send only AFTER all commands are validated
			print(f"[FIXED {mode}]: Updating {changed_values}")

			df_response = self.send_fixed_dataframe(df_update)

		# Update state after successful transmission
		self._fixed_cont_df = df_cont.copy()
		self._last_fixed_read = 0.0
		self._fixed_signature = signature

		print("Transmission completed")
		print("\n========== RESPONSE DATAFRAME ==========")
		print(df_response.to_string(index=False))
			
	def detect_fixed_regulation(self, feedback_valid=False):

		data = self.shared_data

		previous_mode = data.get(
			"active_regulation_mode", "Standby"
		)

		voltage_ref = None
		current_ref = None

		# Retrieve previously applied references
		if self._fixed_signature is not None:

			_, voltage_ref, current_ref, _ = (
				self._fixed_signature
			)

		new_mode = self.power_controller.detect_regulation(

			voltage=data.get("dc_voltage"),

			current=data.get("dc_current"),

			voltage_ref=voltage_ref,

			current_ref=current_ref,

			running=(
				data.get("system_stage") == "Run"
				and self._fixed_active
			),

			feedback_valid=feedback_valid
		)

		data["active_regulation_mode"] = new_mode

		if previous_mode != new_mode:

			print(
				f"[REGULATION]: "
				f"{previous_mode} -> {new_mode}"
			)


	def send_fixed_dataframe(self, df: pd.DataFrame,timeout=0.1,require_run=True) -> pd.DataFrame:

		if self.can_driver is None:
			raise RuntimeError("CAN driver not initialized")

		result_log = []

		# Filter TX commands
		tx_df = df[
			df["TxRx"].astype(str).str.strip().str.upper() == "TX"
		]

		if tx_df.empty:
			raise ValueError("No TX commands found")

		# Validate all commands before transmission
		for index, row in tx_df.iterrows():
			try:
				self.can_driver.validate_raw_command(
					can_id=row["Identifier"],
					payload=row["CAN Data"]
				)
			except ValueError as exc:
				raise ValueError(
					f"Invalid command at row {index}: {exc}"
				) from exc

		# Send commands
		for index, row in tx_df.iterrows():

			if require_run and self.shared_data.get("system_stage") != "Run":
				raise RuntimeError("Operation cancelled")

			name = row["Name"]
			identifier = row["Identifier"]
			can_data = row["CAN Data"]

			# Call function from canbusprotocal_niuera.py
			result = self.can_driver.execute_raw_command(
				can_id=identifier,
				payload=can_data,
				timeout=timeout
			)

			if not result["success"]:
				raise RuntimeError(
					f"{name}: {result['error']}"
				)

			res_id_hex = result["rx_id"]
			res_data_hex = result["rx_data"]
			decoded_data = result["decoded"]
			if decoded_data:
				self.shared_data.update(decoded_data)

			result_log.append({
				"Name": name,
				"Identifier": identifier,
				"CAN Data": can_data,
				"Response ID": res_id_hex,
				"Response Data": res_data_hex,
				"Status": "SUCCESS"
			})
		
			

		return pd.DataFrame(result_log)


	def _handle_fixed_source_cp(self, pkg: dict):

		######################################ห้มลืมมมมมมมม
		if CAN_MODE != "DEV":
			raise RuntimeError("CP is currently DEV only")

		# Only start output in Run stage
		if pkg.get("system_stage") != "Run":
			self.fixed_continuous_reader()
			return

		limits = pkg.get("limits") or {}

		# Retrieve user configuration
		try:
			power_ref = float(pkg.get("target_power"))
			initial_voltage = float(pkg.get("target_voltage"))

			voltage_limit = float(
				limits.get("pos_voltage_limit")
			)

			current_limit = float(
				limits.get("pos_current_limit")
			)

			power_limit = float(
				limits.get("pos_power_limit")
			)

			values = (
				power_ref,
				initial_voltage,
				voltage_limit,
				current_limit,
				power_limit
			)

			if not all(
				math.isfinite(x) and x > 0
				for x in values
			):
				raise ValueError("Invalid CP parameters")

			if power_ref > power_limit:
				raise ValueError("Target exceeds power limit")

			if initial_voltage > voltage_limit:
				raise ValueError("Initial voltage exceeds limit")

			# Calculate initial current
			voltage_cmd = initial_voltage
			current_cmd = power_ref / voltage_cmd

			if current_cmd > current_limit:
				raise ValueError("Initial current exceeds limit")

		except (ValueError, TypeError, OverflowError) as e:

			self.shared_data["system_stage"] = "Standby"
			self.shared_data["is_running"] = False

			if self._fixed_active:
				self.stop_fixed_mode()

			print(f"[CP CONFIG ERROR]: {e}")
			return

		# Signature represents user configuration,
		# not continuously changing CAN setpoints
		cp_signature = (
			power_ref,
			initial_voltage,
			voltage_limit,
			current_limit,
			power_limit
		)

		# CP already running
		if self._fixed_active:

			if self._fixed_active_mode != "CP":
				raise RuntimeError("Another mode is active")

			# Configuration changes require restart for now
			if cp_signature != self._cp_signature:

				self.shared_data["system_stage"] = "Standby"
				self.shared_data["is_running"] = False

				self.stop_fixed_mode()

				print("[CP]: Configuration changed. Restart required.")
				return

			self.fixed_continuous_reader()

			# Continuous CP regulation will be added here

			return

		# Prepare temporary package for CAN commands
		cp_pkg = pkg.copy()

		cp_pkg["target_voltage"] = voltage_cmd
		cp_pkg["target_current"] = current_cmd

		print("\n===== CP INITIALIZATION =====")
		print(f"Target power    : {power_ref:.2f} W")
		print(f"Voltage command : {voltage_cmd:.3f} V")
		print(f"Current command : {current_cmd:.3f} A")

		# Reuse existing CSV startup mechanism
		self._handle_fixed_source(cp_pkg, "CP")

		# Store state only after successful startup
		if self._fixed_active and self._fixed_active_mode == "CP":

			self._cp_signature = cp_signature

			self._cp_voltage_cmd = voltage_cmd
			self._cp_current_cmd = current_cmd

			self._cp_last_update = time.monotonic()
			self._cp_last_feedback = None

			print("[CP]: Initialization successful")
			self.performance_logger.start(mode="CP")

		else:
			self.shared_data["system_stage"] = "Standby"
			self.shared_data["is_running"] = False

	def update_cp_regulation(self):

		if not self._fixed_active:
			return

		if self._fixed_active_mode != "CP":
			return

		if self.shared_data.get("system_stage") != "Run":
			return

		if self._cp_signature is None:
			raise RuntimeError("Missing CP configuration")

		if self._cp_last_feedback is None:
			return

		# Retrieve user configuration
		(
			power_ref,
			initial_voltage,
			voltage_limit,
			current_limit,
			power_limit
		) = self._cp_signature

		# Retrieve measured feedback
		voltage = self.shared_data.get("dc_voltage")
		current = self.shared_data.get("dc_current")

		# Calculate elapsed control time
		now = time.monotonic()

		dt = now - self._cp_last_update

		if dt <= 0:
			return

		# Limit dt to prevent excessive changes
		dt = min(dt, 0.2)

		# Calculate new voltage and current commands
		result = self.power_controller.calculate_cp_dual_setpoints(
			power_ref=power_ref,
			voltage=voltage,
			current=current,
			voltage_limit=voltage_limit,
			current_limit=current_limit,
			previous_voltage=self._cp_voltage_cmd,
			previous_current=self._cp_current_cmd,
			dt=dt,
			feedback_valid=True
		)

		if result is None:
			return

		voltage_cmd, current_cmd = result

		# Send calculated commands
		self.send_cp_setpoints(
			voltage_cmd,
			current_cmd
		)

		self._cp_last_update = now

	def send_cp_setpoints(self, voltage_cmd, current_cmd):

		if self._cp_update_df is None:
			raise RuntimeError("Missing CP command templates")

		if self._cp_signature is None:
			raise RuntimeError("Missing CP configuration")

		_, _, voltage_limit, current_limit, power_limit = (
			self._cp_signature
		)

		# Match CAN command resolution
		voltage_cmd = round(voltage_cmd, 3)
		current_cmd = round(current_cmd, 3)

		# Validate calculated commands
		if not (
			math.isfinite(voltage_cmd)
			and math.isfinite(current_cmd)
			and 0 < voltage_cmd <= voltage_limit
			and 0 < current_cmd <= current_limit
			and voltage_cmd * current_cmd <= power_limit
		):
			raise ValueError("Invalid calculated CP setpoints")

		old_voltage = self._cp_voltage_cmd
		old_current = self._cp_current_cmd

		# Identify changed commands
		changes = []

		if voltage_cmd != old_voltage:
			changes.append(
				("DCV", old_voltage, voltage_cmd)
			)

		if current_cmd != old_current:
			changes.append(
				("DCA", old_current, current_cmd)
			)

		if not changes:
			return

		# Decreasing commands first, increasing commands last
		changes.sort(
			key=lambda item: item[2] > item[1]
		)

		# Prepare temporary package
		cp_pkg = {
			"target_voltage": voltage_cmd,
			"target_current": current_cmd
		}

		df_filled = self.df_filler_fixed(
			self._cp_update_df,
			cp_pkg
		)

		commands = []

		# Validate all commands before sending any
		for value_type, old_value, new_value in changes:

			df_command = df_filled[
				df_filled["Value"]
				.astype(str).str.strip() == value_type
			].copy()

			if len(df_command) != 1:
				raise ValueError(
					f"Invalid CP command: {value_type}"
				)

			row = df_command.iloc[0]

			if str(row["TxRx"]).strip().upper() != "TX":
				raise ValueError("Invalid CP command direction")

			self.can_driver.validate_live_update(
				can_id=row["Identifier"],
				payload=row["CAN Data"],
				value_type=value_type
			)

			commands.append(
				(value_type, new_value, df_command)
			)

		# Send in coordinated order
		for value_type, new_value, df_command in commands:

			self.send_fixed_dataframe(df_command)

			# Update state only after acknowledgment
			if value_type == "DCV":
				self._cp_voltage_cmd = new_value

			elif value_type == "DCA":
				self._cp_current_cmd = new_value

		# Synchronize applied references
		seq_path, _, _, stage = self._fixed_signature

		self._fixed_signature = (
			seq_path,
			self._cp_voltage_cmd,
			self._cp_current_cmd,
			stage
		)

		print(
			f"[CP UPDATE]: "
			f"Vcmd={self._cp_voltage_cmd:.3f} V | "
			f"Icmd={self._cp_current_cmd:.3f} A"
		)


	def df_filler_fixed(
		self,
		df: pd.DataFrame,
		pkg: dict
	) -> pd.DataFrame:

		if self.can_driver is None:
			raise RuntimeError("CAN driver not initialized")

		df = df.copy()

		for index, row in df.iterrows():

			value_type = str(row["Value"]).strip()

			if value_type == "-":
				continue

			if value_type not in VALUE_CONFIG:
				raise ValueError(
					f"Unknown Value type: {value_type}"
				)

			config = VALUE_CONFIG[value_type]
			package_key = config["package_key"]

			# Retrieve engineering value
			if callable(package_key):
				value = package_key(pkg)
			else:
				value = pkg[package_key]

			if value is None:
				raise ValueError(
					f"Missing package value: {value_type}"
				)

			# Delegate CAN payload construction to driver
			updated_can_data = self.can_driver.fill_command_payload(
				can_data=row["CAN Data"],
				value_type=value_type,
				value=value
			)

			df.at[index, "CAN Data"] = updated_can_data

		return df
	
	
	def read_readcommand_file(self, file_path: str) -> pd.DataFrame:
		"""Reads a CSV command file and returns a read command DataFrame."""
		pass

	def automaic_reader(self, file_path: str) -> pd.DataFrame:
		"""from read command dataframe, send and take reply"""
		pass

	def fixed_continuous_reader(self):

		stage = self.shared_data.get("system_stage")

		if stage not in ("Run", "Standby"):
			return

		if self.can_driver is None:
			return

		if self._fixed_cont_df is None:
			return

		if self._fixed_cont_df.empty:
			return

		# Prevent SET commands from being sent by the monitor
		df_read = self._fixed_cont_df[
			self._fixed_cont_df["Action"]
			.astype(str).str.strip().str.upper() == "READ"
		]

		if df_read.empty:
			return

		# Validate monitoring commands through driver
		for _, row in df_read.iterrows():

			self.can_driver.validate_read_command(
				can_id=row["Identifier"],
				payload=row["CAN Data"]
			)

		now = time.monotonic()

		# Slower monitoring during Standby
		interval = (
			self._fixed_read_interval
			if stage == "Run"
			else 0.5
		)

		if now - self._last_fixed_read < interval:
			return

		self._last_fixed_read = now

		try:

			df_response = self.send_fixed_dataframe(
				df_read,
				require_run=False
			)

			# Check for a successful DC feedback response
			feedback_valid = any(
				row.get("Status") == "SUCCESS"
				and str(
					row.get("CAN Data", "")
				).replace(" ", "").upper().startswith("1000000F")
				for _, row in df_response.iterrows()
			)

			self.detect_fixed_regulation(
				feedback_valid=feedback_valid
			)
			# Constant Power feedback control
			if (
				self._fixed_active
				and self._fixed_active_mode == "CP"
				and self.shared_data.get("system_stage") == "Run"
			):

				if not feedback_valid:
					raise RuntimeError("Invalid CP feedback")

				self._cp_last_feedback = time.monotonic()
				self.performance_logger.log(
					mode="CP",

					voltage_ref=self._cp_voltage_cmd,
					current_ref=self._cp_current_cmd,

					power_ref=self._cp_signature[0],

					voltage=self.shared_data["dc_voltage"],
					current=self.shared_data["dc_current"],

					regulation_mode=self.shared_data.get(
						"active_regulation_mode",
						"Unknown"
					)
				)
				self.update_cp_regulation()

		except Exception as e:

			self.detect_fixed_regulation(
				feedback_valid=False
			)

			if self._fixed_active_mode == "CP":

				print(f"[CP ERROR]: {e}")

				self.shared_data["system_stage"] = "Standby"
				self.shared_data["is_running"] = False

				self.shared_data["fault_latched"] = True
				self.shared_data["fault_reason"] = str(e)

				try:
					self.safe_power_off()

				except Exception as shutdown_error:

					self.shared_data["fault_reason"] = (
						f"{e}; Power OFF failed: {shutdown_error}"
					)

					print(
						"[CP SAFETY]: Output status unconfirmed"
					)

			raise


		print(f"\n===== CONTINUOUS READ ({stage}) =====")
		print(df_response.to_string(index=False))

	def stop_fixed_mode(self):

		if not self._fixed_active:
			return

		if self._fixed_end_df is None or self._fixed_end_df.empty:
			raise RuntimeError("Missing End commands")

		print("\n===== STOPPING FIXED MODE =====")

		df_response = self.send_fixed_dataframe(
			self._fixed_end_df,
			require_run=False
		)

		# Reset execution state after successful shutdown
		self._fixed_active = False
		self._fixed_active_mode = None
		self._fixed_signature = None
		self._last_fixed_read = 0.0
		self.power_controller.reset()
		self.reset_cp_state()

		self.shared_data[
			"active_regulation_mode"
		] = "Standby"
		print("\n===== END =====")
		print(df_response.to_string(index=False))
	def reset_cp_state(self):

		self._cp_signature = None

		self._cp_voltage_cmd = None
		self._cp_current_cmd = None

		self._cp_last_update = None
		self._cp_last_feedback = None
		self._cp_update_df = None
		self.performance_logger.stop()

	def safe_power_off(self):

		if self.can_driver is None:
			raise RuntimeError("CAN driver not initialized")

		print("[SAFETY]: Sending Power OFF")

		result = self.can_driver.power_off(timeout=0.5)

		if not result["success"]:
			raise RuntimeError(
				f"Power OFF failed: {result['error']}"
			)

		self._fixed_active = False
		self._fixed_active_mode = None
		self._fixed_signature = None
		self._last_fixed_read = 0.0
		self.power_controller.reset()
		self.reset_cp_state()         

		self.shared_data["active_regulation_mode"] = "Standby"

		print("[SAFETY]: Power OFF acknowledged")
	def request_safe_shutdown(self):

			if self._shutdown_requested.is_set():
				return

			self._shutdown_finished.clear()
			self._shutdown_success = False

			self.shared_data["shutdown_status"] = "Requested"
			self.shared_data["system_stage"] = "Standby"
			self.shared_data["is_running"] = False

			self._shutdown_requested.set()

			print("[SAFETY]: Shutdown requested")

	def process_safe_shutdown(self):

		self.shared_data["shutdown_status"] = "In Progress"

		try:

			print("[SAFETY]: Executing shutdown")

			self.safe_power_off()

			self._shutdown_success = True
			self.shared_data["shutdown_status"] = "Acknowledged"

			print("[SAFETY]: Power OFF acknowledged")

		except Exception as e:

			self._shutdown_success = False

			self.shared_data["shutdown_status"] = "Failed"
			self.shared_data["fault_latched"] = True
			self.shared_data["fault_reason"] = str(e)

			print(f"[SAFETY]: Shutdown failed: {e}")
			print("[SAFETY]: Output status unconfirmed")

		finally:

			self.is_running = False
			self._shutdown_finished.set()

	
	def apply_protection_settings(self, cfg: dict):

		if not cfg:
			return

		if self.can_driver is None:
			print("[PROTECTION ERROR]: CAN driver not initialized")
			return

		if (
			self.shared_data.get("system_stage") != "Standby"
			or self._fixed_active
			or self.shared_data.get("is_running")
		):
			print("[PROTECTION SKIPPED]: Output must be stopped")
			return

		print("\n===== APPLYING PROTECTION SETTINGS =====")

		self.shared_data["protection_apply_status"] = "In Progress"

		try:

			result = self.can_driver.apply_protection_settings(cfg)

			if not result["success"]:
				raise RuntimeError(result["error"])

			self.shared_data["protection_apply_status"] = "Success"
			self.shared_data["protection_apply_error"] = ""

			print("[PROTECTION]: All settings acknowledged")

		except Exception as e:

			self.shared_data["protection_apply_status"] = "Failed"
			self.shared_data["protection_apply_error"] = str(e)

			self.shared_data["fault_latched"] = True
			self.shared_data["fault_reason"] = (
				f"Protection configuration failed: {e}"
			)

			print(f"[PROTECTION ERROR]: {e}")