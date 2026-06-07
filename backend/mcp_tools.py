# backend/mcp_tools.py
import math
import random
import os
from PIL import Image, ImageDraw, ImageFont

class InstrumentBridge:
    def __init__(self):
        # State: has the design been remediated?
        self.remediated_caps = False    # Whether caps are upgraded to Tantalum
        self.remediated_r_lim = False   # Whether R_LIM resistor is changed to 10k
        
    def read(self, instrument: str, measurement: str, channel: int = 1) -> float:
        instrument = instrument.lower()
        measurement = measurement.lower()
        
        if instrument == "dmm":
            if measurement == "voltage":
                if channel == 1: # 3.3V rail
                    return round(3.315 + random.uniform(-0.002, 0.002), 4)
                elif channel == 2: # 5V rail
                    return round(4.992 + random.uniform(-0.003, 0.003), 4)
                else: # Input voltage (12V)
                    return round(12.01 + random.uniform(-0.05, 0.05), 4)
            elif measurement == "current":
                return round(0.05 + random.uniform(-0.01, 0.01), 4)
                
        elif instrument == "scope":
            if measurement == "voltage":
                return round(3.315, 3)
            elif measurement == "vpp": # Output ripple measurement
                if self.remediated_caps:
                    return round(21.8 + random.uniform(-0.5, 0.5), 1) # ~22mV (Pass)
                else:
                    return round(51.6 + random.uniform(-1.0, 1.0), 1) # ~52mV (Fail)
            elif measurement == "frequency":
                return round(400000.0 + random.uniform(-500, 500), 1) # ~400kHz
                
        elif instrument == "eload":
            if measurement == "current":
                return round(1.5, 3)
            elif measurement == "voltage":
                return round(3.29, 3)
                
        return 0.0

    def generate_waveform_image(self, test_id: str, output_path: str) -> str:
        """Generates a beautiful simulated oscilloscope screenshot (PNG)."""
        width, height = 640, 480
        img = Image.new("RGB", (width, height), "#0d1117")
        draw = ImageDraw.Draw(img)
        
        # Draw grid
        grid_color = "#1f242c"
        for x in range(0, width, 40):
            draw.line([(x, 0), (x, height)], fill=grid_color)
        for y in range(0, height, 40):
            draw.line([(0, y), (width, y)], fill=grid_color)
            
        # Draw center axes
        axis_color = "#38444d"
        draw.line([(width // 2, 0), (width // 2, height)], fill=axis_color, width=2)
        draw.line([(0, height // 2), (width // 2, height // 2)], fill=axis_color, width=2)
        
        # Parameters depending on test_id and remediation state
        points = []
        color = "#00d4ff" # Scope yellow/cyan trace
        title = ""
        param_text = ""
        
        if test_id == "TC-001": # Power-On Sequence
            title = "TC-001: Power-On (CH1: EN logic, CH2: VOUT)"
            # Draw EN logic line (yellow) and VOUT ramp (cyan)
            for x in range(width):
                # EN channel (Yellow)
                en_y = 360 if x < 100 else 160
                draw.point((x, en_y), fill="#f59e0b")
                # VOUT channel (Cyan)
                if x < 100:
                    vout_y = 400
                elif x < 300:
                    # ramp up
                    vout_y = 400 - int((x - 100) * 1.2)
                else:
                    vout_y = 160
                draw.point((x, vout_y), fill="#00d4ff")
            param_text = "CH1: EN (5V/div) | CH2: VOUT (1V/div) | Rise Time: 2.4ms"
            
        elif test_id == "TC-005": # Ripple Measurement
            title = "TC-005: 3.3V Output Ripple (AC Coupled)"
            ripple_amp = 15 if self.remediated_caps else 40 # Fail has larger ripple
            for x in range(width):
                # High frequency ripple with some switching spikes
                rad = (x / width) * 20 * math.pi
                spike = 10 * math.sin(rad * 4) if (x % 32 == 0) else 0
                y = height // 2 + int(ripple_amp * math.sin(rad) + spike)
                points.append((x, y))
            draw.line(points, fill=color, width=2)
            vpp_val = "22mV" if self.remediated_caps else "52mV"
            param_text = f"CH1: VOUT_AC (10mV/div) | Freq: 400.3 kHz | Vpp: {vpp_val}"
            
        elif test_id == "TC-006": # Transient Response
            title = "TC-006: Transient Response (0A -> 1.5A load step)"
            undershoot = 50 if self.remediated_caps else 120 # Fail has larger drop
            for x in range(width):
                if x < 150:
                    y = height // 2 - 40
                elif x < 350:
                    # step down with decay
                    t = x - 150
                    decay = math.exp(-t / 40.0)
                    y = height // 2 + 30 - int(undershoot * decay * math.cos(t * 0.1))
                else:
                    y = height // 2 - 40
                points.append((x, y))
            draw.line(points, fill=color, width=2)
            und_val = "150mV" if self.remediated_caps else "310mV"
            param_text = f"CH1: VOUT (50mV/div) | Time: 200us/div | Undershoot: {und_val}"
            
        else: # Standard DC flat trace
            title = f"Test Trace - {test_id}"
            for x in range(width):
                draw.point((x, height // 2), fill=color)
            param_text = "CH1: DC | 1V/div"
            
        # Draw UI overlay text on image
        # Using default font or drawing basic shapes for letters if fonts fail
        # To be safe, we'll draw simple label blocks
        draw.rectangle([(10, 10), (width - 10, 35)], fill="#181c22")
        draw.text((20, 15), title, fill="#e8edf5")
        
        draw.rectangle([(10, height - 35), (width - 10, height - 10)], fill="#181c22")
        draw.text((20, height - 30), param_text, fill="#e8edf5")
        
        # Save image
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        img.save(output_path)
        return output_path
