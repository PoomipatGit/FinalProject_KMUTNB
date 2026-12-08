import json

class BatteryModel:
    def __init__(self, battery_page=None):
        self.battery_page = battery_page
    @property
    def battery_dict(self):
        return {
            #AH ,Volt
            "Ah": float(self.capacity_ah),
            "Full_Volt": float(self.full_voltage_v),
            "Empty_Volt": float(self.empty_voltage_v),
            #cell
            "Parallel": int(self.parallel),
            "Series": int(self.series),
            "Inner_Resistance_mohm": float(self.inner_resistance_mohm),
            #protection
            "SOC_High_pct": int(self.soc_high_pct),
            "SOC_Low_pct": int(self.soc_low_pct),
            "Charge_Current_Max_A": float(self.charge_current_max_a),
            "Discharge_Current_Max_A": float(self.discharge_current_max_a),
            #init
            "Init_SOC_pct": int(self.init_soc_pct),
            "Init_VOC_V": float(self.init_voc_v),
            "Init_Cap_Ah": float(self.init_cap_ah),
            "Full_Charge_Voltage": float(self.fullchrgvolt_val),
            "Full_Charge_Ah": float(self.fullchrg_ah_val),
            "Exponential_Zone_Voltage": float(self.expovolt_val),
            "Exponential_Zone_Ah": float(self.expo_ah_val),
            "Nominal_Voltage": float(self.nomvolt_val),
            "Nominal_Ah": float(self.nom_ah_val)
        }
    def readnget_battery_prm(self, file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
                print(f"Successfully read battery parameters from {file_path}")

            self.capacity_ah = float(data["capacity_ah"])
            self.full_voltage_v = float(data["full_voltage_v"])
            self.empty_voltage_v = float(data["empty_voltage_v"])
            self.parallel = int(data["parallel"])
            self.series = int(data["series"])
            self.inner_resistance_mohm = float(data["inner_resistance_mohm"])
            self.soc_high_pct = int(data["soc_high_pct"])
            self.soc_low_pct = int(data["soc_low_pct"])
            self.charge_current_max_a = float(data["charge_current_max_a"])
            self.discharge_current_max_a = float(data["discharge_current_max_a"])
            self.init_soc_pct = int(data["init_soc_pct"])
            self.init_voc_v = float(data["init_voc_v"])
            self.init_cap_ah = float(data["init_cap_ah"])

            self.fullchrgvolt_val = float(data["full_charge_voltage_v"])
            self.fullchrg_ah_val = float(data["full_charge_discharge_capacity_ah"])
            self.expovolt_val = float(data["exponential_zone_voltage_v"])
            self.expo_ah_val = float(data["exponential_zone_discharge_capacity_ah"])
            self.nomvolt_val = float(data["nominal_voltage_v"])
            self.nom_ah_val = float(data["nominal_discharge_capacity_ah"])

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
        
        
#if __name__ == "__main__":     
    #Battery = BatteryModel()
    #Battery.readnget_battery_prm(r"C:\Users\nutta\OneDrive\เดสก์ท็อป\ARM\year 3.2\CAN BUS\FinalProject_KMUTNB\ถ่านตรากบ.json")