import tkinter as tk
import threading
from datetime import timedelta
from basePage import BasePage
import os
import json
import math
import tempfile
from tkinter import filedialog, messagebox
import Filemanager  # or file_manager if that is your module name
from BatteryModel import BatteryModel
import inspect

class Batterysimulationpage(BasePage):
	def __init__(self, parent, controller):
		# 1. Mount as a tk.Frame child inside master container
		super().__init__(parent, controller)
		self.controller = controller

		# Color Palette
		self.bgcolor1 = "#145374" # สีอ่อน
		self.bgcolor2 = "#00334e" # สีเข้ม
		self.bgpopup = "white"
		# Variables capacity
		self.ah_current = 0.0
		self.wh_current = 0.0
		self.capacity_text = tk.StringVar()

		# Variables VAW
		self.volt = 0.0
		self.amp = 0.0
		self.watt = 0.0
		self.vaw_text = tk.StringVar()

		# Limits
		self.discharge_amp = tk.StringVar()
		self.discharge_watt = tk.StringVar()
		self.charge_amp = tk.StringVar()
		self.charge_watt = tk.StringVar()
		self.set_volt = tk.StringVar()
		
		# Run Time
		self.running_time = False
		self.run_sec = 0.0
		self.run_time_sec = tk.StringVar()  
		
		self.setup_main_containers()
		self.draw_casing()  # Draw the battery casing
		self.run_button = None  # Will hold the tk.Button widget
		self.save_button = None # Will hold the tk.Button widget
		self.edit_button = None # Will hold the tk.Button widget

		#monitor init
		self.init_Vocv_pack = None
		self.init_soc_pct = 0
		self.init_Qrem = None
		self.init_voc_text = tk.StringVar()
		self.init_soc_text = tk.StringVar()
		self.init_cap_text = tk.StringVar()
		
		#monitor parameter
		self.full_voltage_v = 0.00
		self.empty_voltage_v = 0.00
		self.capacity = 0.00
		
		self.parallel = 1
		self.series = 1
		self.inner_resistance_mohm = 0.00
		
  
		self.fullchrgvolt_val = 0.0
		self.expovolt_val = 0.0
		self.expo_ah_val = 0.0
		self.nomvolt_val = 0.0
		self.nom_ah_val = 0.0
		self.ref_current_val = None
		# Thevenin parameters (user inputs; blank until supplied).
		self.R1_mohm = None
		self.C1_f = None
		self.R0_mohm = None
  
		self.soc_now_val = self.init_soc_pct
		self.full_volt_text = tk.StringVar()
		self.empty_volt_text = tk.StringVar()
		self.inner_resist_text = tk.StringVar()
		self.edit_capacity_text = tk.StringVar()
		self.ref_current_text = tk.StringVar()
		self.nominal_voltage_text = tk.StringVar()
		self.parallel_series_text = tk.StringVar()
		self.soc_now_text = tk.StringVar()
		self.active_model_name_var = tk.StringVar(value="Active Model: [None]")
		# --- 3. Build UI Widgets ---
		self.monitor_battery()
		self.limit()
		self.discharge_current_limit()
		self.discharge_power_limit()
		self.charge_current_limit()
		self.charge_power_limit()
		self.setting_voltage_limit()
		self.runtime()
		self.monitor_init()
		self.Init_voc()
		self.Init_soc()
		self.Init_cap()
		self.monitor_parameter()
		self.monitor_full_voltage()
		self.monitor_rated_capacity()
		self.empty_voltage()
		self.monitor_reference_current()
		self.inner_resis()
		self.monitor_nominal_voltage()
		self.parallel_series()
		self.soc_now()
		self.button_run()
		#self.button_save()
		self.button_edit()
		# --- 4. Start Single Unified Loop ---
		self.loaded_model_path = ""
		self.file_path = ""
		# GUI instance is used only to preview/validate parameters.
		self.battery_model = BatteryModel(self)
		self.update_loop()
		self.update_battery_level()
		self.sync_from_shared_data()
		if not self.loaded_model_path:
			self.load_active_battery()

		self.lbl_active_model = tk.Label(
			self.grid_container,
			textvariable=self.active_model_name_var,
			font=("Arial", 11, "bold"),
			bg=self.bgcolor2,
			fg="#00FFCC",
			anchor="w",
			padx=10,
			relief="groove",
			bd=1
		)
		self.lbl_active_model.grid(row=2, column=0, sticky="nsew")
		self.setup_responsive_fonts()


	# -------------------------------------------------------------------------
	# Responsive grid (GUI only)
	# -------------------------------------------------------------------------
	def setup_main_containers(self):
		"""Create the content grid below the BasePage header."""
		self.grid_columnconfigure(0, weight=1)
		self.grid_rowconfigure(1, weight=1)
		if not self.grid_slaves(row=0):
			self.grid_rowconfigure(0, minsize=40)

		self.grid_container = tk.Frame(
			self, bg=self.cget("bg"), width=930, height=528,
			bd=0, highlightthickness=0
		)
		self.grid_container.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 2))
		self._configure_grid(self.grid_container, [930], [246, 252, 30])
		self.grid_container.grid_propagate(False)

		self.top_grid = tk.Frame(self.grid_container, bg=self.cget("bg"))
		self.top_grid.grid(row=0, column=0, sticky="nsew")
		self._configure_grid(self.top_grid, [316, 10, 246, 10, 348], [134, 10, 102])
		self.top_grid.grid_propagate(False)

		self.lower_grid = tk.Frame(self.grid_container, bg=self.cget("bg"))
		self.lower_grid.grid(row=1, column=0, sticky="nsew", pady=(14, 0))
		self._configure_grid(self.lower_grid, [100, 10, 200, 10, 460, 10, 140], [200, 25, 13])
		self.lower_grid.grid_propagate(False)

		self.battery_panel = tk.Frame(self.lower_grid, bg="white")
		self.battery_panel.grid(row=0, column=0, rowspan=3, sticky="nsew")
		self._configure_grid(self.battery_panel, [10, 80, 10], [10, 200, 28])
		self.battery_panel.grid_propagate(False)

		self.button_panel = tk.Frame(self.lower_grid, bg=self.cget("bg"))
		self.button_panel.grid(row=0, column=6, rowspan=3, sticky="nsew")
		self._configure_grid(self.button_panel, [2, 126, 12], [30, 56, 84, 56, 12])
		self.button_panel.grid_propagate(False)

	def _configure_grid(self, parent, columns, rows):
		"""Preserve the original layout proportions using weighted tracks."""
		for i, weight in enumerate(columns):
			parent.grid_columnconfigure(i, weight=weight, uniform="columns")
		for i, weight in enumerate(rows):
			parent.grid_rowconfigure(i, weight=weight, uniform="rows")

	def _collect_responsive_fonts(self, parent):
		"""Record original fonts; let grid control character-based widget sizes."""
		fonts = []
		for widget in parent.winfo_children():
			if "font" in widget.keys():
				font = tuple(widget.tk.splitlist(widget.cget("font")))
				if len(font) >= 2:
					fonts.append((widget, font))
			if isinstance(widget, (tk.Entry, tk.Label, tk.Button)):
				widget.configure(width=1)
				if isinstance(widget, (tk.Label, tk.Button)):
					widget.configure(height=1)
			fonts.extend(self._collect_responsive_fonts(widget))
		return fonts

	def _apply_responsive_fonts(self, fonts, scale):
		for widget, base_font in fonts:
			size = int(base_font[1])
			scaled = max(1, round(abs(size) * scale))
			if size < 0:
				scaled = -scaled
			font = (base_font[0], scaled, *base_font[2:])
			if tuple(map(str, widget.tk.splitlist(widget.cget("font")))) != tuple(map(str, font)):
				widget.configure(font=font)

	def setup_responsive_fonts(self):
		self._battery_sim_fonts = self._collect_responsive_fonts(self.grid_container)
		self._battery_sim_last_size = None
		self.grid_container.bind("<Configure>", self._resize_grid_fonts, add="+")
		self._resize_grid_fonts()

	def _resize_grid_fonts(self, event=None):
		if event is not None and event.widget is not self.grid_container:
			return
		width = self.grid_container.winfo_width() if event is None else event.width
		height = self.grid_container.winfo_height() if event is None else event.height
		if width <= 1 or height <= 1 or (width, height) == self._battery_sim_last_size:
			return
		self._battery_sim_last_size = (width, height)
		self._apply_responsive_fonts(self._battery_sim_fonts, min(width / 930, height / 528))

	# -------------------------------------------------------------------------
	# Unified Live Update Loop
	# -------------------------------------------------------------------------
	def update_loop(self):
		# 1. Pull live telemetry from controller if available
		if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
			data = self.controller.shared_data
			self.volt = data.get("dc_voltage", self.volt)
			self.amp = data.get("dc_current", self.amp)
			self.watt = data.get("dc_power", self.watt)
			self.ah_current = data.get("battery_ah", self.ah_current)
			self.wh_current = data.get("battery_wh", self.wh_current)
			if self.running_time and "battery_soc" in data:
				self.soc_now_val = data["battery_soc"]

		# 2. Update text variables for capacity & VAW
		self.capacity_text.set(f"{self.ah_current:.2f} Ah\n {self.wh_current:.2f} Wh")
		self.vaw_text.set(f"{self.volt:.2f} V\n{self.amp:.2f} A\n {self.watt:.2f} W")
		self.init_voc_text.set("—" if self.init_Vocv_pack is None else f"{self.init_Vocv_pack:.2f} V")
		self.init_soc_text.set(f"{self.init_soc_pct} %")
		self.init_cap_text.set("—" if self.init_Qrem is None else f"{self.init_Qrem:.2f} Ah")
		
		self.full_volt_text.set(f"{self.full_voltage_v} V")
		self.empty_volt_text.set(f"{self.empty_voltage_v} V")
		self.inner_resist_text.set(f"{self.inner_resistance_mohm} mΩ")
		self.edit_capacity_text.set(f"{self.capacity} Ah")
		self.ref_current_text.set("—" if self.ref_current_val is None else f"{self.ref_current_val:g} A")
		self.nominal_voltage_text.set(f"{self.nomvolt_val:g} V")
		self.parallel_series_text.set(f"{self.parallel}P / {self.series}S")
		self.soc_now_text.set(f"{int(max(0, min(100, round(self.soc_now_val))))}%")
		
		# 3. Timer counter logic (and auto-reset if global Emergency Stop was pressed)
		if self.running_time:
			if hasattr(self, "controller") and self.controller and not self.controller.shared_data.get("is_running", True):
				self.run_stop_setup()
			else:
				self.run_sec += 0.1
				total_secs = int(self.run_sec)
				hours = total_secs // 3600
				mins = (total_secs % 3600) // 60
				secs = total_secs % 60
				tenths = int((self.run_sec * 10) % 10)
				self.run_time_sec.set(f"{hours:02d}:{mins:02d}:{secs:02d}.{tenths}")

		# 4. Schedule ONLY ONE next cycle in 100ms
		self.after(100, self.update_loop)
	def sync_from_shared_data(self):
		"""Load the model selected on another page without interrupting RUN."""
		if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
			shared_path = self.controller.shared_data.get("battery_model_file_path", "")
			shared_model = self.controller.shared_data.get("battery_model", {})
			if not self.running_time and shared_path and self.loaded_model_path != shared_path:
				try:
					if os.path.exists(shared_path):
						with open(shared_path, "r", encoding="utf-8") as f:
							data = json.load(f)
					elif shared_model:
						data = shared_model
					else:
						raise FileNotFoundError(shared_path)
					self._activate_config(data, shared_path)
				except Exception as e:
					print(f"[BATTERY SIM]: Failed to load file from shared path: {e}")
		self.after(500, self.sync_from_shared_data)

	# -------------------------------------------------------------------------
	# UI Component Construction Methods
	# -------------------------------------------------------------------------
	def monitor_battery(self):
		self.monitor_capacity = tk.Label(
			self.top_grid, 
			textvariable=self.capacity_text,   
			justify="center", 
			anchor="center",       
			bg=self.bgcolor1,              
			fg="white",                
			font=("Arial", 40),         
			width=10,                   
			height=4                  
		)
		self.monitor_capacity.grid(row=0, column=0, rowspan=3, sticky="nsew")

		self.monitor_VAW = tk.Label(
			self.top_grid, 
			textvariable=self.vaw_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor1,              
			fg="white",                
			font=("Arial", 20),         
			width=15,                   
			height=4                    
		)
		self.monitor_VAW.grid(row=0, column=2, sticky="nsew")

	def limit(self):
		self.limit_container = tk.LabelFrame(
			self.top_grid,
			bg=self.bgcolor1, 
			width=348, 
			height=246,
			bd=0,                   
			relief="flat",
		)
		self.limit_container.grid(row=0, column=4, rowspan=3, sticky="nsew") 
		self._configure_grid(self.limit_container, [20, 110, 30, 30, 110, 30, 18], [14, 24, 7, 24, 3, 30, 8, 24, 3, 30, 8, 24, 3, 30, 14])
		self.limit_container.grid_propagate(False)
		
		self.limit_title = tk.Label(
			self.limit_container,     
			text="Limit",
			font=("Arial", 18),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.limit_title.grid(row=1, column=1, columnspan=5, sticky="nsew")

	def discharge_current_limit(self):
		self.dischrg_amp = tk.Entry(
			self.limit_container, 
			textvariable=self.discharge_amp,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.dischrg_amp.bind("<Return>", lambda event:(self.func_limit_dischrg_current(), self.focus_set()))
		self.dischrg_amp.grid(row=5, column=1, sticky="nsew")
		
		self.dischrg_amp_unit = tk.Label(
			self.limit_container, 
			text="A",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.dischrg_amp_unit.grid(row=5, column=2, sticky="nsew")
		
		self.dischrg_amp_title = tk.Label(
			self.limit_container,     
			text="Discharge Current",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.dischrg_amp_title.grid(row=3, column=1, columnspan=2, sticky="nsew")

	def func_limit_dischrg_current(self):
		raw_data = self.discharge_amp.get()
		try:
			target_value = float(raw_data)
			print(f"Limit Discharge Current: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")   

	def discharge_power_limit(self):
		self.dischrg_watt = tk.Entry(
			self.limit_container, 
			textvariable=self.discharge_watt,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.dischrg_watt.bind("<Return>", lambda event: (self.func_limit_dischrg_power(), self.focus_set()))
		self.dischrg_watt.grid(row=5, column=4, sticky="nsew")
		
		self.dischrg_watt_unit = tk.Label(
			self.limit_container, 
			text="W",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.dischrg_watt_unit.grid(row=5, column=5, sticky="nsew")
		
		self.dischrg_watt_title = tk.Label(
			self.limit_container,     
			text="Discharge Power",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.dischrg_watt_title.grid(row=3, column=4, columnspan=2, sticky="nsew")

	def func_limit_dischrg_power(self):
		raw_data = self.discharge_watt.get()
		try:
			target_value = float(raw_data)
			print(f"Limit Discharge Power: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")   

	def charge_current_limit(self):
		self.chrg_amp = tk.Entry(
			self.limit_container, 
			textvariable=self.charge_amp,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.chrg_amp.bind("<Return>", lambda event: (self.func_limit_chrg_current(), self.focus_set()))
		self.chrg_amp.grid(row=9, column=1, sticky="nsew")
		
		self.chrg_amp_unit = tk.Label(
			self.limit_container, 
			text="A",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.chrg_amp_unit.grid(row=9, column=2, sticky="nsew")
		
		self.chrg_amp_title = tk.Label(
			self.limit_container,     
			text="Charge Current",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.chrg_amp_title.grid(row=7, column=1, columnspan=2, sticky="nsew")

	def func_limit_chrg_current(self):
		raw_data = self.charge_amp.get()
		try:
			target_value = float(raw_data)
			print(f"Limit Charge Current: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")   

	def charge_power_limit(self):
		self.chrg_watt = tk.Entry(
			self.limit_container, 
			textvariable=self.charge_watt,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.chrg_watt.bind("<Return>", lambda event: (self.func_limit_chrg_power(), self.focus_set()))
		self.chrg_watt.grid(row=9, column=4, sticky="nsew")
		
		self.chrg_watt_unit = tk.Label(
			self.limit_container, 
			text="W",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.chrg_watt_unit.grid(row=9, column=5, sticky="nsew")
		
		self.chrg_watt_title = tk.Label(
			self.limit_container,     
			text="Charge Power",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.chrg_watt_title.grid(row=7, column=4, columnspan=2, sticky="nsew")

	def func_limit_chrg_power(self):
		raw_data = self.charge_watt.get()
		try:
			target_value = float(raw_data)
			print(f"Limit Charge Power: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")   

	def setting_voltage_limit(self):
		self.set_volt_entry = tk.Entry(
			self.limit_container, 
			textvariable=self.set_volt,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.set_volt_entry.bind("<Return>", lambda event: (self.func_limit_setting_voltage(), self.focus_set()))
		self.set_volt_entry.grid(row=13, column=1, columnspan=4, sticky="nsew")
		
		self.set_volt_unit = tk.Label(
			self.limit_container, 
			text="V",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.set_volt_unit.grid(row=13, column=5, sticky="nsew")
		
		self.set_volt_title = tk.Label(
			self.limit_container,     
			text="Setting Voltage",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.set_volt_title.grid(row=11, column=1, columnspan=2, sticky="nsew")

	def func_limit_setting_voltage(self):
		raw_data = self.set_volt.get()
		try:
			target_value = float(raw_data)
			print(f"Limit Setting Voltage: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")  

	def runtime(self):
		self.runtime_container = tk.LabelFrame(
			self.top_grid,
			bg=self.bgcolor1, 
			width=246, 
			height=102,
			bd=0,                   
			relief="flat",
		)
		self.runtime_container.grid(row=2, column=2, sticky="nsew") 
		self._configure_grid(self.runtime_container, [45, 156, 45], [7, 26, 6, 52, 11])
		self.runtime_container.grid_propagate(False)
		
		self.runtime_title = tk.Label(
			self.runtime_container,     
			text="Run Time",
			font=("Arial", 16),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.runtime_title.grid(row=1, column=0, columnspan=3, sticky="nsew")
		
		self.lbl_runtime_val = tk.Label(
			self.runtime_container, 
			textvariable=self.run_time_sec,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,              
			fg="white",                
			font=("Arial", 14),         
			width=14,                   
			height=2                    
		)
		self.lbl_runtime_val.grid(row=3, column=1, sticky="nsew")
		
	def monitor_init(self):
			self.moni_init_container = tk.LabelFrame(
				self.lower_grid,
				bg=self.bgcolor1, 
				width=200, 
				height=225,
				bd=0,                   
				relief="flat",
			)
			self.moni_init_container.grid(row=0, column=2, rowspan=2, sticky="nsew") 
			self._configure_grid(self.moni_init_container, [40, 120, 40], [8, 27, 30, 13, 27, 30, 13, 27, 30, 20])
			self.moni_init_container.grid_propagate(False)
			
	def Init_voc(self):
		self.init_voc = tk.Label(
			self.moni_init_container, 
			textvariable=self.init_voc_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,              
			fg="white",                
			font=("Arial", 16),                           
		)
		self.init_voc.grid(row=2, column=1, sticky="nsew")
		self.init_voc_title = tk.Label(
			self.moni_init_container,     
			text="Initial VOC",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.init_voc_title.grid(row=1, column=0, columnspan=3, sticky="nsew")
		
	def Init_soc(self):
		self.init_soc = tk.Label(
			self.moni_init_container, 
			textvariable=self.init_soc_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,              
			fg="white",                
			font=("Arial", 16),                           
		)
		self.init_soc.grid(row=5, column=1, sticky="nsew")
		self.init_soc_title = tk.Label(
			self.moni_init_container,     
			text="Initial SOC",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.init_soc_title.grid(row=4, column=0, columnspan=3, sticky="nsew")

	def Init_cap(self):
		self.init_cap = tk.Label(
			self.moni_init_container, 
			textvariable=self.init_cap_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,              
			fg="white",                
			font=("Arial", 16),                           
		)
		self.init_cap.grid(row=8, column=1, sticky="nsew")
		self.init_cap_title = tk.Label(
			self.moni_init_container,     
			text="Initial Capacity",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.init_cap_title.grid(row=7, column=0, columnspan=3, sticky="nsew")
		
	def monitor_parameter(self):
		self.moni_prm_container = tk.LabelFrame(
			self.lower_grid,
			bg=self.bgcolor1, 
			width=460, 
			height=200,
			bd=0,                   
			relief="flat",
		)
		self.moni_prm_container.grid(row=0, column=4, sticky="nsew") 
		self._configure_grid(self.moni_prm_container, [10, 70, 50, 95, 5, 5, 120, 25, 70, 10], [25, 30, 10, 30, 10, 30, 10, 30, 25])
		self.moni_prm_container.grid_propagate(False)
	
	def monitor_full_voltage(self):
		self.full_volt = tk.Label(
			self.moni_prm_container, 
			textvariable=self.full_volt_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",              
			fg="white",                
			font=("Arial", 14),                           
		)
		self.full_volt.grid(row=1, column=3, sticky="nsew")
		self.full_volt_title = tk.Label(
			self.moni_prm_container,     
			text="Full Voltage",
			font=("Arial", 12),    
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",
			fg="white"           
		)
		self.full_volt_title.grid(row=1, column=1, columnspan=2, sticky="nsew")
			
	def monitor_rated_capacity(self):
		self.cap = tk.Label(
			self.moni_prm_container, 
			textvariable=self.edit_capacity_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",              
			fg="white",                
			font=("Arial", 14),                           
		)
		self.cap.grid(row=1, column=7, columnspan=2, sticky="nsew")
		self.capacity_title = tk.Label(
			self.moni_prm_container,     
			text="Capacity",
			font=("Arial", 12),    
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",
			fg="white"           
		)
		self.capacity_title.grid(row=1, column=6, sticky="nsew")
		
	def empty_voltage(self):
		self.empty_volt = tk.Label(
			self.moni_prm_container, 
			textvariable=self.empty_volt_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",              
			fg="white",                
			font=("Arial", 14),                           
		)
		self.empty_volt.grid(row=3, column=3, sticky="nsew")
		self.empty_volt_title = tk.Label(
			self.moni_prm_container,     
			text="Empty Voltage",
			font=("Arial", 12),    
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",
			fg="white"           
		)
		self.empty_volt_title.grid(row=3, column=1, columnspan=2, sticky="nsew")
		
	def monitor_reference_current(self):
		self.reference_current_label = tk.Label(
			self.moni_prm_container, 
			textvariable=self.ref_current_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",              
			fg="white",                
			font=("Arial", 14),                           
		)
		self.reference_current_label.grid(row=3, column=7, columnspan=2, sticky="nsew")
		self.reference_current_title = tk.Label(
			self.moni_prm_container,     
			text="Iref",
			font=("Arial", 12),    
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",
			fg="white"           
		)
		self.reference_current_title.grid(row=3, column=6, sticky="nsew")
		
	def inner_resis(self):
		self.inner_r = tk.Label(
			self.moni_prm_container, 
			textvariable=self.inner_resist_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",              
			fg="white",                
			font=("Arial", 14),                           
		)
		self.inner_r.grid(row=5, column=3, sticky="nsew")
		self.inner_r_title = tk.Label(
			self.moni_prm_container,     
			text="Inner Resistance",
			font=("Arial", 10),    
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",
			fg="white"           
		)
		self.inner_r_title.grid(row=5, column=1, columnspan=2, sticky="nsew")
		
	def monitor_nominal_voltage(self):
		self.nominal_voltage_label = tk.Label(
			self.moni_prm_container, 
			textvariable=self.nominal_voltage_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",              
			fg="white",                
			font=("Arial", 14),                           
		)
		self.nominal_voltage_label.grid(row=5, column=7, columnspan=2, sticky="nsew")
		self.nominal_voltage_title = tk.Label(
			self.moni_prm_container,     
			text="Nominal V",
			font=("Arial", 12),    
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",
			fg="white"           
		)
		self.nominal_voltage_title.grid(row=5, column=6, sticky="nsew")
		
	def parallel_series(self):
		self.p_r= tk.Label(
			self.moni_prm_container, 
			textvariable=self.parallel_series_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",              
			fg="white",                
			font=("Arial", 14),                           
		)
		self.p_r.grid(row=7, column=5, columnspan=3, sticky="nsew")
		self.p_r_title = tk.Label(
			self.moni_prm_container,     
			text="Parallel / Series",
			font=("Arial", 12),    
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",
			fg="white"           
		)
		self.p_r_title.grid(row=7, column=2, columnspan=3, sticky="nsew")
		
	
	# -------------------------------------------------------------------------
	# Battery Canvas Graphic
	# -------------------------------------------------------------------------
	def draw_casing(self):
		self.battery_w = 80
		self.battery_h = 200
		# สร้าง Canvas มารองรับการวาด
		self.battery_canvas = tk.Canvas(
			self.battery_panel,
			width=self.battery_w,
			height=self.battery_h,
			bg="white",
			highlightthickness=0
		)
		self.battery_canvas.grid(row=1, column=1, sticky="nsew")
		points = [
			25, 3,       # 1. มุมบนซ้ายของขั้ว
			self.battery_w - 25, 3,       # 2. มุมบนขวาของขั้ว
			self.battery_w - 25, 14,       # 3. มุมล่างขวาของขั้ว
			self.battery_w - 5, 14,   # 4. มุมบนขวาของตัวถัง
			self.battery_w - 5, self.battery_h - 5,# 5. มุมล่างขวาของตัวถัง
			5, self.battery_h - 5,   # 6. มุมล่างซ้ายของตัวถัง
			5, 14,       # 7. มุมบนซ้ายของตัวถัง
			25, 14        # 8. มุมล่างซ้ายของขั้ว
		]
		# วาด Polygon เชื่อมกันหมด ไร้รอยต่อ
		self._battery_outline_points = points
		self.battery_canvas.create_polygon(
			points,
			tags="battery_outline", 
			outline="black", 
			fill="",        # fill="" คือข้างในโปร่งใส
			width=3,
			joinstyle="miter"     # เชื่อมมุมแบบเหลี่ยมคม
		)
		self.battery_canvas.create_rectangle(
			9, 192, self.battery_w - 8, self.battery_h - 8,
			fill="#2ecc71", width=0, tags="battery_bar"
		)
		self.battery_canvas.bind("<Configure>", self._resize_battery_canvas, add="+")

	def _resize_battery_canvas(self, event=None):
		"""Scale the existing battery outline and SOC bar to the canvas."""
		width = self.battery_canvas.winfo_width() if event is None else event.width
		height = self.battery_canvas.winfo_height() if event is None else event.height
		if width <= 1 or height <= 1:
			width, height = self.battery_w, self.battery_h
		scale = min(width / self.battery_w, height / self.battery_h)
		x0 = (width - self.battery_w * scale) / 2
		y0 = (height - self.battery_h * scale) / 2
		points = self._battery_outline_points
		coords = [value * scale + (x0 if i % 2 == 0 else y0) for i, value in enumerate(points)]
		self.battery_canvas.coords("battery_outline", *coords)
		self.battery_canvas.itemconfigure("battery_outline", width=max(1, 3 * scale))
		bar_top = getattr(self, "battery_scale", 192)
		self.battery_canvas.coords(
			"battery_bar", x0 + 9 * scale, y0 + bar_top * scale,
			x0 + (self.battery_w - 8) * scale, y0 + (self.battery_h - 8) * scale
		)

	def update_battery_level(self):
		val = max(0.0, min(100.0, int(self.soc_now_val)))
		self.battery_scale = 192 - (172 * val / 100)
		
		# ปรับเฉพาะพิกัดของแท่งเดิมที่มี tag "battery_bar" โดยไม่ต้องลบแล้ววาดใหม่
		self._resize_battery_canvas()
		self.battery_canvas.after(100, self.update_battery_level)
	def soc_now(self):
		self.soc_Now= tk.Label(
			self.battery_panel, 
			textvariable=self.soc_now_text,   
			justify="center",            
			anchor="center",            
			bg="white",
			fg="black",                
			font=("Arial", 16),                           
		)
		self.soc_Now.grid(row=2, column=1, sticky="nsew")
	
	# -------------------------------------------------------------------------
	def button_edit(self):
				self.edit_button = tk.Button(
					self.button_panel,
					command=self.edit_parameter,
					text="EDIT",
					font=("Arial", 14, "bold"),
					bg=self.bgcolor2,              
					fg="white",                
					activebackground="#17033b",
					activeforeground="white",  
					width=10,                  
					height=2,
					highlightthickness=1,          
					highlightbackground="#ffffff",
					relief="flat",             
					cursor="hand2"             
				)
				self.edit_button.grid(row=2, column=1,pady=13,sticky="nsew")
	def edit_parameter(self):
		if self.running_time:
			messagebox.showwarning("Battery Simulation", "Stop the simulation before editing.", parent=self)
			return
		print("Edit parameter!")
		self.edit_popup()

	def button_run(self):
			self.run_button = tk.Button(
				self.button_panel,
				command=self.run_stop_setup,
				text="RUN",
				font=("Arial", 14, "bold"),
				bg=self.bgcolor2,              
				fg="white",                
				activebackground="#17033b",
				activeforeground="white",  
				width=10,                  
				height=2,                  
				highlightthickness=1,          
				highlightbackground="#ffffff",
				relief="flat",             
				cursor="hand2"             
			)
			self.run_button.grid(row=3, column=1,pady=0,sticky="nsew")
	
	def _safe_float(self, var, default=0.0):
		try:
			return float(var.get())
		except (ValueError, TypeError):
			return default

	def run_stop_setup(self):
		if self.run_button.cget("text") == "RUN":
			if not self.run_battery():
				return
			self.run_button.config(text="STOP", bg="#FF4D4D", activebackground="#CC0000")
			self.running_time = True
			self.sync_to_controller()
			if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
				self.controller.shared_data.update({
					"mode": "Battery Sim",
					"active_category": "Battery Sim",
					"system_stage": "Output",
					"is_running": True,
					"sim_limits": {
						"discharge_amp": self._safe_float(self.discharge_amp),
						"discharge_watt": self._safe_float(self.discharge_watt),
						"charge_amp": self._safe_float(self.charge_amp),
						"charge_watt": self._safe_float(self.charge_watt),
						"setting_volt": self._safe_float(self.set_volt),
					},
				})
				print("[BATTERY SIM]: Dispatched RUN to worker.")
		else:
			self.run_button.config(text="RUN", bg=self.bgcolor2, activebackground="#17033b")
			self.running_time = False
			if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
				self.controller.shared_data["system_stage"] = "Standby"
				self.controller.shared_data["is_running"] = False
				print("[BATTERY SIM]: Dispatched STOP to worker.")
	"""
	def button_save(self):
		self.save_button = tk.Button(
			self,
			command=self.save_setup,
			text="SAVE",
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,              
			fg="white",                
			activebackground="#17033b",
			activeforeground="white",  
			width=10,                  
			height=2,                  
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",             
			cursor="hand2"             
		)
		self.save_button.place(x=865, y=428, anchor="center")
	
	def save_setup(self):
		self.file_path = filedialog.asksaveasfilename(
			parent=self,
			title="Save Battery Model File",
			defaultextension=".json",
			filetypes=[("JSON Files (*.json)", "*.json"), ("All Files (*.*)", "*.*")]
		)
		if not self.file_path:
			return

		model_dict = self.get_config_data()
		try:
			with open(self.file_path, "w", encoding="utf-8") as f:
				json.dump(model_dict, f, indent=4)

			# Sync path & data to controller so sourcePage and CAN worker know it
			self.sync_to_controller(model_file_path=self.file_path)
			messagebox.showinfo("Success", f"Battery model saved successfully:\n{os.path.basename(self.file_path)}")
			print(f"[BATTERY MODEL SAVED]: {self.file_path}")
		except Exception as e:
			messagebox.showerror("Error", f"Failed to save battery model:\n{e}")
			print(f"[SAVE ERROR]: {e}")
		"""
	# -------------------------------------------------------------------------
		# pop up edit parameter
	#-------------------------------------------------------------------------
	def edit_popup(self):
		popup = tk.Toplevel(self)
		popup.title("Edit Parameter")
		popup.geometry(f"{min(800, popup.winfo_screenwidth())}x{min(530, popup.winfo_screenheight())}")
		popup.config(bg=self.bgpopup)
		popup.transient(self)
		popup.resizable(True, True)
		popup.wait_visibility()
		popup.grab_set()

		canvas = tk.Canvas(popup, bg=self.bgpopup, highlightthickness=0)
		scrollbar = tk.Scrollbar(popup, orient="vertical", command=canvas.yview)
		canvas.configure(yscrollcommand=scrollbar.set)
		popup.grid_columnconfigure(0, weight=1)
		popup.grid_rowconfigure(0, weight=1)
		scrollbar.grid(row=0, column=1, sticky="ns")
		canvas.grid(row=0, column=0, sticky="nsew")

		content_frame = tk.Frame(canvas, bg=self.bgpopup)
		content_id = canvas.create_window((0, 0), window=content_frame, anchor="nw")
		content_frame.grid_columnconfigure(0, weight=1)
		content_frame.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))

		def on_mousewheel(event):
			if getattr(event, "num", None) == 4:
				canvas.yview_scroll(-1, "units")
			elif getattr(event, "num", None) == 5:
				canvas.yview_scroll(1, "units")
			elif event.delta:
				canvas.yview_scroll(-int(event.delta / 120), "units")

		popup.bind("<MouseWheel>", on_mousewheel)
		popup.bind("<Button-4>", on_mousewheel)
		popup.bind("<Button-5>", on_mousewheel)
		popup.protocol("WM_DELETE_WINDOW", popup.destroy)

		entries = {}

		def add_section(title, fields, row):
			tk.Label(content_frame, text=title, font=("Arial", 16),
				bg=self.bgpopup, fg="black", anchor="w").grid(
				row=row, column=0, sticky="ew", padx=24, pady=(10, 4))
			frame = tk.Frame(content_frame, bg=self.bgpopup,
				highlightthickness=1, highlightbackground="black")
			frame.grid(row=row+1, column=0, sticky="ew", padx=24)
			for col, weight in enumerate([3, 2, 3, 2]):
				frame.grid_columnconfigure(col, weight=weight, uniform="edit_columns")
			for i, (key, label, attribute) in enumerate(fields):
				r, col = divmod(i, 2)
				col *= 2
				tk.Label(frame, text=label, font=("Arial", 12),
					bg=self.bgpopup, fg="black", anchor="w").grid(
					row=r, column=col, sticky="ew", padx=(10, 4), pady=8)
				entry = tk.Entry(frame, font=("Arial", 14), width=10,
					bg="#dce2e8", fg="black", insertbackground="black",
					relief="flat", justify="center")
				value = getattr(self, attribute)
				entry.insert(0, "" if value is None else str(value))
				entry.grid(row=r, column=col+1, sticky="ew", padx=(4, 10), pady=8, ipady=3)
				entries[key] = entry

		add_section("Initialization", [
			("capacity", "Q rated (Ah)", "capacity"),
			("series", "Ns (Series)", "series"),
			("parallel", "Np (Parallel)", "parallel"),
			("init_soc_pct", "SOC init (%)", "init_soc_pct"),
			("full_voltage_v", "Vfull (V)", "full_voltage_v"),
			("empty_voltage_v", "Vempty (V)", "empty_voltage_v"),
			("inner_resistance_mohm", "R inner (mΩ)", "inner_resistance_mohm"),
		], 0)
		add_section("Shepherd / Discharge Curve", [
			("full_charge_voltage_v", "Full Charge V (V)", "fullchrgvolt_val"),
			("reference_current_a", "Iref (A)", "ref_current_val"),
			("exponential_zone_voltage_v", "Exponential V (V)", "expovolt_val"),
			("exponential_zone_discharge_capacity_ah", "Exponential Ah", "expo_ah_val"),
			("nominal_voltage_v", "Nominal V (V)", "nomvolt_val"),
			("nominal_discharge_capacity_ah", "Nominal Ah", "nom_ah_val"),
		], 2)
		add_section("Thevenin Parameters", [
			("thevenin_r0_mohm", "R0 (mΩ)", "R0_mohm"),
			("thevenin_r1_mohm", "R1 (mΩ)", "R1_mohm"),
			("thevenin_c1_f", "C1 (F)", "C1_f"),
		], 4)

		def save_edit():
			try:
				# Read all 16 fields required by BatteryModel.
				data = self.get_config_data()
				data.update({key: entry.get() for key, entry in entries.items()})
				model_dict = self._normalize_config(data)
				self._validate_config(model_dict)

				folder_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Required")
				os.makedirs(folder_path, exist_ok=True)
				file_path = os.path.join(folder_path, "active_battery.json")
				# Atomic replacement: an invalid input or interrupted write cannot
				# overwrite a previously saved model with a partial JSON file.
				temp_path = None
				try:
					with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
						dir=folder_path, delete=False) as f:
						temp_path = f.name
						json.dump(model_dict, f, indent=4, allow_nan=False)
					os.replace(temp_path, file_path)
				finally:
					if temp_path and os.path.exists(temp_path):
						os.remove(temp_path)

				self._activate_config(model_dict, file_path)
				print("[BATTERY MODEL SAVED]:", file_path)
				popup.destroy()
			except (ValueError, TypeError, KeyError) as e:
				messagebox.showerror("Input Error", f"Invalid Battery Parameter: {e}", parent=popup)
			except (OSError, RuntimeError) as e:
				messagebox.showerror("Save Error", str(e), parent=popup)
				print("[SAVE ERROR]:", e)

		save_button = tk.Button(content_frame, command=save_edit, text="SAVE",
			font=("Arial", 14, "bold"), bg=self.bgcolor2, fg=self.bgpopup,
			activebackground="#17033b", activeforeground=self.bgpopup,
			width=10, height=2, highlightthickness=1,
			highlightbackground="#ffffff", relief="flat", cursor="hand2")
		save_button.grid(row=6, column=0, sticky="e", padx=24, pady=12)

		popup_fonts = self._collect_responsive_fonts(content_frame)
		save_button.configure(width=10, height=2)

		def resize_popup_content(event=None):
			width = canvas.winfo_width() if event is None else event.width
			if width <= 1:
				return
			canvas.itemconfigure(content_id, width=width)
			self._apply_responsive_fonts(popup_fonts, min(1.5, width / 800))

		canvas.bind("<Configure>", resize_popup_content, add="+")
		resize_popup_content()
		popup.wait_window(popup)

	# -------------------------------------------------------------------------
	# Configuration & File Management Methods
	# -------------------------------------------------------------------------
	# (JSON key, BatteryModel/GUI attribute, converter)
	_CONFIG_FIELDS = (
		("capacity", "capacity", float),
		("parallel", "parallel", int),
		("series", "series", int),
		("full_voltage_v", "full_voltage_v", float),
		("empty_voltage_v", "empty_voltage_v", float),
		("init_soc_pct", "init_soc_pct", int),
		("inner_resistance_mohm", "inner_resistance_mohm", float),
		("full_charge_voltage_v", "fullchrgvolt_val", float),
		("exponential_zone_voltage_v", "expovolt_val", float),
		("exponential_zone_discharge_capacity_ah", "expo_ah_val", float),
		("nominal_voltage_v", "nomvolt_val", float),
		("nominal_discharge_capacity_ah", "nom_ah_val", float),
		("reference_current_a", "ref_current_val", float),
		("thevenin_r1_mohm", "R1_mohm", float),
		("thevenin_c1_f", "C1_f", float),
		("thevenin_r0_mohm", "R0_mohm", float),
	)
	_THEVENIN_KEYS = ("thevenin_r1_mohm", "thevenin_c1_f", "thevenin_r0_mohm")

	def get_config_data(self) -> dict:
		"""Return only the 16 JSON keys read by BatteryModel."""
		return {key: getattr(self, attribute) for key, attribute, _ in self._CONFIG_FIELDS}

	def _normalize_config(self, data: dict) -> dict:
		"""Convert values, allowing old JSON to be opened and edited."""
		if not isinstance(data, dict):
			raise ValueError("Battery model must be a JSON object")
		data = dict(data)
		if "capacity" not in data and "capacity_ah" in data:
			data["capacity"] = data["capacity_ah"]
		normalized = {}
		for key, attribute, converter in self._CONFIG_FIELDS:
			value = data.get(key)
			if value is None:
				if key in self._THEVENIN_KEYS or key == "reference_current_a":
					normalized[key] = None
					continue
				raise ValueError(f"Missing parameter: {key}")
			try:
				number = float(value)
				if not math.isfinite(number):
					raise ValueError("Must be finite")
				if converter is int and not number.is_integer():
					raise ValueError("Must be an integer")
				normalized[key] = converter(number)
			except (TypeError, ValueError, OverflowError) as e:
				raise ValueError(f"{key}: {e}") from e
		return normalized

	def _missing_thevenin(self, data):
		return [key for key in self._THEVENIN_KEYS if data.get(key) is None]

	def _validate_config(self, data):
		"""Validate all required parameters before SAVE or RUN."""
		if data["capacity"] <= 0:
			raise ValueError("Q rated must be greater than 0")
		if data["parallel"] < 1 or data["series"] < 1:
			raise ValueError("Ns and Np must be at least 1")
		# BatteryModel currently reads the SOC as an integer.
		if not 1 <= data["init_soc_pct"] <= 100:
			raise ValueError("Initial SOC must be an integer from 1 to 100%")
		if not data["full_voltage_v"] > data["empty_voltage_v"] > 0:
			raise ValueError("Vfull must be greater than Vempty > 0")
		if data["inner_resistance_mohm"] < 0:
			raise ValueError("R inner cannot be negative")
		if not 0 < data["exponential_zone_discharge_capacity_ah"] < data["nominal_discharge_capacity_ah"] < data["capacity"]:
			raise ValueError("Invalid discharge curve capacity")
		if not data["full_charge_voltage_v"] >= data["exponential_zone_voltage_v"] >= data["nominal_voltage_v"] > 0:
			raise ValueError("Invalid discharge curve voltage")
		if data["reference_current_a"] is None or data["reference_current_a"] < 0:
			raise ValueError("Iref is required and cannot be negative")
		for key in self._THEVENIN_KEYS:
			value = data[key]
			if value is None or (value < 0 if key == "thevenin_r0_mohm" else value <= 0):
				raise ValueError(f"Invalid parameter: {key}")

	def load_config_data(self, data: dict, *, sync=True):
		"""Restore the GUI; initial VOC and capacity are calculated, not JSON inputs."""
		data = self._normalize_config(data)
		for key, attribute, _ in self._CONFIG_FIELDS:
			setattr(self, attribute, data[key])
		self._update_initial_preview(data)
		if not self.running_time:
			self.soc_now_val = self.init_soc_pct
		if sync:
			self.sync_to_controller()

	def _update_initial_preview(self, data):
		self.init_Qrem = None
		self.init_Vocv_pack = None
		try:
			self._validate_config(data)
			# Use the existing calculation methods instead of a second VOC formula.
			model = self.battery_model
			for key, attribute, _ in self._CONFIG_FIELDS:
				setattr(model, attribute, data[key])
    
			print("BatteryModel file:", inspect.getfile(type(model)))
			print("Validation functions:",
				[name for name in dir(model) if "valid" in name.lower()])

			model.Validate_battery_prm()
			model.Sheperd_cal()
			model.Cal_pack_prm()
			model.Cal_init_condition_pack()
			self.init_Qrem = model.init_Qrem
			self.init_Vocv_pack = model.init_Vocv_pack
		except (ValueError, TypeError, ArithmeticError) as e:
			print(f"[BATTERY PREVIEW]: {e}")

	def _activate_config(self, data, file_path):
		self.load_config_data(data, sync=False)
		self.file_path = file_path
		self.loaded_model_path = file_path
		self.sync_to_controller(model_file_path=file_path)
		self.active_model_name_var.set(f"Active Model: {os.path.basename(file_path)}")

	def sync_to_controller(self, model_file_path: str = ""):
		"""Synchronizes parameters and active file path to controller shared_data."""
		if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
			payload = {"battery_model": self.get_config_data()}
			if model_file_path:
				payload["battery_model_file_path"] = model_file_path
			self.controller.shared_data.update(payload)
			print("[BATTERY SIM]: Synced parameters to shared_data.")

	def open_model_file(self):
		"""Opens a saved battery model JSON and populates the simulation page."""
		file_path = filedialog.askopenfilename(
			parent=self,
			title="Open Battery Model File",
			filetypes=[("JSON Files (*.json)", "*.json"), ("All Files (*.*)", "*.*")]
		)
		if not file_path or not os.path.exists(file_path):
			return

		try:
			with open(file_path, "r", encoding="utf-8") as f:
				data = json.load(f)
			self._activate_config(data, file_path)
			messagebox.showinfo("Loaded", f"Battery model loaded successfully:\n{os.path.basename(file_path)}")
			print(f"[BATTERY MODEL LOADED]: {file_path}")
		except Exception as e:
			messagebox.showerror("Error", f"Failed to load battery model:\n{e}")

	def run_battery(self):
		"""Check the actual file. The Worker still owns real-time simulation."""
		try:
			file_path = self.controller.shared_data.get("battery_model_file_path") or self.file_path
			if not file_path:
				raise ValueError("Save or select a battery model before RUN")
			with open(file_path, "r", encoding="utf-8") as f:
				data = json.load(f)
			normalized = self._normalize_config(data)
			missing = self._missing_thevenin(normalized)
			if missing:
				raise ValueError("Open EDIT and enter the missing parameters: " + ", ".join(missing))
			self._validate_config(normalized)
			# Verify that the real BatteryModel can read the file, not only the GUI.
			if self.battery_model.readnget_battery_prm(file_path) is None:
				raise ValueError("Cannot load BatteryModel. Open EDIT and SAVE to update old JSON keys.")
			self.battery_model.Validate_battery_prm()
			self._activate_config(normalized, file_path)
			print("\n========== Battery Model ==========")
			print(self.battery_model.battery_dict)
			print("Initial VOC (pack):", self.init_Vocv_pack)
			print("Initial remaining capacity (pack):", self.init_Qrem)
			print("===================================\n")
			return True
		except (OSError, ValueError, TypeError, RuntimeError) as e:
			messagebox.showerror("Battery Model", str(e), parent=self)
			return False

	def load_active_battery(self):
		file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Required", "active_battery.json")
		if not os.path.exists(file_path):
			return
		try:
			with open(file_path, "r", encoding="utf-8") as f:
				data = json.load(f)
			self._activate_config(data, file_path)
		except Exception as e:
			print(f"[AUTO LOAD ERROR]: {e}")
	#if __name__ == "__main__":
	# 1. สร้าง Root Window ขึ้นมาเป็น Parent ชั่วคราว
	#root = tk.Tk()
	#root.title("Test: Batterysimulationpage")
	# root.geometry("950x570")

	# 2. นำหน้านี้มาวางลงใน Root
	#app = Batterysimulationpage(parent=root)
	#app.pack(fill="both", expand=True)

	#root.mainloop()
	