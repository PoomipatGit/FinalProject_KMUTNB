import tkinter as tk
from datetime import timedelta
from basePage import BasePage

class BatteryTestpage(BasePage):
	def __init__(self, parent, controller):
		# 1. Mount as a tk.Frame child inside master container
		super().__init__(parent, controller)
		self.controller = controller

		# Color Palette
		self.bgcolor1 = "#145374" # สีอ่อน
		self.bgcolor2 = "#00334e" # สีเข้ม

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
		
		# Setup Variables
		self.selected_mode = tk.StringVar(value="Mode: Charge")
		self.set_chrg_volt = tk.StringVar()
		self.set_chrg_amp = tk.StringVar()
		self.set_cutoff_cap = tk.StringVar()
		self.set_cutoff_time = tk.StringVar()
		self.set_cutoff_voltage = tk.StringVar()
		self.set_cutoff_current = tk.StringVar()
		self.set_cutoff_energy = tk.StringVar()
		self.run_button = None  # Will hold the tk.Button widget
		self.save_button = None # Will hold the tk.Button widget


		# --- 3. Build UI Widgets ---
		self.setup_main_containers()
		self.monitor_battery()
		self.limit()
		self.discharge_current_limit()
		self.discharge_power_limit()
		self.charge_current_limit()
		self.charge_power_limit()
		self.setting_voltage_limit()
		self.runtime()
		self.setup()
		self.mode_batttest()
		self.charge_voltage()
		self.charge_current()
		self.cutoffcap()
		self.cutofftime()
		self.cutoffvolt()
		self.cutoffcurr()
		self.cutoffengy()
		self.button_run()
		self.button_save()

		self.setup_responsive_fonts()

		# --- 4. Start Single Unified Loop ---
		self.update_loop()


	# -------------------------------------------------------------------------
	# Responsive grid (GUI only)
	# -------------------------------------------------------------------------
	def setup_main_containers(self):
		"""Create the content grid below the BasePage header."""
		# Same main-container approach as OperationPage.
		self.grid_columnconfigure(0, weight=1)
		self.grid_rowconfigure(1, weight=1)

		# If BasePage has no header in row 0, keep the original top spacing.
		if not self.grid_slaves(row=0):
			self.grid_rowconfigure(0, minsize=40)

		self.grid_container = tk.Frame(
			self, bg=self.cget("bg"), width=930, height=502, bd=0,
			highlightthickness=0
		)
		self.grid_container.grid(
			row=1, column=0, sticky="nsew", padx=10, pady=(0, 10)
		)
		self._configure_grid(
			self.grid_container,
			[316, 10, 246, 10, 348],
			[134, 10, 102, 10, 246]
		)
		self.grid_container.grid_propagate(False)

	def _configure_grid(self, parent, columns, rows):
		"""Use relative track weights to retain the original panel proportions."""
		for index, weight in enumerate(columns):
			parent.grid_columnconfigure(index, weight=weight, uniform="columns")
		for index, weight in enumerate(rows):
			parent.grid_rowconfigure(index, weight=weight, uniform="rows")

	def setup_responsive_fonts(self):
		"""Scale fonts as the content grid grows or shrinks."""
		self._battery_test_fonts = []
		self._battery_test_last_scale = None

		def capture(parent):
			for widget in parent.winfo_children():
				if "font" in widget.keys():
					font = tuple(widget.tk.splitlist(widget.cget("font")))
					if len(font) >= 2:
						self._battery_test_fonts.append((widget, font))
				# Let the grid determine the size rather than character counts.
				# This prevents large Entry/Label requests from dominating tracks.
				if isinstance(widget, (tk.Entry, tk.Label, tk.Button, tk.Menubutton)):
					widget.configure(width=1)
					if isinstance(widget, (tk.Label, tk.Button, tk.Menubutton)):
						widget.configure(height=1)
				capture(widget)

		capture(self.grid_container)
		self.grid_container.bind("<Configure>", self._resize_grid_fonts, add="+")
		self._resize_grid_fonts()

	def _resize_grid_fonts(self, event=None):
		if event is not None and event.widget is not self.grid_container:
			return
		width = self.grid_container.winfo_width() if event is None else event.width
		height = self.grid_container.winfo_height() if event is None else event.height
		if width <= 1 or height <= 1:
			return
		scale = min(width / 930, height / 502)
		if scale == self._battery_test_last_scale:
			return
		self._battery_test_last_scale = scale

		for widget, base_font in self._battery_test_fonts:
			size = int(base_font[1])
			scaled = max(1, round(abs(size) * scale))
			if size < 0:
				scaled = -scaled
			font = (base_font[0], scaled, *base_font[2:])
			if tuple(widget.tk.splitlist(widget.cget("font"))) != tuple(map(str, font)):
				widget.configure(font=font)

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

		# 2. Update text variables for capacity & VAW
		self.capacity_text.set(f"{self.ah_current:.2f} Ah\n {self.wh_current:.2f} Wh")
		self.vaw_text.set(f"{self.volt:.2f} V\n{self.amp:.2f} A\n {self.watt:.2f} W")

		# 3. Timer counter logic
		if self.running_time:
			self.run_sec += 0.1
			td = timedelta(seconds=self.run_sec)
			run_time_str = str(td)[:-5] if len(str(td)) > 5 else str(td)
			self.run_time_sec.set(f"{run_time_str}")

		# 4. Schedule ONLY ONE next cycle in 100ms
		self.after(100, self.update_loop)
	# -------------------------------------------------------------------------
	# UI Component Construction Methods
	# -------------------------------------------------------------------------
	def monitor_battery(self):
		self.monitor_capacity = tk.Label(
			self.grid_container, 
			textvariable=self.capacity_text,   
			justify="center", 
			anchor="center",       
			bg=self.bgcolor2,              
			fg="white",                
			font=("Arial", 40),         
			width=10,                   
			height=4                  
		)
		self.monitor_capacity.grid(row=0, column=0, rowspan=3, sticky="nsew")

		self.monitor_VAW = tk.Label(
			self.grid_container, 
			textvariable=self.vaw_text,   
			justify="center",            
			anchor="center",            
			bg=self.bgcolor2,              
			fg="white",                
			font=("Arial", 20),         
			width=15,                   
			height=4                    
		)
		self.monitor_VAW.grid(row=0, column=2, sticky="nsew")

	def limit(self):
		self.limit_container = tk.LabelFrame(
			self.grid_container,
			bg=self.bgcolor1, 
			width=348, 
			height=246,
			bd=0,                   
			relief="flat",
		)
		self.limit_container.grid(row=0, column=4, rowspan=3, sticky="nsew") 
		self._configure_grid(self.limit_container,
			[20, 110, 30, 30, 110, 30, 18],
			[14, 24, 7, 24, 3, 30, 8, 24, 3, 30, 8, 24, 3, 30, 14])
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
		self.dischrg_amp.bind("<Return>", lambda event: self.limit_dischrg_current())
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

	def limit_dischrg_current(self):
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
		self.dischrg_watt.bind("<Return>", lambda event: self.limit_dischrg_power())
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

	def limit_dischrg_power(self):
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
		self.chrg_amp.bind("<Return>", lambda event: self.limit_chrg_current())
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

	def limit_chrg_current(self):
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
		self.chrg_watt.bind("<Return>", lambda event: self.limit_chrg_power())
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

	def limit_chrg_power(self):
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
		self.set_volt_entry.bind("<Return>", lambda event: self.limit_setting_voltage())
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

	def limit_setting_voltage(self):
		raw_data = self.set_volt.get()
		try:
			target_value = float(raw_data)
			print(f"Limit Setting Voltage: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")  

	def runtime(self):
		self.runtime_container = tk.LabelFrame(
			self.grid_container,
			bg=self.bgcolor1, 
			width=246, 
			height=102,
			bd=0,                   
			relief="flat",
		)
		self.runtime_container.grid(row=2, column=2, sticky="nsew") 
		self._configure_grid(self.runtime_container,
			[45, 156, 45],
			[7, 26, 6, 52, 11])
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

	def setup(self):
		self.setup_container = tk.LabelFrame(
			self.grid_container,
			bg=self.bgcolor1, 
			width=930, 
			height=246,
			bd=0,                   
			relief="flat",
		)
		self.setup_container.grid(row=4, column=0, columnspan=5, sticky="nsew") 
		self._configure_grid(self.setup_container,
			[25, 20, 130, 30, 20, 25, 130, 30, 25, 130, 30, 25, 130, 30, 12, 126, 12],
			[26, 24, 9, 24, 3, 16, 34, 13, 9, 15, 3, 50, 2, 18])
		self.setup_container.grid_propagate(False)
		
		self.setup_title = tk.Label(
			self.setup_container,     
			text="Set up",
			font=("Arial", 18),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.setup_title.grid(row=1, column=0, columnspan=17, sticky="nsew")

	def mode_batttest(self):
		self.mode_batt = tk.Menubutton(
			self.setup_container, 
			textvariable=self.selected_mode,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2, 
			fg="white",
			highlightthickness=1,          
			highlightbackground="#ffffff",   
			activebackground="#210047",       
			activeforeground="white",
			relief="flat"
		)
		self.mode_batt.grid(row=5, column=1, rowspan=2, columnspan=4, sticky="nsew")
		
		self.mode_menu = tk.Menu(
			self.mode_batt, 
			tearoff=0, 
			font=("Arial", 12), 
			bg=self.bgcolor2,                      
			fg="white", 
			activebackground="#210047",        
			activeforeground="white",
			bd=0
		)
		self.mode_batt["menu"] = self.mode_menu
		self.mode_menu.add_command(label="Charge", command=lambda: self.change_mode("Charge"))
		self.mode_menu.add_command(label="Discharge", command=lambda: self.change_mode("Discharge"))

	def change_mode(self, mode):
		if mode == "Charge":
			self.selected_mode.set("Mode: Charge")
			print("Mode: Charge")
		elif mode == "Discharge":
			self.selected_mode.set("Mode: Discharge")
			print("Mode: Discharge")

	def charge_voltage(self):
		self.chrg_volt = tk.Entry(
			self.setup_container, 
			textvariable=self.set_chrg_volt,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.chrg_volt.bind("<Return>", lambda event: self.setup_chrg_voltage())
		self.chrg_volt.grid(row=5, column=6, rowspan=2, sticky="nsew")
		
		self.chrgvolt_unit = tk.Label(
			self.setup_container, 
			text="V",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.chrgvolt_unit.grid(row=5, column=7, rowspan=2, sticky="nsew")
		
		self.chrgvolt_title = tk.Label(
			self.setup_container,     
			text="Charge Voltage",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.chrgvolt_title.grid(row=3, column=6, columnspan=2, sticky="nsew")

	def setup_chrg_voltage(self):
		raw_data = self.set_chrg_volt.get()
		try:
			target_value = float(raw_data)
			print(f"Charge Voltage: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")   

	def charge_current(self):
		self.chrg_curr = tk.Entry(
			self.setup_container, 
			textvariable=self.set_chrg_amp,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.chrg_curr.bind("<Return>", lambda event: self.setup_chrg_current())
		self.chrg_curr.grid(row=5, column=9, rowspan=2, sticky="nsew")
		
		self.chrgamp_unit = tk.Label(
			self.setup_container, 
			text="A",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.chrgamp_unit.grid(row=5, column=10, rowspan=2, sticky="nsew")
		
		self.chrgamp_title = tk.Label(
			self.setup_container,     
			text="Charge Current",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.chrgamp_title.grid(row=3, column=9, columnspan=2, sticky="nsew")

	def setup_chrg_current(self):
		raw_data = self.set_chrg_amp.get()
		try:
			target_value = float(raw_data)
			print(f"Charge current: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")   

	def cutoffcap(self):
		self.cutoff_cap_entry = tk.Entry(
			self.setup_container, 
			textvariable=self.set_cutoff_cap,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.cutoff_cap_entry.bind("<Return>", lambda event: self.setup_cutoff_cap())
		self.cutoff_cap_entry.grid(row=5, column=12, rowspan=2, sticky="nsew")
		
		self.cutoffcap_unit = tk.Label(
			self.setup_container, 
			text="Ah",                          
			font=("Arial", 12, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.cutoffcap_unit.grid(row=5, column=13, rowspan=2, sticky="nsew")
		
		self.cutoffcap_title = tk.Label(
			self.setup_container,     
			text="Cut-off Capacity",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.cutoffcap_title.grid(row=3, column=12, columnspan=2, sticky="nsew")

	def setup_cutoff_cap(self):
		raw_data = self.set_cutoff_cap.get()
		try:
			target_value = float(raw_data)
			print(f"Cut-off Capacity: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")   

	def cutofftime(self):
		self.cutoff_time_entry = tk.Entry(
			self.setup_container, 
			textvariable=self.set_cutoff_time,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.cutoff_time_entry.bind("<Return>", lambda event: self.setup_cutoff_time())
		self.cutoff_time_entry.grid(row=11, column=2, sticky="nsew")
		
		self.cutofftime_unit = tk.Label(
			self.setup_container, 
			text="s",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.cutofftime_unit.grid(row=11, column=3, sticky="nsew")
		
		self.cutofftime_title = tk.Label(
			self.setup_container,     
			text="Cut-off Time",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.cutofftime_title.grid(row=8, column=2, rowspan=2, columnspan=2, sticky="nsew")

	def setup_cutoff_time(self):
		raw_data = self.set_cutoff_time.get()
		try:
			target_value = float(raw_data)
			print(f"Cut-off Time: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")   

	def cutoffvolt(self):
		self.cutoff_volt_entry = tk.Entry(
			self.setup_container, 
			textvariable=self.set_cutoff_voltage,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.cutoff_volt_entry.bind("<Return>", lambda event: self.setup_cutoff_voltage())
		self.cutoff_volt_entry.grid(row=11, column=6, sticky="nsew")
		
		self.cutoffvolt_unit = tk.Label(
			self.setup_container, 
			text="V",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.cutoffvolt_unit.grid(row=11, column=7, sticky="nsew")
		
		self.cutoffvolt_title = tk.Label(
			self.setup_container,     
			text="Cut-off Voltage",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.cutoffvolt_title.grid(row=8, column=6, rowspan=2, columnspan=2, sticky="nsew")

	def setup_cutoff_voltage(self):
		raw_data = self.set_cutoff_voltage.get()
		try:
			target_value = float(raw_data)
			print(f"Cut-off Voltage: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!")  

	def cutoffcurr(self):
		self.cutoff_curr_entry = tk.Entry(
			self.setup_container, 
			textvariable=self.set_cutoff_current,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.cutoff_curr_entry.bind("<Return>", lambda event: self.setup_cutoff_current())
		self.cutoff_curr_entry.grid(row=11, column=9, sticky="nsew")
		
		self.cutoffcurr_unit = tk.Label(
			self.setup_container, 
			text="A",                          
			font=("Arial", 14, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.cutoffcurr_unit.grid(row=11, column=10, sticky="nsew")
		
		self.cutoffcurr_title = tk.Label(
			self.setup_container,     
			text="Cut-off Current",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.cutoffcurr_title.grid(row=8, column=9, rowspan=2, columnspan=2, sticky="nsew")

	def setup_cutoff_current(self):
		raw_data = self.set_cutoff_current.get()
		try:
			target_value = float(raw_data)
			print(f"Cut-off Current: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!") 

	def cutoffengy(self):
		self.cutoff_engy_entry = tk.Entry(
			self.setup_container, 
			textvariable=self.set_cutoff_energy,
			font=("Arial", 14, "bold"),
			bg=self.bgcolor2,     
			fg="white",    
			insertbackground="white", 
			highlightthickness=1,          
			highlightbackground="#ffffff",
			relief="flat",
			justify="center"  
		)
		self.cutoff_engy_entry.bind("<Return>", lambda event: self.setup_cutoff_energy())
		self.cutoff_engy_entry.grid(row=11, column=12, sticky="nsew")
		
		self.cutoffengy_unit = tk.Label(
			self.setup_container, 
			text="Wh",                          
			font=("Arial", 12, "bold"), 
			bg=self.bgcolor2,
			highlightthickness=1,          
			highlightbackground="#ffffff",                
			fg="white"                        
		)
		self.cutoffengy_unit.grid(row=11, column=13, sticky="nsew")
		
		self.cutoffengy_title = tk.Label(
			self.setup_container,     
			text="Cut-off Energy",
			font=("Arial", 12),    
			bg=self.bgcolor1,
			fg="white"           
		)
		self.cutoffengy_title.grid(row=8, column=12, rowspan=2, columnspan=2, sticky="nsew")

	def setup_cutoff_energy(self):
		raw_data = self.set_cutoff_energy.get()
		try:
			target_value = float(raw_data)
			print(f"Cut-off Energy: {target_value}")
		except ValueError:
			print("ข้อผิดพลาด: กรุณากรอกเฉพาะตัวเลขเท่านั้น!") 

	def button_run(self):
		self.run_button = tk.Button(
			self.setup_container,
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
		self.run_button.grid(row=10, column=15, rowspan=3, sticky="nsew")

	def _safe_float(self, var, default=0.0):
		try:
			return float(var.get())
		except (ValueError, TypeError):
			return default

	def get_config_data(self) -> dict:
		"""Packages all Battery Test setpoints, limits, and cut-offs."""
		raw_mode = self.selected_mode.get()
		test_dir = "Discharge" if "Discharge" in raw_mode else "Charge"
		return {
			"test_direction": test_dir,
			"charge_voltage": self._safe_float(self.set_chrg_volt),
			"charge_current": self._safe_float(self.set_chrg_amp),
			"cutoff_capacity": self._safe_float(self.set_cutoff_cap),
			"cutoff_time": self._safe_float(self.set_cutoff_time),
			"cutoff_voltage": self._safe_float(self.set_cutoff_voltage),
			"cutoff_current": self._safe_float(self.set_cutoff_current),
			"cutoff_energy": self._safe_float(self.set_cutoff_energy),
			"limit_discharge_amp": self._safe_float(self.discharge_amp),
			"limit_discharge_watt": self._safe_float(self.discharge_watt),
			"limit_charge_amp": self._safe_float(self.charge_amp),
			"limit_charge_watt": self._safe_float(self.charge_watt),
			"limit_setting_volt": self._safe_float(self.set_volt),
		}

	def sync_to_controller(self, is_running: bool):
		if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
			cfg = self.get_config_data()
			payload = {
				"mode": "Battery Test",
				"active_category": "Battery Test",
				"operation_direction": "Sink" if cfg["test_direction"] == "Discharge" else "Source",
				"system_stage": "Output" if is_running else "Standby",
				"is_running": is_running,
				"target_voltage": cfg["charge_voltage"],
				"target_current": cfg["charge_current"],
				"battery_test_profile": cfg,
			}
			self.controller.shared_data.update(payload)
			print(f"[BATTERY TEST DISPATCH]: {payload}")

	def run_stop_setup(self):
		if self.run_button.cget("text") == "RUN":
			self.run_button.config(text="STOP", bg="#FF4D4D", activebackground="#CC0000")
			self.running_time = True
			self.sync_to_controller(is_running=True)
		else:
			self.run_button.config(text="RUN", bg=self.bgcolor2, activebackground="#17033b")
			self.running_time = False
			self.sync_to_controller(is_running=False)

	def button_save(self):
		self.save_button = tk.Button(
			self.setup_container,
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
		self.save_button.grid(row=6, column=15, rowspan=3, sticky="nsew")

	def load_config_data(self, data: dict):
		"""Restores Battery Test fields from a loaded JSON dictionary."""
		if "test_direction" in data:
			self.selected_mode.set(f"Mode: {data['test_direction']}")
		self.set_chrg_volt.set(str(data.get("charge_voltage", "")))
		self.set_chrg_amp.set(str(data.get("charge_current", "")))
		self.set_cutoff_cap.set(str(data.get("cutoff_capacity", "")))
		self.set_cutoff_time.set(str(data.get("cutoff_time", "")))
		self.set_cutoff_voltage.set(str(data.get("cutoff_voltage", "")))
		self.set_cutoff_current.set(str(data.get("cutoff_current", "")))
		self.set_cutoff_energy.set(str(data.get("cutoff_energy", "")))
		self.discharge_amp.set(str(data.get("limit_discharge_amp", "")))
		self.discharge_watt.set(str(data.get("limit_discharge_watt", "")))
		self.charge_amp.set(str(data.get("limit_charge_amp", "")))
		self.charge_watt.set(str(data.get("limit_charge_watt", "")))
		self.set_volt.set(str(data.get("limit_setting_volt", "")))
		self.sync_to_controller(is_running=self.running_time)

	def save_setup(self):
		import Filemanager
		cfg = self.get_config_data()
		self.sync_to_controller(is_running=self.running_time)
		Filemanager.save_json(Filemanager.get_required_path("battery_test_profile.json"), cfg)
