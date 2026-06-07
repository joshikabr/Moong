# backend/rag_engine.py
import os
import re
import json
from pathlib import Path

# Built-in high-quality corpus for TPS54340 and hardware testing standard
PRELOADED_CORPUS = [
    {
        "source": "TPS54340 Datasheet §7.3.2",
        "text": "TPS54340 is a 42-V, 3.5-A, step-down regulator with an integrated high-side MOSFET. The over-current protection (OCP) threshold is set by the RILIM resistor on pin 1. The current limit threshold can be calculated using the formula: I_lim (A) = 52.5 / R_LIM (kΩ). For a target current limit of 3.5A, the required R_LIM is 15 kΩ. If R_LIM is 10 kΩ, the current limit is approximately 5.25A."
    },
    {
        "source": "TPS54340 Datasheet §7.5",
        "text": "Under-Voltage Lockout (UVLO). The TPS54340 has an internal UVLO threshold. The turn-on threshold is 6.0 V typical on the VIN pin. The output turns off and UVLO is triggered when VIN falls below 5.5 V typical. The EN pin can be used to adjust the UVLO thresholds using a resistor divider from VIN to EN."
    },
    {
        "source": "TI Application Note SLVA477 §3.1",
        "text": "Designing a buck converter: Output capacitor selection. Ceramic capacitors (MLCC) exhibit DC bias derating. At 3.3V DC bias, a nominal 22μF, 6.3V X5R MLCC (e.g., GRM188R60J226) derates significantly, dropping in effective capacitance to approximately 12.8μF (58% of nominal). This reduction in capacitance increases output ripple voltage: ΔV_out = ΔI_L / (8 * f_sw * C_out) + ESR * ΔI_L."
    },
    {
        "source": "TI Application Note SLVA477 §4.2",
        "text": "Transient response in Buck Converters. Load transient response recovery time t_rec is dictated by loop crossover frequency and output capacitance. The target recovery time for a 50% load step (0A to 1.5A) at 1A/μs slew rate is under 200μs. Maximum voltage deviation (undershoot) should not exceed 200mV. If C_out derates, the transient undershoot increases and recovery time prolongs, leading to potential secondary oscillations."
    },
    {
        "source": "IPC-A-600 Rev J §5.1.2",
        "text": "Acceptability of Printed Boards. Class 2 electronic assemblies require ripple voltage on regulated power lines to remain within design margins to prevent high-frequency noise injection into digital ICs. Typically, 3.3V rails require Vpp < 30mV ripple. Power-on rise time must be monotonic and stable within 10ms of the enable signal assertion."
    },
    {
        "source": "TPS54340 Datasheet §6.5",
        "text": "The feedback pin reference voltage V_ref is 0.8 V ± 1%. Output voltage V_out is set by a resistor divider R1 (upper) and R2 (lower) connected to FB: V_out = V_ref * (1 + R1 / R2). The typical values are R1 = 100 kΩ and R2 = 32.4 kΩ for a 3.3V output. Using 1% tolerance resistors is critical to maintain V_out within acceptable accuracy bounds."
    }
]

class LocalTFIDFRetriever:
    """A light-weight, dependency-free text search engine using TF-IDF-like word scoring."""
    def __init__(self):
        self.documents = []
        
    def add_document(self, text: str, source: str):
        self.documents.append({"text": text, "source": source})
        
    def _tokenize(self, text: str) -> list[str]:
        # Lowercase and split by non-word characters
        return re.findall(r'[a-zA-Z0-9_]+', text.lower())
        
    def retrieve(self, query: str, k: int = 3) -> list[dict]:
        query_tokens = set(self._tokenize(query))
        if not query_tokens:
            return self.documents[:k]
            
        scores = []
        for doc in self.documents:
            doc_tokens = self._tokenize(doc["text"])
            # Calculate overlapping tokens score
            overlap = query_tokens.intersection(doc_tokens)
            # Simple TF score: count of occurrences
            score = 0
            for token in overlap:
                # Count frequency in doc
                score += doc_tokens.count(token)
            scores.append((score, doc))
            
        # Sort descending by score
        scores.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scores[:k]]

class TestRAGEngine:
    def __init__(self, use_real_llm: bool = False):
        self.use_real_llm = use_real_llm
        self.retriever = LocalTFIDFRetriever()
        
        # Load preloaded knowledge
        for item in PRELOADED_CORPUS:
            self.retriever.add_document(item["text"], item["source"])
            
    def ingest_document(self, text: str, filename: str):
        # Chunk text by double newlines or sentences
        chunks = re.split(r'\n\n|\.\s+', text)
        for i, chunk in enumerate(chunks):
            chunk = chunk.strip()
            if len(chunk) > 20:
                self.retriever.add_document(chunk, f"{filename} (Chunk {i+1})")
                
    def retrieve(self, query: str, k: int = 3) -> list[str]:
        results = self.retriever.retrieve(query, k=k)
        formatted = []
        for r in results:
            formatted.append(f"[{r['source']}] {r['text']}")
        return formatted

    def parse_schematic_vision_mock(self, filename: str) -> dict:
        """Mock vision response for uploaded schematic image/PDF."""
        return {
            "nets": ["VIN", "VOUT_3V3", "VOUT_5V", "SW", "BOOT", "COMP", "FB", "EN", "GND"],
            "components": [
                {"ref": "U1", "type": "TPS54340 Buck Regulator"},
                {"ref": "Q1", "type": "Integrated High-Side N-Ch MOSFET"},
                {"ref": "L1", "type": "4.7uH Power Inductor"},
                {"ref": "C12", "type": "22uF 6.3V MLCC Output Cap"},
                {"ref": "C13", "type": "22uF 6.3V MLCC Output Cap"},
                {"ref": "C14", "type": "22uF 6.3V MLCC Output Cap"},
                {"ref": "R1", "type": "100k 1% FB Resistor"},
                {"ref": "R2", "type": "32.4k 1% FB Resistor"},
                {"ref": "R_LIM", "type": "15k 1% Current Limit Resistor (OCP)"}
            ],
            "power_nets": ["VIN", "VOUT_3V3", "VOUT_5V"]
        }
