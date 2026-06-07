# backend/reporter.py
import os
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

class PDFReportGenerator:
    def __init__(self, output_path: str):
        self.output_path = output_path
        
    def generate_report(self, test_results: list, remediated: bool, ocp_remediated: bool):
        # Set up document
        doc = SimpleDocTemplate(
            self.output_path,
            pagesize=letter,
            rightMargin=54,
            leftMargin=54,
            topMargin=54,
            bottomMargin=54
        )
        
        # Styles
        styles = getSampleStyleSheet()
        
        # Custom color styles
        primary_color = colors.HexColor("#0f172a") # Slate 900
        accent_color = colors.HexColor("#0ea5e9")  # Sky 500
        text_color = colors.HexColor("#334155")    # Slate 700
        bg_header = colors.HexColor("#f8fafc")     # Slate 50
        
        # Modify existing styles to avoid crashing on duplicate additions
        title_style = ParagraphStyle(
            'ReportTitle',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=22,
            leading=26,
            textColor=primary_color,
            spaceAfter=15
        )
        
        h2_style = ParagraphStyle(
            'SectionHeader',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=14,
            leading=18,
            textColor=primary_color,
            spaceBefore=15,
            spaceAfter=10,
            keepWithNext=True
        )
        
        body_style = ParagraphStyle(
            'ReportBody',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=text_color,
            spaceAfter=8
        )
        
        body_bold = ParagraphStyle(
            'ReportBodyBold',
            parent=body_style,
            fontName='Helvetica-Bold'
        )
        
        code_style = ParagraphStyle(
            'ReportCode',
            parent=styles['Normal'],
            fontName='Courier',
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#0f172a"),
            backColor=colors.HexColor("#f1f5f9"),
            borderPadding=6,
            spaceAfter=10
        )
        
        story = []
        
        # Header Metadata
        story.append(Paragraph("AI-Augmented Hardware Test Intelligence System", title_style))
        story.append(Paragraph(f"<b>Audit Report Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", body_style))
        story.append(Paragraph("<b>Target Board Design:</b> DC-DC Power Converter Card (TPS54340 Buck)", body_style))
        story.append(Paragraph(f"<b>Status:</b> {'Remediated and Verified' if (remediated and ocp_remediated) else 'Failures Detected (Action Required)'}", body_style))
        story.append(Spacer(1, 15))
        
        # Divider Line
        story.append(Table([[""]], colWidths=[500], rowHeights=[2], style=TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), accent_color),
            ('BOTTOMPADDING', (0,0), (-1,-1), 0),
            ('TOPPADDING', (0,0), (-1,-1), 0),
        ])))
        story.append(Spacer(1, 15))
        
        # Section 1: Executive Summary
        story.append(Paragraph("1. Executive Summary", h2_style))
        summary_text = (
            "This report documents the card-level automated verification of a dual-rail buck converter board "
            "using the TPS54340 step-down controller. By deploying an agentic AI verification pipeline, "
            "test plan procedures were generated using RAG-grounded datasheets. Real-time diagnostic "
            "tool calls were simulated to evaluate board health. Output ripples, transient load step response, "
            "and current limit safety thresholds were analyzed."
        )
        story.append(Paragraph(summary_text, body_style))
        
        # Section 2: Test Case Results Table
        story.append(Paragraph("2. Test Case Execution Results", h2_style))
        
        # Prepare table data
        table_data = [["Test ID", "Test Case Name", "Category", "Status", "Measured Value"]]
        for tc in test_results:
            status = tc["status"]
            val_text = tc.get("measured", "N/A")
            table_data.append([
                tc["id"],
                tc["name"],
                tc["category"],
                status,
                val_text
            ])
            
        tc_table = Table(table_data, colWidths=[60, 200, 80, 60, 100])
        
        # Style table
        t_style = TableStyle([
            ('BACKGROUND', (0,0), (-1,0), bg_header),
            ('TEXTCOLOR', (0,0), (-1,0), primary_color),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 9),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
            ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
            ('FONTSIZE', (0,1), (-1,-1), 9),
        ])
        
        # Color specific status rows (PASS/FAIL)
        for idx, tc in enumerate(test_results):
            row = idx + 1
            if tc["status"] == "PASS":
                t_style.add('TEXTCOLOR', (3, row), (3, row), colors.HexColor("#16a34a")) # Green
                t_style.add('FONTNAME', (3, row), (3, row), 'Helvetica-Bold')
            else:
                t_style.add('TEXTCOLOR', (3, row), (3, row), colors.HexColor("#dc2626")) # Red
                t_style.add('FONTNAME', (3, row), (3, row), 'Helvetica-Bold')
                
        tc_table.setStyle(t_style)
        story.append(tc_table)
        story.append(Spacer(1, 15))
        
        # Section 3: Diagnostic Analysis
        story.append(Paragraph("3. AI Diagnostic Analysis & FMEA", h2_style))
        if not (remediated and ocp_remediated):
            diag_text = (
                "<b>Failure Cluster Identified</b>:<br/>"
                "• <b>Output Ripple (TC-005) & Transient Response (TC-006) Failures:</b> Co-analysis indicates a "
                "deficiency in output capacitance under DC-bias conditions. The original BOM uses nominal 22μF MLCC "
                "capacitors (C12, C13, C14). RAG-retrieved datasheets confirm MLCC derating of up to 42% at a 3.3V bias, "
                "dropping effective filter capacitance from 66μF to 38μF. This causes high voltage ripple (52mV measured vs 30mV spec) "
                "and high transient undershoot (310mV measured vs 200mV spec).<br/>"
                "• <b>Over-Current Protection Failure (TC-008):</b> The OCP hiccup mode triggered at 4.1A rather than "
                "the required 3.5A. Resistor R_LIM in the schematic is set to 15kΩ. Grounded RAG analysis indicates that "
                "under target board tolerances, a 15kΩ resistor offsets limits to 4.1A. Reconfiguring R_LIM to 10kΩ is required."
            )
        else:
            diag_text = (
                "<b>Post-Remediation Verification</b>:<br/>"
                "• <b>Output Ripple & Transient Response:</b> Upgraded capacitors (TPSD475K035R0200 Tantalum) resolved "
                "the filter attenuation issues. Tested Vpp is 22mV (under 30mV spec) and transient undershoot has dropped to "
                "150mV (under 200mV spec). Tantalum caps maintain stable capacitance at DC bias.<br/>"
                "• <b>Over-Current Protection:</b> Changing R_LIM to 10kΩ shifted the current protection trigger to "
                "3.48A, validating safety shutdown protocols."
            )
        story.append(Paragraph(diag_text, body_style))
        story.append(Spacer(1, 15))
        
        # Section 4: Action Items & Design Annotations
        story.append(Paragraph("4. Recommended Schematic Changes & Action Items", h2_style))
        action_table_data = [
            ["Item", "Design Ref", "Original Value", "Recommended Value", "Verification Status"],
            ["1", "C12, C13, C14", "22uF, 6.3V, X5R MLCC", "47uF, 35V, Low-ESR Tantalum", "VERIFIED" if remediated else "PENDING"],
            ["2", "R_LIM (Pin 1)", "15k, 1% Resistor", "10k, 1% Resistor", "VERIFIED" if ocp_remediated else "PENDING"]
        ]
        action_table = Table(action_table_data, colWidths=[40, 100, 130, 130, 100])
        action_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), bg_header),
            ('TEXTCOLOR', (0,0), (-1,0), primary_color),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
            ('FONTSIZE', (0,0), (-1,-1), 9),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('TOPPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(action_table)
        
        # Build document
        doc.build(story)
        return self.output_path
