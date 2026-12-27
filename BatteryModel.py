import json
import math
import time
from canbusprotocal_niuera import CanbusProtocol

class BatteryModel:
    def __init__(self, battery_page=None):
        self.canprotocal = CanbusProtocol()
        self.battery_page = battery_page
    #Initialization from JSON file(gui)
        self.capacity = 0.0
        self.parallel = 1
        self.series = 1
        self.full_voltage_v = 0.0
        self.empty_voltage_v = 0.0
        self.init_soc_pct = 0
        self.inner_resistance_mohm = 0.0
    # Curve parameters(gui)
        self.fullchrgvolt_val = 0.0
        self.expovolt_val = 0.0
        self.expo_ah_val = 0.0
        self.nomvolt_val = 0.0
        self.nom_ah_val = 0.0
        self.ref_current_val = 0.0
    #thevenin parameters(gui)
        self.R1_mohm = 0.0
        self.C1_f = 0.0
        self.R0_mohm = 0.0
    #Sheperd model for cell (cal)
        self.sheperd_a = 0.0
        self.sheperd_b = 0.0
        self.sheperd_k = 0.0
        self.sheperd_e0 = 0.0
    #Calculation Pack(cal)
        self.capacity_pack = 0
        self.full_voltage_v_pack = 0.0
        self.empty_voltage_v_pack = 0.0
        self.inner_resistance_mohm_pack = 0.0
        self.sheprd_a_pack = 0.0
        self.sheprd_b_pack = 0.0
        self.sheprd_k_pack = 0.0
        self.sheprd_e0_pack = 0.0
        self.R1_mohm_pack = 0.0
        self.C1_f_pack = 0.0
        self.R0_mohm_pack = 0.0
    #calculation for time constant(cal)
        self.tau = 0.0
    #initial condition for pack(cal)
        self.init_Qrem = 0
        self.init_it = 0
        self.init_Vrc_pack = 0.0
        self.init_Vocv_pack = 0.0
        self.init_Vset_pack = 0.0
    #Initial Real Time for pack(cal)
        self.previous_time = None
    #Real time calculation for pack(cal)
        self.capacity_removed_it = 0.0
        self.capacity_pack_remaining_Qrem = 0.0
        self.soc_pct = 0.0
        self.Vocv_pack = 0.0
        self.Vrc_pack = 0.0
        self.Vset_pack = 0.0
        self.eta_c = 0.99  # Charging efficiency
        self.alpha = 0.0
        #self.Vrc_pack = 0.0
        #self.init_voc_v = 0.0
        #self.init_cap_ah = 0.0
        # Cell
        # Protection
        #self.soc_high_pct = 0
        #self.soc_low_pct = 0
        #self.charge_current_max_a = 0.0
        #self.discharge_current_max_a = 0.0

    @property
    def battery_dict(self):
        return {
            #initialization
            "Ah": float(self.capacity),
            "Parallel": int(self.parallel),
            "Series": int(self.series),
            "Full_Volt": float(self.full_voltage_v),
            "Empty_Volt": float(self.empty_voltage_v),
            "Init_SOC_pct": int(self.init_soc_pct),
            "Inner_Resistance_mohm": float(self.inner_resistance_mohm),
            #sheperd model
            "Full_Charge_Voltage": float(self.fullchrgvolt_val),
            "Exponential_Zone_Voltage": float(self.expovolt_val),
            "Exponential_Zone_Ah": float(self.expo_ah_val),
            "Nominal_Voltage": float(self.nomvolt_val),
            "Nominal_Ah": float(self.nom_ah_val),
            "Reference_Current": float(self.ref_current_val),
            #thevenin parameters
            "Thevenin_R1_mohm": float(self.R1_mohm),
            "Thevenin_C1_f": float(self.C1_f),
            "Thevenin_R0_mohm": float(self.R0_mohm),
            #protection
            #"SOC_High_pct": int(self.soc_high_pct),
            #"SOC_Low_pct": int(self.soc_low_pct),
            #"Charge_Current_Max_A": float(self.charge_current_max_a),
            #"Discharge_Current_Max_A": float(self.discharge_current_max_a),
            #init
            #"Init_VOC_V": float(self.init_voc_v),
            #"Init_Cap_Ah": float(self.init_cap_ah),
            
        }
    def readnget_battery_prm(self, file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
                print(f"Successfully read battery parameters from {file_path}")

            self.capacity = float(data["capacity"])
            self.parallel = int(data["parallel"])
            self.series = int(data["series"])
            self.full_voltage_v = float(data["full_voltage_v"])
            self.empty_voltage_v = float(data["empty_voltage_v"])
            self.init_soc_pct = int(data["init_soc_pct"])
            self.inner_resistance_mohm = float(data["inner_resistance_mohm"])
            self.fullchrgvolt_val = float(data["full_charge_voltage_v"])
            self.expovolt_val = float(data["exponential_zone_voltage_v"])
            self.expo_ah_val = float(data["exponential_zone_discharge_capacity_ah"])
            self.nomvolt_val = float(data["nominal_voltage_v"])
            self.nom_ah_val = float(data["nominal_discharge_capacity_ah"])
            self.ref_current_val = float(data["reference_current_a"])
            self.R1_mohm = float(data["thevenin_r1_mohm"])
            self.C1_f = float(data["thevenin_c1_f"])
            self.R0_mohm = float(data["thevenin_r0_mohm"])
            #self.soc_high_pct = int(data["soc_high_pct"])
            #self.soc_low_pct = int(data["soc_low_pct"])
            #self.charge_current_max_a = float
            # (data["charge_current_max_a"])
            #self.discharge_current_max_a = float(data["discharge_current_max_a"])
            #self.init_voc_v = float(data["init_voc_v"])
            #self.init_cap_ah = float(data["init_cap_ah"])
            
            print(self.battery_dict)
            return self.battery_dict

        except FileNotFoundError:
            print(f"Error: ไม่พบไฟล์ที่ {file_path}")
            return None
        except json.JSONDecodeError as e:
            print(f"Error: รูปแบบไฟล์ JSON ไม่ถูกต้อง ({e})")
            return None
        except KeyError as e:
            print(f"Error: ไม่พบคีย์ {e} ในไฟล์ JSON")
            return None
        except (ValueError, TypeError) as e:
            print(f"Error: ค่าในไฟล์ JSON แปลงเป็นตัวเลขไม่ได้ ({e})")
            return None
        except Exception as e:
            print(f"Error reading battery parameters: {e}")
            return None
    def Validate_battery_prm(self):
        if self.capacity <= 0:
            raise ValueError("Capacity must be greater than 0")

        if self.series < 1:
            raise ValueError("Series must be at least 1")

        if self.parallel < 1:
            raise ValueError("Parallel must be at least 1")

        if not 0.5 <= self.init_soc_pct <= 100:
            raise ValueError("Initial SOC must be between 0.5 and 100%")

        if not 0 < self.expo_ah_val < self.nom_ah_val < self.capacity:
            raise ValueError("Invalid discharge curve capacity")

        if not self.full_voltage_v > self.empty_voltage_v > 0:
            raise ValueError("Invalid battery voltage range")

        if not self.fullchrgvolt_val >= self.expovolt_val >= self.nomvolt_val > 0:
            raise ValueError("Invalid discharge curve voltage")

        if self.inner_resistance_mohm < 0:
            raise ValueError("Inner resistance cannot be negative")

        if self.R0_mohm < 0:
            raise ValueError("R0 cannot be negative")

        if self.R1_mohm <= 0:
            raise ValueError("R1 must be greater than 0")

        if self.C1_f <= 0:
            raise ValueError("C1 must be greater than 0")

        if not 0 < self.eta_c <= 1:
            raise ValueError("Invalid charging efficiency")

        return True
    def Sheperd_cal(self):
        try:
            self.sheperd_a = self.fullchrgvolt_val - self.expovolt_val
            self.sheperd_b = 3 / self.expo_ah_val
            self.sheperd_k = (self.fullchrgvolt_val - self.nomvolt_val + (self.sheperd_a * (math.exp(-self.sheperd_b * self.nom_ah_val) -  1)))*(self.capacity - self.nom_ah_val) / self.nom_ah_val
            self.sheperd_e0 = self.fullchrgvolt_val + self.sheperd_k + (self.inner_resistance_mohm * self.ref_current_val / 1000) - self.sheperd_a
        except Exception as e:
            print(f"Error calculating Shepherd model parameters: {e}")
    def Cal_pack_prm(self):
        try:
            self.capacity_pack = self.parallel * self.capacity
            self.full_voltage_v_pack = self.series * self.full_voltage_v
            self.empty_voltage_v_pack = self.series * self.empty_voltage_v
            self.inner_resistance_mohm_pack = self.series * self.inner_resistance_mohm / self.parallel
            self.sheprd_a_pack = self.sheperd_a * self.series
            self.sheprd_b_pack = self.sheperd_b / self.parallel
            self.sheprd_k_pack = self.sheperd_k * self.series
            self.sheprd_e0_pack = self.sheperd_e0 * self.series
            self.R1_mohm_pack = self.R1_mohm * self.series / self.parallel
            self.C1_f_pack = self.C1_f * self.parallel / self.series
            self.R0_mohm_pack = self.R0_mohm * self.series / self.parallel
        except Exception as e:
            print(f"Error calculating initial parameters: {e}")
    def Cal_time_costant_pack(self):
        try:
            self.tau = self.R1_mohm_pack * self.C1_f_pack / 1000
        except Exception as e:
            print(f"Error calculating time constant: {e}")
    def Cal_init_condition_pack(self):
        try:
            self.init_Vrc_pack = 0.0
            self.init_Qrem = self.capacity_pack * self.init_soc_pct / 100
            self.init_it = self.capacity_pack - self.init_Qrem
            self.init_Vocv_pack = (
                self.sheprd_e0_pack 
                - (self.sheprd_k_pack * self.capacity_pack / (self.capacity_pack - self.init_it)) 
                + self.sheprd_a_pack * math.exp(-self.sheprd_b_pack * self.init_it))
            self.init_Vset_pack =  self.init_Vocv_pack
        except Exception as e:
            print(f"Error calculating initial conditions: {e}")
    def Init_realtime_pack(self):#เรียกครั้งแรกตอนเริ่มโปรแกรม
        try:
            self.capacity_removed_it = self.init_it
            self.capacity_pack_remaining_Qrem = self.init_Qrem
            self.soc_pct = self.init_soc_pct
            self.Vocv_pack = self.init_Vocv_pack
            self.Vrc_pack = self.init_Vrc_pack
            self.Vset_pack = self.init_Vset_pack
            
            # Initialize time
            self.previous_time = time.monotonic()
        except Exception as e:
            print(f"Error initializing real-time pack parameters: {e}")
    def Cal_realtime_pack(self, current_a):
        try:
            # Calculate time step
            if self.previous_time is None:
                raise RuntimeError("Battery Model is not initialized")

            current_time = time.monotonic()
            dt_s = current_time - self.previous_time
            self.previous_time = current_time
            #Coulomb Counting
            if current_a > 0:
                self.capacity_removed_it += current_a * dt_s / 3600

            elif current_a < 0:
                self.capacity_removed_it -= self.eta_c * abs(current_a) * dt_s / 3600
            else:
                # Rest
                pass
            self.capacity_removed_it = max(
                0.0, min(self.capacity_removed_it, 0.995 * self.capacity_pack)
            )
            self.capacity_pack_remaining_Qrem = self.capacity_pack - self.capacity_removed_it
            self.soc_pct = self.capacity_pack_remaining_Qrem / self.capacity_pack * 100
            self.Vocv_pack = (
                self.sheprd_e0_pack
                - (self.sheprd_k_pack * self.capacity_pack / self.capacity_pack_remaining_Qrem)
                + self.sheprd_a_pack * math.exp(-self.sheprd_b_pack * self.capacity_removed_it)
            )
            self.alpha = math.exp(-dt_s / self.tau)
            self.Vrc_pack = (
                self.alpha * self.Vrc_pack
                + (self.R1_mohm_pack / 1000) * (1 - self.alpha) * current_a
            )
            self.Vset_pack = (
                self.Vocv_pack
                - current_a * (self.R0_mohm_pack / 1000)
                - self.Vrc_pack
            )
            self.Vset_pack = self.Limit_voltage_pack(self.Vset_pack)
        except Exception as e:
            print(f"Error calculating real-time pack parameters: {e}")
            
    def Limit_voltage_pack(self, voltage):
        if self.voltage_min_pack > self.voltage_max_pack:
            raise ValueError("Invalid pack voltage limits")
        return max(
            self.voltage_min_pack,
            min(voltage, self.voltage_max_pack)
        )
    def complete_battery_model(self, file_path):
        if self.readnget_battery_prm(file_path) is None:
            raise ValueError("Failed to load battery parameters")
        self.Validate_battery_prm()
        self.Sheperd_cal()
        self.Cal_pack_prm()
        self.Cal_time_costant_pack()
        self.Cal_init_condition_pack()
        self.Init_realtime_pack()
#if __name__ == "__main__":     
    #Battery = BatteryModel()
    #Battery.readnget_battery_prm(r"C:\Users\nutta\OneDrive\เดสก์ท็อป\ARM\year 3.2\CAN BUS\FinalProject_KMUTNB\ถ่านตรากบ.json")
    