# backend/main.py
import os
import shutil
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

from backend.mcp_tools import InstrumentBridge
from backend.rag_engine import TestRAGEngine
from backend.planner import AITestPlanner
from backend.agent import DebugAgent
from backend.reporter import PDFReportGenerator

app = FastAPI(title="AI-Augmented Hardware Test System API")

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Setup directories
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "backend", "static")
WAVEFORMS_DIR = os.path.join(STATIC_DIR, "waveforms")
os.makedirs(WAVEFORMS_DIR, exist_ok=True)

# Instantiate singletons
bridge = InstrumentBridge()
rag = TestRAGEngine()
planner = AITestPlanner(rag)
agent = DebugAgent(rag, bridge)

# Execution history store
test_execution_results = {
    "TC-001": {"id": "TC-001", "name": "Power-On Sequence Validation", "category": "Sequencing", "status": "PENDING", "measured": "N/A"},
    "TC-002": {"id": "TC-002", "name": "3.3V DC Accuracy at No-Load", "category": "DC Accuracy", "status": "PENDING", "measured": "N/A"},
    "TC-003": {"id": "TC-003", "name": "5.0V DC Accuracy at No-Load", "category": "DC Accuracy", "status": "PENDING", "measured": "N/A"},
    "TC-004": {"id": "TC-004", "name": "Load Regulation — 3.3V Rail", "category": "Regulation", "status": "PENDING", "measured": "N/A"},
    "TC-005": {"id": "TC-005", "name": "Output Ripple — 3.3V @ Full Load", "category": "Ripple", "status": "PENDING", "measured": "N/A"},
    "TC-006": {"id": "TC-006", "name": "Transient Response — 50% Load Step", "category": "Transient", "status": "PENDING", "measured": "N/A"},
    "TC-007": {"id": "TC-007", "name": "Conversion Efficiency @ Full Load", "category": "Efficiency", "status": "PENDING", "measured": "N/A"},
    "TC-008": {"id": "TC-008", "name": "Over-Current Protection Threshold", "category": "Protection", "status": "PENDING", "measured": "N/A"},
    "TC-009": {"id": "TC-009", "name": "Under-Voltage Lockout (UVLO)", "category": "Protection", "status": "PENDING", "measured": "N/A"},
    "TC-010": {"id": "TC-010", "name": "Thermal Runaway Test", "category": "Thermal", "status": "PENDING", "measured": "N/A"},
}

# Add auxiliary test cases to the history store to match the 24 plan items
for i in range(11, 25):
    t_id = f"TC-0{i}" if i < 10 else f"TC-0{i}"
    test_execution_results[t_id] = {
        "id": t_id,
        "name": f"Auxiliary Test TC-0{i}: Power Performance Parameter {i}",
        "category": "Auxiliary",
        "status": "PENDING",
        "measured": "N/A"
    }

class ChatRequest(BaseModel):
    message: str

class RemediationRequest(BaseModel):
    target: str # 'caps' or 'r_lim'

@app.get("/api/survey")
def get_survey():
    return {
        "recommended": [
            {
                "name": "Flux Copilot",
                "vendor": "flux.ai",
                "status": "Primary",
                "desc": "AI-native PCB design and test assistant. Provides schematic-aware test point identification, netlist-driven procedure generation, and natural language queries over board context. Best-in-class for hardware-specific LLM integration.",
                "scores": {"plan": 9.0, "hw": 8.0, "llm": 9.5}
            },
            {
                "name": "LangChain + FAISS",
                "vendor": "langchain.com (OSS)",
                "status": "RAG Layer",
                "desc": "Open-source RAG framework for indexing datasheets, component errata, IPC standards, and historical test reports. Enables grounded test plan generation with cited references — critical for hardware compliance contexts.",
                "scores": {"plan": 7.5, "hw": 4.0, "llm": 8.5}
            },
            {
                "name": "Claude 3.5 Sonnet",
                "vendor": "Anthropic API",
                "status": "Core LLM",
                "desc": "Best multimodal reasoning for hardware contexts — can read schematic screenshots, interpret waveform captures, and generate structured test procedures. Excels at long-context analysis of full board documentation packages.",
                "scores": {"plan": 9.5, "hw": 3.0, "llm": 10.0}
            }
        ],
        "alternatives": [
            {"name": "Siemens Polarion AI", "vendor": "siemens.com", "status": "Enterprise", "desc": "Full ALM platform with AI-assisted test case generation. Proprietary and costly.", "tags": ["ALM", "Requirements", "$$$$"]},
            {"name": "GitHub Copilot", "vendor": "github.com", "status": "Partial", "desc": "Useful for generating Python test scripts but lacks hardware schema understanding.", "tags": ["Code Gen", "No HW", "IDE-only"]},
            {"name": "NI TestStand + AI", "vendor": "ni.com", "status": "Execution Only", "desc": "Industry standard execution engine with a shallow AI plug-in layer.", "tags": ["GPIB/USB", "Execution", "Rules-based"]}
        ]
    }

@app.get("/api/pilot")
def get_pilot():
    return {
        "name": "DC-DC Synchronous Buck Converter Card",
        "controller": "TI TPS54340",
        "specs": {
            "vin": "12V DC (±5%)",
            "vout_1": "3.3V @ 3A",
            "vout_2": "5.0V @ 2A",
            "fsw": "400 kHz",
            "efficiency": "> 90% @ full load"
        },
        "ingested_docs": [
            {"name": "TPS54340 Datasheet", "type": "DATASHEET", "pages": 68, "status": "100%"},
            {"name": "IPC-A-600 Rev J", "type": "STANDARD", "pages": 180, "status": "100%"},
            {"name": "SLVA477 Buck Design", "type": "APP NOTE", "pages": 12, "status": "100%"},
            {"name": "Board Schematic PDF", "type": "SCHEMATIC", "pages": 2, "status": "100%"},
            {"name": "Bill of Materials CSV", "type": "BOM", "pages": 1, "status": "100%"}
        ]
    }

@app.get("/api/testplan")
def get_test_plan():
    return planner.get_test_plan()

@app.post("/api/files/upload")
async def upload_file(file: UploadFile = File(...), doc_type: str = Form(...)):
    # Simulates uploading and ingesting files into RAG
    contents = await file.read()
    text = contents.decode("utf-8", errors="ignore")
    rag.ingest_document(text, file.filename)
    return {
        "filename": file.filename,
        "type": doc_type,
        "status": "Success",
        "chunks_indexed": len(text) // 500 + 1
    }

@app.get("/api/signals")
def get_signals():
    # Signal lists and FMEA
    return {
        "critical_signals": [
            {"name": "SW (Switching Node)", "meta": "U1 pin 8 -> L1 -> Output", "status": "Monitor", "level": "danger"},
            {"name": "VOUT_3V3", "meta": "L1 output -> C12-C14", "status": "Monitor", "level": "danger"},
            {"name": "VOUT_5V", "meta": "Separate regulation loop", "status": "Monitor", "level": "danger"},
            {"name": "BOOT (Bootstrap)", "meta": "U1 pin 3 -> C_boot -> SW", "status": "Watch", "level": "warn"},
            {"name": "COMP (Compensation)", "meta": "U1 pin 5 -> R9/C17 network", "status": "Watch", "level": "warn"},
            {"name": "FB (Feedback)", "meta": "Voltage divider R1/R2 -> U1 pin 4", "status": "Watch", "level": "warn"},
            {"name": "EN (Enable)", "meta": "Logic input, U1 pin 2", "status": "Check", "level": "ok"}
        ],
        "failure_risks": [
            {"name": "Output Capacitor Bank (C12-C14)", "score": 87, "level": "danger"},
            {"name": "Inductor L1 (saturation risk)", "score": 72, "level": "warn"},
            {"name": "High-Side MOSFET Q1", "score": 68, "level": "warn"},
            {"name": "Feedback Divider R1/R2 tolerance", "score": 55, "level": "warn"},
            {"name": "Controller IC TPS54340", "score": 32, "level": "ok"},
            {"name": "Input Capacitor C1-C4", "score": 28, "level": "ok"}
        ],
        "fmea": [
            {"comp": "C12 (MLCC 22uF)", "mode": "DC bias derating -> C loss", "effect": "Excess ripple, poor transient", "test": "TC-005, TC-006", "severity": "High"},
            {"comp": "L1 (4.7uH)", "mode": "Saturation at high current", "effect": "Inductance drop -> runaway", "test": "TC-008", "severity": "High"},
            {"comp": "Q1 (High-side FET)", "mode": "Gate drive voltage issues", "effect": "Slow turn-on -> thermal risk", "test": "TC-001, TC-010", "severity": "High"},
            {"comp": "R1/R2 (1% tol.)", "mode": "Tolerance stack -> Vout offset", "effect": "Vout out of spec limit", "test": "TC-002, TC-003", "severity": "Medium"}
        ]
    }

@app.post("/api/debug/remediate")
def remediate_design(req: RemediationRequest):
    if req.target == "caps":
        bridge.remediated_caps = True
        # Mark related test cases ready for re-run
        test_execution_results["TC-005"]["status"] = "PENDING"
        test_execution_results["TC-006"]["status"] = "PENDING"
        return {"status": "Success", "message": "Output capacitors upgraded to Low-ESR Tantalums."}
    elif req.target == "r_lim":
        bridge.remediated_r_lim = True
        test_execution_results["TC-008"]["status"] = "PENDING"
        return {"status": "Success", "message": "R_LIM resistor changed to 10kΩ."}
    raise HTTPException(status_code=400, detail="Invalid remediation target")

@app.post("/api/debug/execute/{test_id}")
def execute_test(test_id: str):
    if test_id not in test_execution_results:
        raise HTTPException(status_code=404, detail="Test case not found")
        
    # Generate oscilloscope screenshot
    img_filename = f"{test_id}.png"
    img_path = os.path.join(WAVEFORMS_DIR, img_filename)
    bridge.generate_waveform_image(test_id, img_path)
    
    # Calculate simulated outcomes based on test and remediation state
    status = "PASS"
    measured = "N/A"
    
    if test_id == "TC-001":
        measured = "Monotonic rise, delay = 2.4 ms"
    elif test_id == "TC-002":
        measured = f"{bridge.read('dmm', 'voltage', 1)} V"
    elif test_id == "TC-003":
        measured = f"{bridge.read('dmm', 'voltage', 2)} V"
    elif test_id == "TC-004":
        measured = "Load 0-3A: ΔV = 18 mV"
    elif test_id == "TC-005":
        vpp = bridge.read('scope', 'vpp')
        measured = f"{vpp} mV Vpp"
        if vpp > 30.0:
            status = "FAIL"
    elif test_id == "TC-006":
        if bridge.remediated_caps:
            measured = "Undershoot: 150 mV, recovery: 120 us"
        else:
            measured = "Undershoot: 310 mV, recovery: 350 us"
            status = "FAIL"
    elif test_id == "TC-007":
        measured = "91.2% efficiency at full load"
    elif test_id == "TC-008":
        if bridge.remediated_r_lim:
            measured = "Shutdown at 3.48 A"
        else:
            measured = "Shutdown at 4.10 A"
            status = "FAIL"
    elif test_id == "TC-009":
        measured = "Vin UVLO trigger = 5.82 V"
    elif test_id == "TC-010":
        measured = "Junction temperature = 112.5 °C"
    else:
        # Auxiliary tests always pass
        status = "PASS"
        measured = "Validated ok"
        
    test_execution_results[test_id]["status"] = status
    test_execution_results[test_id]["measured"] = measured
    
    return {
        "test_id": test_id,
        "status": status,
        "measured": measured,
        "waveform_url": f"/static/waveforms/{img_filename}"
    }

@app.post("/api/debug/chat")
def debug_chat(req: ChatRequest):
    result = agent.process_message(req.message)
    return result

@app.get("/api/report/export")
def export_report():
    report_filename = "AI_Hardware_Test_Audit_Report.pdf"
    report_path = os.path.join(STATIC_DIR, report_filename)
    
    # Compile current status
    results_list = list(test_execution_results.values())
    
    generator = PDFReportGenerator(report_path)
    generator.generate_report(
        results_list,
        bridge.remediated_caps,
        bridge.remediated_r_lim
    )
    
    return FileResponse(
        report_path,
        media_type="application/pdf",
        filename=report_filename
    )

# Serve waveform images
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Mount frontend files (index.html, etc.)
# If the frontend directory exists, mount it
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
if os.path.exists(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
