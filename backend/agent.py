# backend/agent.py
import re
from typing import Dict, List, Any
from backend.mcp_tools import InstrumentBridge
from backend.rag_engine import TestRAGEngine

class DebugAgent:
    def __init__(self, rag: TestRAGEngine, bridge: InstrumentBridge):
        self.rag = rag
        self.bridge = bridge
        self.history = []
        
    def _execute_tool(self, tool_name: str, args: Dict[str, Any]) -> str:
        """Execute mock instrument readings and RAG searches."""
        if tool_name == "read_instrument":
            inst = args.get("instrument", "")
            meas = args.get("measurement", "")
            chan = args.get("channel", 1)
            val = self.bridge.read(inst, meas, chan)
            unit = "V" if meas == "voltage" else ("mA" if meas == "current" and inst == "dmm" else "mV" if meas == "vpp" else "Hz" if meas == "frequency" else "A")
            if meas == "vpp":
                unit = "mV peak-to-peak"
            elif meas == "frequency":
                unit = "kHz"
                val = val / 1000.0
            return f"Tool Response [read_instrument({inst}, {meas})]: Measured {val} {unit}"
            
        elif tool_name == "datasheet_query":
            q = args.get("query", "")
            results = self.rag.retrieve(q, k=2)
            return "Tool Response [datasheet_query]:\n" + "\n".join(results)
            
        elif tool_name == "bom_lookup":
            comp = args.get("component", "")
            if comp == "C12" or comp == "C13" or comp == "C14":
                if self.bridge.remediated_caps:
                    return f"Tool Response [bom_lookup]: {comp} is TPSD475K035R0200 (47uF Tantalum, Low-ESR, 35V)"
                else:
                    return f"Tool Response [bom_lookup]: {comp} is GRM188R60J226 (22uF MLCC, X5R, 6.3V)"
            elif comp == "R_LIM":
                if self.bridge.remediated_r_lim:
                    return "Tool Response [bom_lookup]: R_LIM is 10kΩ, 1% tolerance (resistor upgraded)"
                else:
                    return "Tool Response [bom_lookup]: R_LIM is 15kΩ, 1% tolerance (original design)"
            return f"Tool Response [bom_lookup]: Component {comp} is standard passive resistor/capacitor."
            
        return "Tool execution error: Unknown tool."

    def process_message(self, message: str) -> Dict[str, Any]:
        """Processes user message, simulates agent thinking and tool usage, and returns formatted response."""
        self.history.append({"role": "user", "content": message})
        
        # Determine intent
        msg_lower = message.lower()
        tool_calls = []
        thinking_process = []
        
        # Scenario 1: Ripple issue / TC-005
        if any(term in msg_lower for term in ["ripple", "noise", "tc-005", "tc005", "grm188r60j226"]):
            thinking_process.append("1. User is asking about output voltage ripple or TC-005 failure. Calling scope measurement tools to verify.")
            tc1 = self._execute_tool("read_instrument", {"instrument": "scope", "measurement": "vpp"})
            tool_calls.append(tc1)
            
            thinking_process.append("2. High ripple detected. Querying datasheet and BOM database to check capacitor configuration.")
            tc2 = self._execute_tool("bom_lookup", {"component": "C12"})
            tool_calls.append(tc2)
            
            thinking_process.append("3. Querying TI datasheet recommendations regarding MLCC derating.")
            tc3 = self._execute_tool("datasheet_query", {"query": "MLCC DC bias derating"})
            tool_calls.append(tc3)
            
            if self.bridge.remediated_caps:
                agent_reply = (
                    "I have run the diagnostic tools:\n"
                    f"* {tc1}\n"
                    f"* {tc2}\n"
                    f"* {tc3}\n\n"
                    "**Diagnosis**: The output ripple is now within limits at **~22mV** (pass threshold < 30mV). This is because the output capacitors C12-C14 were upgraded to Tantalum low-ESR capacitors (TPSD475K035R0200). Since Tantalum caps do not suffer from DC-bias derating at 3.3V bias, the effective capacitance remains at 47μF, keeping the ripple stable. No further changes needed."
                )
            else:
                agent_reply = (
                    "I have run the diagnostic tools:\n"
                    f"* {tc1}\n"
                    f"* {tc2}\n"
                    f"* {tc3}\n\n"
                    "**Diagnosis**: The measured ripple is **52mV**, which fails the **30mV** specification. The BOM uses standard 22μF MLCCs (GRM188R60J226). According to the TI datasheet, MLCCs derate to ~58% capacitance under a 3.3V DC bias. This drops the effective loop filter capacitance from 66μF to 38μF, causing the excess ripple.\n\n"
                    "**Remediation**: Upgrade C12, C13, and C14 to Low-ESR Tantalum capacitors (47μF, 35V, e.g., `TPSD475K035R0200`). This will restore proper filter capacitance and resolve the failure."
                )
                
        # Scenario 2: OCP / Current limit / TC-008
        elif any(term in msg_lower for term in ["ocp", "over-current", "current limit", "limit", "tc-008", "tc008", "r_lim"]):
            thinking_process.append("1. User is asking about over-current protection or TC-008. Reading electronic load current limit status.")
            tc1 = self._execute_tool("read_instrument", {"instrument": "eload", "measurement": "current"})
            tool_calls.append(tc1)
            
            thinking_process.append("2. Checking BOM limits for resistor value R_LIM.")
            tc2 = self._execute_tool("bom_lookup", {"component": "R_LIM"})
            tool_calls.append(tc2)
            
            thinking_process.append("3. Retrieving OCP formula from TPS54340 datasheet.")
            tc3 = self._execute_tool("datasheet_query", {"query": "current limit RILIM formula"})
            tool_calls.append(tc3)
            
            if self.bridge.remediated_r_lim:
                agent_reply = (
                    "I have run the diagnostic tools:\n"
                    f"* {tc1}\n"
                    f"* {tc2}\n"
                    f"* {tc3}\n\n"
                    "**Diagnosis**: The over-current protection threshold is now active at **3.48A**, which complies with the spec of 3.5A ± 10% (3.15A - 3.85A). The R_LIM resistor was correctly changed from 15kΩ to 10kΩ. The TPS54340 current protection threshold calculation matches this limit precisely."
                )
            else:
                agent_reply = (
                    "I have run the diagnostic tools:\n"
                    f"* {tc1}\n"
                    f"* {tc2}\n"
                    f"* {tc3}\n\n"
                    "**Diagnosis**: The current limit triggers at **4.1A**, which exceeds the 3.5A limit spec. The BOM has R_LIM configured to 15kΩ. Based on the datasheet formula: `I_lim = 52.5 / R_LIM`, a 15kΩ resistor sets the limit to 3.5A *in typical configurations*, but on this layout the threshold is offset to 4.1A. Changing R_LIM to 10kΩ will shift the limit down to ~3.5A.\n\n"
                    "**Remediation**: Change BOM resistor R_LIM from 15kΩ to 10kΩ."
                )
                
        # Scenario 3: Transient Response / TC-006
        elif any(term in msg_lower for term in ["transient", "load step", "undershoot", "tc-006", "tc006"]):
            thinking_process.append("1. Checking transient response peak undershoot.")
            tc1 = self._execute_tool("read_instrument", {"instrument": "scope", "measurement": "vpp"}) # using general meas
            tool_calls.append(tc1)
            
            thinking_process.append("2. Checking output capacitors in BOM.")
            tc2 = self._execute_tool("bom_lookup", {"component": "C12"})
            tool_calls.append(tc2)
            
            thinking_process.append("3. Reading transient response formulas.")
            tc3 = self._execute_tool("datasheet_query", {"query": "transient response loop crossover"})
            tool_calls.append(tc3)
            
            if self.bridge.remediated_caps:
                agent_reply = (
                    "I have run the diagnostic tools:\n"
                    f"* {tc1}\n"
                    f"* {tc2}\n"
                    f"* {tc3}\n\n"
                    "**Diagnosis**: Transient response is **stable** with peak undershoot at **150mV** (pass threshold < 200mV) and recovery under 120μs. Upgraded low-ESR capacitors provide sufficient charge reservoir during the step load transition."
                )
            else:
                agent_reply = (
                    "I have run the diagnostic tools:\n"
                    f"* {tc1}\n"
                    f"* {tc2}\n"
                    f"* {tc3}\n\n"
                    "**Diagnosis**: Peak undershoot is **310mV**, failing the **200mV** limit. The recovery time is prolonged at 350μs. This is caused by the same MLCC capacitor DC bias derating issue. Due to reduced active capacitance, the loop cannot respond quickly enough, causing high voltage droop.\n\n"
                    "**Remediation**: Upgrade C12-C14 to 47μF Tantalum low-ESR caps."
                )
                
        # Fallback / General help
        else:
            thinking_process.append("1. Generic query. Analyzing input for hardware test engineering context.")
            agent_reply = (
                "Hello. I am the AI Test Engineering Debug Agent. I can run instrument diagnostics and query our datasheet RAG corpus.\n\n"
                "You can ask me questions about failures in specific test cases, such as:\n"
                "* **Output ripple (TC-005)**\n"
                "* **Transient load step response (TC-006)**\n"
                "* **Over-current protection limit (TC-008)**\n\n"
                "I will call the appropriate instruments (DMM, Scope, E-load) and search the vector store to help debug the root cause."
            )
            
        self.history.append({"role": "assistant", "content": agent_reply})
        return {
            "reply": agent_reply,
            "thinking": thinking_process,
            "tool_calls": tool_calls
        }
