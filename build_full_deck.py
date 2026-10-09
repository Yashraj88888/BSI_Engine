import os
import sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE

ROOT_DIR = os.path.abspath(".")
ASSETS_DIR = os.path.join(ROOT_DIR, "artifacts/report_assets")
OUTPUT_PPTX = os.path.join(ROOT_DIR, "Presentation", "BSI_Project_Presentation.pptx")

# Executive Color Palette
COLOR_BG = RGBColor(10, 15, 29)          # #0A0F1D Deep Navy
COLOR_PANEL = RGBColor(19, 30, 54)       # #131E36 Dark Slate Panel
COLOR_PANEL_ALT = RGBColor(26, 41, 74)   # #1A294A Highlighted Panel
COLOR_BORDER = RGBColor(30, 46, 78)      # #1E2E4E Border
COLOR_TEXT_MAIN = RGBColor(248, 250, 252)# #F8FAFC Pure White
COLOR_TEXT_MUTED = RGBColor(148, 163, 184)# #94A3B8 Soft Slate Gray
COLOR_CYAN = RGBColor(56, 189, 248)      # #38BDF8 Cyan Accent
COLOR_EMERALD = RGBColor(52, 211, 153)   # #34D399 Success Green
COLOR_AMBER = RGBColor(251, 191, 36)     # #FBBF24 Warning Amber
COLOR_ROSE = RGBColor(244, 63, 94)       # #F43F5E Danger Red
COLOR_INDIGO = RGBColor(129, 140, 248)   # #818CF8 Indigo Accent

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
blank_layout = prs.slide_layouts[6]

def add_bg(slide):
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = COLOR_BG
    bg.line.fill.background()
    return bg

def add_header(slide, title_text, category_text="MINOR PROJECT EVALUATION — SCHOOL OF COMPUTER ENGINEERING"):
    add_bg(slide)
    
    # Eyebrow category
    tx_eye = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.733), Inches(0.28))
    tf_eye = tx_eye.text_frame
    tf_eye.word_wrap = True
    tf_eye.margin_left = tf_eye.margin_top = tf_eye.margin_right = tf_eye.margin_bottom = 0
    p_eye = tf_eye.paragraphs[0]
    p_eye.text = category_text.upper()
    p_eye.font.size = Pt(9.5)
    p_eye.font.bold = True
    p_eye.font.color.rgb = COLOR_CYAN
    
    # Title
    tx_title = slide.shapes.add_textbox(Inches(0.8), Inches(0.68), Inches(11.733), Inches(0.55))
    tf_title = tx_title.text_frame
    tf_title.word_wrap = True
    tf_title.margin_left = tf_title.margin_top = tf_title.margin_right = tf_title.margin_bottom = 0
    p_title = tf_title.paragraphs[0]
    p_title.text = title_text
    p_title.font.size = Pt(20)
    p_title.font.bold = True
    p_title.font.color.rgb = COLOR_TEXT_MAIN
    
    # Header divider rule
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.3), Inches(11.733), Inches(0.02))
    line.fill.solid()
    line.fill.fore_color.rgb = COLOR_BORDER
    line.line.fill.background()
    
    # Footer
    tx_ftr = slide.shapes.add_textbox(Inches(0.8), Inches(7.08), Inches(11.733), Inches(0.3))
    tf_ftr = tx_ftr.text_frame
    tf_ftr.margin_left = tf_ftr.margin_top = tf_ftr.margin_right = tf_ftr.margin_bottom = 0
    p_ftr = tf_ftr.paragraphs[0]
    p_ftr.text = "BSI Engine | Minor Project Evaluation | Yashraj Sakunde (230953172), Aditanshu Sahu (230953444), Anuj Shukla (230953470)"
    p_ftr.font.size = Pt(8.5)
    p_ftr.font.color.rgb = COLOR_TEXT_MUTED

def add_card(slide, left, top, width, height, title=None, fill=COLOR_PANEL, border=COLOR_BORDER):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.fill.solid()
    card.fill.fore_color.rgb = fill
    card.line.color.rgb = border
    card.line.width = Pt(1)
    if title:
        tx = slide.shapes.add_textbox(Inches(left + 0.2), Inches(top + 0.15), Inches(width - 0.4), Inches(0.35))
        tf = tx.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(11.5)
        p.font.bold = True
        p.font.color.rgb = COLOR_CYAN
    return card

def add_kpi(slide, left, top, width, height, value_str, label_str, subtext="", val_color=COLOR_CYAN):
    add_card(slide, left, top, width, height, fill=COLOR_PANEL, border=COLOR_BORDER)
    tx = slide.shapes.add_textbox(Inches(left + 0.2), Inches(top + 0.12), Inches(width - 0.4), Inches(height - 0.24))
    tf = tx.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
    p_val = tf.paragraphs[0]
    p_val.text = value_str
    p_val.font.size = Pt(21)
    p_val.font.bold = True
    p_val.font.color.rgb = val_color
    p_lbl = tf.add_paragraph()
    p_lbl.text = label_str
    p_lbl.font.size = Pt(9.5)
    p_lbl.font.bold = True
    p_lbl.font.color.rgb = COLOR_TEXT_MAIN
    p_lbl.space_before = Pt(2)
    if subtext:
        p_sub = tf.add_paragraph()
        p_sub.text = subtext
        p_sub.font.size = Pt(8)
        p_sub.font.color.rgb = COLOR_TEXT_MUTED
        p_sub.space_before = Pt(2)

def set_notes(slide, notes_str):
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = notes_str

def style_text_block(tf, items, default_size=9.5):
    for idx, item in enumerate(items):
        if idx == 0 and len(tf.paragraphs) > 0 and tf.paragraphs[0].text == "":
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        
        p.space_before = Pt(4)
        p.space_after = Pt(2)
        
        if isinstance(item, tuple):
            label, content, *rest = item
            color = rest[0] if rest else COLOR_TEXT_MUTED
            
            run_lbl = p.add_run()
            run_lbl.text = label + " "
            run_lbl.font.bold = True
            run_lbl.font.size = Pt(default_size)
            run_lbl.font.color.rgb = COLOR_TEXT_MAIN
            
            run_cnt = p.add_run()
            run_cnt.text = content
            run_cnt.font.size = Pt(default_size - 0.5)
            run_cnt.font.color.rgb = color
        else:
            run = p.add_run()
            run.text = item
            run.font.size = Pt(default_size)
            run.font.color.rgb = COLOR_TEXT_MUTED

def add_table_custom(slide, left, top, width, height, headers, rows, col_widths, status_col_idx=-1):
    table_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    table = table_shape.table
    
    for i, w in enumerate(col_widths):
        table.columns[i].width = Inches(w)
        
    for j, h in enumerate(headers):
        cell = table.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = COLOR_PANEL_ALT
        cell.margin_left = cell.margin_right = cell.margin_top = cell.margin_bottom = Inches(0.06)
        p = cell.text_frame.paragraphs[0]
        p.text = h
        p.font.size = Pt(9.0)
        p.font.bold = True
        p.font.color.rgb = COLOR_CYAN
        p.alignment = PP_ALIGN.LEFT
        
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = COLOR_PANEL if (i % 2 == 0) else COLOR_BG
            cell.margin_left = cell.margin_right = cell.margin_top = cell.margin_bottom = Inches(0.06)
            p = cell.text_frame.paragraphs[0]
            p.text = str(val)
            p.font.size = Pt(8.0)
            p.font.color.rgb = COLOR_TEXT_MAIN
            p.alignment = PP_ALIGN.LEFT
            
            if j == status_col_idx:
                p.font.bold = True
                if "PASSED" in str(val):
                    p.font.color.rgb = COLOR_EMERALD
                elif "WARNING" in str(val) or "REMEDY" in str(val):
                    p.font.color.rgb = COLOR_AMBER
                elif "FAILED" in str(val) or "HIGH" in str(val):
                    p.font.color.rgb = COLOR_ROSE
                    
    return table_shape

# ==============================================================================
# SLIDE 1: Title & Academic Metadata
# ==============================================================================
def build_slide_1():
    slide = prs.slides.add_slide(blank_layout)
    add_bg(slide)
    
    # Super-title badge
    tx_super = slide.shapes.add_textbox(Inches(0.8), Inches(0.55), Inches(11.733), Inches(0.35))
    tf_super = tx_super.text_frame
    p_super = tf_super.paragraphs[0]
    p_super.text = "SCHOOL OF COMPUTER ENGINEERING | B.TECH MINOR PROJECT DEFENSE (2025–2026)"
    p_super.font.size = Pt(10)
    p_super.font.bold = True
    p_super.font.color.rgb = COLOR_CYAN
    
    # Title
    tx_title = slide.shapes.add_textbox(Inches(0.8), Inches(0.95), Inches(11.733), Inches(0.8))
    tf_title = tx_title.text_frame
    p_title = tf_title.paragraphs[0]
    p_title.text = "Behavioural Spend Insights (BSI) Engine"
    p_title.font.size = Pt(28)
    p_title.font.bold = True
    p_title.font.color.rgb = COLOR_TEXT_MAIN
    
    # Subtitle
    tx_sub = slide.shapes.add_textbox(Inches(0.8), Inches(1.75), Inches(11.733), Inches(0.45))
    tf_sub = tx_sub.text_frame
    p_sub = tf_sub.paragraphs[0]
    p_sub.text = "A Privacy-Preserving On-Device Intelligence & Federated Learning Framework for Consumer Personal Finance"
    p_sub.font.size = Pt(13)
    p_sub.font.color.rgb = COLOR_TEXT_MUTED
    
    # Divider
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(2.3), Inches(11.733), Inches(0.02))
    line.fill.solid()
    line.fill.fore_color.rgb = COLOR_BORDER
    line.line.fill.background()
    
    # 3 Information Panels across (left: 0.8, 4.8, 8.8; width: 3.7; height: 2.3; top: 2.5)
    # Panel 1: Mentor
    add_card(slide, 0.8, 2.5, 3.7, 2.3, "PROJECT MENTOR & INSTITUTION")
    tx1 = slide.shapes.add_textbox(Inches(1.0), Inches(3.05), Inches(3.3), Inches(1.6))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Mentor:", "Dr. Sandhya Parasnath Dubey"),
        ("Designation:", "Assistant Professor"),
        ("Department:", "Dept. of Computer & Communication Engg. (CCE)"),
        ("Institution:", "School of Computer Engineering, MIT Manipal")
    ], default_size=9.5)
    
    # Panel 2: Students
    add_card(slide, 4.8, 2.5, 3.7, 2.3, "STUDENT INVESTIGATORS")
    tx2 = slide.shapes.add_textbox(Inches(5.0), Inches(3.05), Inches(3.3), Inches(1.6))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Lead Developer:", "Yashraj Sandeep Sakunde (230953172)"),
        ("ML & Edge Engg:", "Aditanshu Jayanta Sahu (230953444)"),
        ("Analytics & UI:", "Anuj Shukla (230953470)"),
        ("Branch & Program:", "B.Tech Computer & Communication Engg. (CCE)")
    ], default_size=9.5)
    
    # Panel 3: Technical Paradigm
    add_card(slide, 8.8, 2.5, 3.7, 2.3, "CORE SYSTEM ATTRIBUTES")
    tx3 = slide.shapes.add_textbox(Inches(9.0), Inches(3.05), Inches(3.3), Inches(1.6))
    tf3 = tx3.text_frame
    tf3.word_wrap = True
    style_text_block(tf3, [
        ("Edge Runtime:", "Pure Dart / Hardware SQLCipher AES-256"),
        ("Inference Speed:", "0.008 ms (8 µs) on Apple Silicon ARM64"),
        ("Privacy Guarantee:", "(ε = 6.007, δ = 10^-5) Rényi DP + SecAgg+"),
        ("Regulatory Match:", "DPDP Act 2023 & GDPR Privacy by Design")
    ], default_size=9.5)
    
    # 4 Bottom KPI Metric Cards (top: 5.05, height: 1.6, lefts: 0.8, 3.8, 6.8, 9.8; width: 2.733)
    add_kpi(slide, 0.8, 5.05, 2.733, 1.6, "91.72%", "Global Validation Accuracy", "+9.12 pp lift vs. isolated local models", COLOR_EMERALD)
    add_kpi(slide, 3.8, 5.05, 2.733, 1.6, "ε = 6.007", "Rényi Differential Privacy", "Bounded privacy loss at δ = 10^-5", COLOR_CYAN)
    add_kpi(slide, 6.8, 5.05, 2.733, 1.6, "0.008 ms", "On-Device Latency (8 µs)", "Pure Dart / SIMD (58,000x faster than SLA)", COLOR_EMERALD)
    add_kpi(slide, 9.8, 5.05, 2.733, 1.6, "100 Devices", "Heterogeneous Fleet Scale", "Simulated across 6 Indian metro cities", COLOR_INDIGO)
    
    set_notes(slide, 
        "SPEAKER SCRIPT:\n"
        "Respected mentor Dr. Sandhya Dubey and members of the evaluation committee, good morning. "
        "Today, our team—Yashraj Sakunde, Aditanshu Sahu, and Anuj Shukla—is presenting our Minor Project: "
        "the Behavioural Spend Insights (BSI) Engine. BSI is an end-to-end framework proving that consumer financial "
        "intelligence and macroeconomic population benchmarks can be synthesized without ever centralizing raw personal transactions.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: What branch and course is this work submitted under?\n"
        "A: Minor Project, School of Computer Engineering, B.Tech Computer & Communication Engineering (CCE)."
    )

# ==============================================================================
# SLIDE 2: Problem Statement: The Centralization Crisis
# ==============================================================================
def build_slide_2():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "The Problem Statement & The Centralization Crisis", "Background & Industry Motivation")
    
    # Left Card
    add_card(slide, 0.8, 1.55, 5.7, 5.3, "THE CENTRALIZED HONEYPOT VULNERABILITY")
    tx_l = slide.shapes.add_textbox(Inches(1.05), Inches(2.1), Inches(5.2), Inches(4.5))
    tf_l = tx_l.text_frame
    tf_l.word_wrap = True
    style_text_block(tf_l, [
        ("The UPI Digital Explosion:", "India witnesses >14 Billion digital payments monthly, producing an endless stream of real-time SMS bank receipts detailing intimate merchant, amount, and location data."),
        ("The Fintech Harvesting Trap:", "Popular expense apps (e.g., Walnut, Mint, Axio) upload cleartext SMS logs to central corporate databases to train financial categorization models."),
        ("Catastrophic Breach Exposure:", "Centralized financial data lakes form massive honeypots. A single breach permanently leaks complete user financial diaries, medical spends, geolocation, and income brackets."),
        ("Mobile OS Lockout:", "Android 14+ and iOS 17+ heavily penalize apps reading raw SMS feeds, prompting aggressive permission dialogs that trigger over 65% user onboarding abandonment.")
    ], default_size=9.5)
    
    # Right Card
    add_card(slide, 6.8, 1.55, 5.733, 5.3, "THE REGULATORY & ARCHITECTURAL MANDATE")
    tx_r = slide.shapes.add_textbox(Inches(7.05), Inches(2.1), Inches(5.2), Inches(4.5))
    tf_r = tx_r.text_frame
    tf_r.word_wrap = True
    style_text_block(tf_r, [
        ("India DPDP Act 2023 (Sec 6 & 8):", "Enforces strict Data Minimisation and Purpose Limitation. Harvesting unneeded transaction text carries severe statutory penalties up to ₹250 Crore ($30M USD)."),
        ("EU GDPR (Article 25):", "Mandates Data Protection by Design and Default. Centralizing personal financial diaries introduces severe ongoing corporate regulatory liability."),
        ("The Fundamental Research Dilemma:", "How can a fintech system deliver cutting-edge spend categorisation, anomaly detection, and population macroeconomic benchmarking WITHOUT centralizing raw personal records?"),
        ("The BSI Engineering Resolution:", "Shift all transaction processing on-device into hardware SQLCipher, transmitting only zero-sum masked, DP-noised mathematical weight deltas to the cloud.")
    ], default_size=9.5)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "For two decades, fintech apps operated by harvesting raw SMS notifications into central databases. "
        "This creates centralized honeypots where a single leak exposes lifetimes of personal spending. Under India's DPDP Act 2023, "
        "collecting unnecessary financial PII carries liabilities up to ₹250 crore. Our goal was to design an architecture that eliminates "
        "this centralization liability entirely.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Why not just use bank Open Banking / Account Aggregator (AA) APIs?\n"
        "A: Account Aggregator (AA) frameworks still route financial history through centralized third-party servers, introducing latency and regulatory exposure. BSI runs categorization and insights on-device, privately and offline."
    )

# ==============================================================================
# SLIDE 3: Motivation, Objectives & Scope
# ==============================================================================
def build_slide_3():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Project Motivation, Objectives & Engineering Scope", "Research Goals & Architectural Pillars")
    
    w = 2.733
    # Pillar 1
    add_card(slide, 0.8, 1.55, w, 5.3, "PILLAR 1: EDGE AUTONOMY")
    tx1 = slide.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(w - 0.4), Inches(4.5))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("143-D Feature Contract:", "Transforms raw SMS alerts into a fixed mathematical vector entirely in phone RAM (~6.3 KB footprint)."),
        ("Pure Dart Softmax:", "Sub-millisecond spend categorization (0.008 ms) without external ML runtime dependencies."),
        ("MAD Outlier Engine:", "Median Absolute Deviation anomaly detection achieving 0.9901 ROC-AUC."),
        ("Decomposed Forecaster:", "Separates recurring bills from daily burn (13.24% Median MAPE)."),
        ("Zero Data Egress:", "Raw transaction strings never leave smartphone hardware storage.")
    ], default_size=9.0)
    
    # Pillar 2
    add_card(slide, 3.8, 1.55, w, 5.3, "PILLAR 2: FEDERATED SYNC")
    tx2 = slide.shapes.add_textbox(Inches(4.0), Inches(2.1), Inches(w - 0.4), Inches(4.5))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Stratified FedAvg:", "Aggregates weight deltas across 100 heterogeneous devices across 6 Indian metros."),
        ("Parameter Delta Only:", "Transmits exactly 1,584 float weights; zero transaction text or merchant dictionaries."),
        ("SecAgg+ Zero-Sum:", "Cryptographic pairwise masks cancel out on the server, ensuring individual updates remain private."),
        ("Distributed DP:", "Client-side Gaussian noise addition (σ = 1.2) bounds fleet privacy loss at ε = 6.007."),
        ("Server Decay:", "Exponential server learning rate decay ensures smooth convergence.")
    ], default_size=9.0)
    
    # Pillar 3
    add_card(slide, 6.8, 1.55, w, 5.3, "PILLAR 3: MACRO ECONOMETRICS")
    tx3 = slide.shapes.add_textbox(Inches(7.0), Inches(2.1), Inches(w - 0.4), Inches(4.5))
    tf3 = tx3.text_frame
    tf3.word_wrap = True
    style_text_block(tf3, [
        ("Fleet Gini Inequality:", "Synthesizes spend inequality and Lorenz curves across 6 metropolitan areas."),
        ("HHI Concentration:", "Quantifies merchant monopoly indices (< 1,500 indicates healthy market competition)."),
        ("Regional PPP Indices:", "Measures relative purchasing power disparities across tier-1 Indian metros."),
        ("P2P Relational Netting:", "Directed NetworkX multigraph tracks split expenses and nets triangular debt cycles."),
        ("Coarse Summaries:", "Econometrics computed strictly from pre-aggregated coarse histograms.")
    ], default_size=9.0)
    
    # Pillar 4
    add_card(slide, 9.8, 1.55, w, 5.3, "PILLAR 4: MLOPS GOVERNANCE")
    tx4 = slide.shapes.add_textbox(Inches(10.0), Inches(2.1), Inches(w - 0.4), Inches(4.5))
    tf4 = tx4.text_frame
    tf4.word_wrap = True
    style_text_block(tf4, [
        ("5 Automated Gates:", "Strict MLOps quality criteria enforced prior to any global model release."),
        ("RDP Moments Accountant:", "Analytically tracks cumulative Rényi divergence across orders α in [1.1, 64]."),
        ("Knowledge Distillation:", "Global teacher compresses to an 8 µs student with 83.7% agreement and 88.94% accuracy."),
        ("Frozen API Contract:", "Strict Payload B schema compliance decoupling cloud analytics from mobile UI."),
        ("Rigorous Test Suite:", "38/38 unit and integration tests passing with zero regressions.")
    ], default_size=9.0)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "Our primary objective is to prove that consumer privacy and collective population intelligence are not mutually exclusive. "
        "We designed BSI around four technical pillars: complete on-device edge autonomy, collaborative federated learning with formal Differential Privacy, "
        "cloud-side macroeconomic econometrics, and rigorous automated MLOps quality governance.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Can a pure edge model provide macroeconomic benchmarks?\n"
        "A: An isolated edge app is blind to economic context. BSI uses privacy-safe federated aggregation and coarse histogram summaries so the cloud can compute fleet-wide benchmarks without accessing individual records."
    )

# ==============================================================================
# SLIDE 4: Related Work & Paradigm Comparison
# ==============================================================================
def build_slide_4():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Related Work & Paradigm Comparison", "Literature Review & Architectural Differentiation")
    
    headers = ["Evaluation Dimension", "Traditional Central Cloud (Mint, Walnut)", "Isolated Edge Silo (Local Apps)", "BSI Engine (This Work)"]
    rows = [
        ["Raw Data Storage", "Central Corporate Database (High Risk)", "Local Smartphone Storage", "Hardware SQLCipher (AES-256 On-Device)"],
        ["Breach Attack Surface", "Catastrophic (Single Point of Failure)", "Zero (Completely Isolated)", "Zero (No Raw Cloud Data Stored or Sent)"],
        ["Macro Fleet Insights", "Yes (At Severe Privacy Cost)", "Completely Blind (Zero Fleet Context)", "Yes (Via Privacy-Safe Aggregates & RDP)"],
        ["Inference Latency", "200–800 ms (Network Dependent)", "Fast (< 5 ms)", "0.008 ms (8 µs Pure Dart / SIMD)"],
        ["Regulatory Standing", "Non-Compliant (High DPDP Act Penalty Risk)", "Compliant, but Zero Ecosystem Value", "Architecturally Compliant by Design (DPDP & GDPR)"]
    ]
    col_widths = [2.5, 3.1, 2.9, 3.233]
    add_table_custom(slide, 0.8, 1.55, 11.733, 2.7, headers, rows, col_widths, status_col_idx=-1)
    
    # 2 Bottom Cards
    add_card(slide, 0.8, 4.5, 5.7, 2.35, "FOUNDATIONAL ACADEMIC LITERATURE")
    tx_bl = slide.shapes.add_textbox(Inches(1.0), Inches(4.95), Inches(5.3), Inches(1.8))
    tf_bl = tx_bl.text_frame
    tf_bl.word_wrap = True
    style_text_block(tf_bl, [
        ("Federated Learning:", "McMahan et al. (AISTATS 2017) — Communication-Efficient Learning of Deep Networks from Decentralized Data (FedAvg formulation)."),
        ("Secure Aggregation:", "Bonawitz et al. (CCS 2017) — Practical Secure Aggregation for Privacy-Preserving Machine Learning (SecAgg+ protocol)."),
        ("Rényi Differential Privacy:", "Mironov (CSF 2017) — Rényi Differential Privacy; Abadi et al. (CCS 2016) — DP-SGD Gradient Clipping.")
    ], default_size=8.5)
    
    add_card(slide, 6.8, 4.5, 5.733, 2.35, "ROBUST STATISTICS & ECONOMETRIC CITATIONS")
    tx_br = slide.shapes.add_textbox(Inches(7.0), Inches(4.95), Inches(5.3), Inches(1.8))
    tf_br = tx_br.text_frame
    tf_br.word_wrap = True
    style_text_block(tf_br, [
        ("Knowledge Distillation:", "Hinton, Vinyals, & Dean (2015) — Distilling the Knowledge in a Neural Network via Soft Target Distribution Scaling (T = 3.0)."),
        ("Robust Outlier Detection:", "Leys et al. (JESP 2013) — Detecting outliers: Median Absolute Deviation (MAD) with 50% breakdown point vs. standard deviation."),
        ("Microeconomic Systems:", "Deaton & Muellbauer (AER 1980) — Consumer expenditure demand systems, Gini inequality aggregation, and HHI market concentration.")
    ], default_size=8.5)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "When evaluating existing solutions, we observe an undesirable tradeoff. Centralized cloud apps offer population insights but create massive breach honeypots. "
        "Isolated local apps protect privacy but cannot provide broader economic context. BSI introduces a third paradigm: full macroeconomic intelligence "
        "achieved through secure aggregation and differential privacy, grounded in foundational literature from McMahan, Bonawitz, and Mironov.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: What academic works directly inspire this architecture?\n"
        "A: Google's FedAvg (McMahan et al., 2017), SecAgg+ (Bonawitz et al., 2017), Mironov's Rényi Differential Privacy (2017), and Hinton's Knowledge Distillation (2015)."
    )

# ==============================================================================
# SLIDE 5: System Architecture & Privacy Firewall
# ==============================================================================
def build_slide_5():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "System Architecture & Cryptographic Privacy Firewall", "End-to-End System Topology & Privacy Boundaries")
    
    img_path = os.path.join(ASSETS_DIR, "fig1_architecture.png")
    if os.path.exists(img_path):
        slide.shapes.add_picture(img_path, Inches(0.8), Inches(1.55), Inches(6.9), Inches(5.3))
    
    # Right column with 3 stacked cards
    add_card(slide, 7.9, 1.55, 4.633, 1.65, "TIER 1: EDGE SMARTPHONE RUNTIME")
    tx1 = slide.shapes.add_textbox(Inches(8.1), Inches(1.95), Inches(4.2), Inches(1.15))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Ingestion & Storage:", "Regex SMS Parser -> Hardware SQLCipher (AES-256 local encrypted store)."),
        ("Local Inference:", "Pure Dart Linear Softmax (143 inputs -> 11 categories) executing in 0.008 ms."),
        ("Local Analytics:", "MAD Outlier Anomaly Detector + Damped Holt Budget Forecaster.")
    ], default_size=8.5)
    
    add_card(slide, 7.9, 3.35, 4.633, 1.7, "TIER 2: CRYPTOGRAPHIC PRIVACY FIREWALL")
    tx2 = slide.shapes.add_textbox(Inches(8.1), Inches(3.75), Inches(4.2), Inches(1.2))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Gradient Clipping:", "Enforces sensitivity bound: ||Δw||_2 <= 2.0 per client update."),
        ("Distributed DP:", "Client-side Gaussian noise (σ = 1.2, Box-Muller) added on-device before sync."),
        ("SecAgg+ Protocol:", "Pairwise zero-sum cryptographic masks sum to 0 across participants.")
    ], default_size=8.5)
    
    add_card(slide, 7.9, 5.2, 4.633, 1.65, "TIER 3: CLOUD AGGREGATOR & ANALYTICS")
    tx3 = slide.shapes.add_textbox(Inches(8.1), Inches(5.6), Inches(4.2), Inches(1.15))
    tf3 = tx3.text_frame
    tf3.word_wrap = True
    style_text_block(tf3, [
        ("FedAvg Aggregator:", "Server updates canonical weights using server LR decay: η_s = 2.2 * 0.95^(t-1)."),
        ("RDP Accountant:", "Evaluates cumulative Rényi privacy divergence across orders α in [1.1, 64]."),
        ("Population Engine:", "NetworkX directed debt cycle netting & 7-Tab executive web console.")
    ], default_size=8.5)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "Here we see BSI's two-tier architecture. On the left is the consumer's phone, which executes deterministic parsing, encrypted storage, and local training. "
        "The center represents our cryptographic firewall: parameter deltas are clipped, injected with distributed DP noise, and masked with SecAgg+. "
        "The server on the right recovers only the fleet-wide sum, updating the global model without ever observing individual transactions.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Does the server ever see un-noised updates if SecAgg+ is compromised?\n"
        "A: No. Under our distributed DP mode, each client adds its calibrated Gaussian noise share on-device before transmission."
    )

# ==============================================================================
# SLIDE 6: Dataset Generation & Non-IID Simulation Setup
# ==============================================================================
def build_slide_6():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Dataset Generation & Non-IID Simulation Protocol", "Experimental Setup & Distribution Heterogeneity")
    
    # Left Side: 2 Cards
    add_card(slide, 0.8, 1.55, 5.5, 2.5, "SIMULATED FLEET SCALE & SMS INGESTION")
    tx_l1 = slide.shapes.add_textbox(Inches(1.0), Inches(2.0), Inches(5.1), Inches(1.9))
    tf_l1 = tx_l1.text_frame
    tf_l1.word_wrap = True
    style_text_block(tf_l1, [
        ("Fleet Scale:", "100 heterogeneous devices simulated across 6 major Indian metropolitan regions."),
        ("Total Transaction Volume:", "19,842 realistic transactions (~140 to 260 transactions per client device)."),
        ("Deterministic Parsing:", "Regex ingestion of actual Indian bank SMS templates (HDFC, SBI, ICICI, Axis, Kotak)."),
        ("Local Partitioning:", "Strict on-device 85% training and 15% validation split per device (no central data pooling).")
    ], default_size=9.0)
    
    add_card(slide, 0.8, 4.25, 5.5, 2.6, "DIRICHLET NON-IID PERSONA SKEW (α = 0.5)")
    tx_l2 = slide.shapes.add_textbox(Inches(1.0), Inches(4.7), Inches(5.1), Inches(2.0))
    tf_l2 = tx_l2.text_frame
    tf_l2.word_wrap = True
    style_text_block(tf_l2, [
        ("Dirichlet Distribution:", "Concentration parameter α = 0.5 enforces realistic non-IID spending heterogeneity."),
        ("Tech Persona:", "High concentration in Rent, Utilities, Home Office, and Online Food delivery."),
        ("Student Persona:", "High concentration in Dining, Cafes, Streaming, Transit, and Peer-to-Peer split bills."),
        ("Family Persona:", "Heavy concentration in Supermarket Groceries, Healthcare, EMIs, and Childcare.")
    ], default_size=9.0)
    
    # Right Side: Regional Partitioning Table
    headers = ["Metropolitan Region", "Devices", "Txn Volume", "Dominant Spending Categories"]
    rows = [
        ["Bengaluru (Tech Hub)", "22 devices", "4,412 txns", "Rent, Tech Retail, Dining, Swiggy/Zepto"],
        ["Mumbai (Financial Metro)", "20 devices", "3,980 txns", "Transit, Food, Lifestyle, Entertainment"],
        ["Delhi-NCR (Capital Region)", "18 devices", "3,554 txns", "Retail, Dining, Utilities, Vehicle Fuel"],
        ["Hyderabad (IT Corridor)", "15 devices", "2,990 txns", "Food, Electronics, Healthcare, Commute"],
        ["Chennai (Automotive/Mfg)", "13 devices", "2,568 txns", "Groceries, Utilities, Household, Transit"],
        ["Pune (Education & Tech)", "12 devices", "2,338 txns", "Education, Cafes, Rent, P2P Splits"],
        ["Total Simulated Fleet", "100 devices", "19,842 txns", "11 Standardized Spend Categories"]
    ]
    col_widths = [2.2, 1.1, 1.1, 1.633]
    add_table_custom(slide, 6.5, 1.55, 6.033, 5.3, headers, rows, col_widths, status_col_idx=-1)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "To evaluate BSI rigorously, we synthesized a non-IID fleet of 100 devices across six Indian metropolitan areas. "
        "Spending is highly heterogeneous: users in Mumbai exhibit different spend profiles than users in Bengaluru. "
        "Each device holds between 140 and 260 transactions, partitioned locally into 85% training and 15% validation sets. "
        "Dirichlet distribution parameter alpha = 0.5 models realistic persona concentration.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Why use synthetic data instead of a public Kaggle credit card dataset?\n"
        "A: Public credit card datasets are centralized and anonymized via PCA, which strips merchant names, payment channels, and SMS temporal features required for on-device Indian banking simulation."
    )

# ==============================================================================
# SLIDE 7: The 143-Dimensional Feature Contract
# ==============================================================================
def build_slide_7():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "The 143-Dimensional Feature Contract", "Edge Embedding Invariant & Bounded Memory Trick")
    
    img_path = os.path.join(ASSETS_DIR, "fig2_feature_contract.png")
    if os.path.exists(img_path):
        slide.shapes.add_picture(img_path, Inches(0.8), Inches(1.55), Inches(11.733), Inches(2.2))
    
    # 3 Feature Block Cards on the bottom
    w = 3.75
    add_card(slide, 0.8, 3.95, w, 2.9, "BLOCK 1: DENSE STATISTICAL (0–9)")
    tx1 = slide.shapes.add_textbox(Inches(1.0), Inches(4.35), Inches(w - 0.4), Inches(2.35))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Normalized Amount:", "log10(amount + 1) / 12 scales transactions uniformly across orders of magnitude."),
        ("Paisa & Roundness:", "Fractional paisa component + flag for round numbers (e.g., ₹500, ₹1000)."),
        ("Cyclical Diurnal:", "sin(2π*hour/24) and cos(2π*hour/24) preserve 23:59 -> 00:01 circular continuity."),
        ("Cyclical Weekly:", "sin(2π*dow/7) and cos(2π*dow/7) + weekend flag + day-of-month (/31)."),
        ("Cash Direction:", "Credit (+1.0) vs. Debit (-1.0) transaction direction indicator.")
    ], default_size=8.5)
    
    add_card(slide, 4.8, 3.95, w, 2.9, "BLOCK 2: HASHED MERCHANT (10–137)")
    tx2 = slide.shapes.add_textbox(Inches(5.0), Inches(4.35), Inches(w - 0.4), Inches(2.35))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Feature Hashing Trick:", "Bounded MD5(merchant_clean) mod 128 maps text strings directly to 128 slots."),
        ("Zero Sync Overhead:", "Accommodates infinite real-world merchant tokens without sharing dictionaries between devices."),
        ("Fixed Memory Ceiling:", "Guarantees a permanent 6.3 KB RAM footprint on budget phones."),
        ("Collision Disambiguation:", "Hash collisions are resolved by amount ranges, payment rails, and time signals.")
    ], default_size=8.5)
    
    add_card(slide, 8.8, 3.95, w, 2.9, "BLOCK 3: PAYMENT CHANNEL (138–142)")
    tx3 = slide.shapes.add_textbox(Inches(9.0), Inches(4.35), Inches(w - 0.4), Inches(2.35))
    tf3 = tx3.text_frame
    tf3.word_wrap = True
    style_text_block(tf3, [
        ("Channel One-Hot (5 slots):", "[UPI, CARD, NETBANKING, WALLET, CASH] vectors."),
        ("Strong Inductive Bias:", "Payment rail strongly correlates with spend categories (e.g., Netbanking for Rent/EMIs vs. UPI for Food/Chai)."),
        ("Contract Invariant:", "Always yields an exact float32 array of shape (143,) for the inference engine.")
    ], default_size=8.5)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "Machine learning models require consistent numerical vectors. Our feature extractor converts incoming SMS alerts into a 143-dimensional vector. "
        "We use a 128-slot MD5 hashing trick for merchants, which accommodates an unbounded merchant vocabulary within a fixed 6.3 KB memory footprint "
        "without sharing merchant dictionaries across devices.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Do hash collisions degrade categorization accuracy?\n"
        "A: 128 hash buckets provide sufficient separation because collisions are disambiguated by channel one-hots, amount ranges, and cyclical time features."
    )

# ==============================================================================
# SLIDE 8: Edge Intelligence Methodology: Models & Algorithms
# ==============================================================================
def build_slide_8():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Edge Intelligence Methodology: Models & Algorithms", "On-Device Inference Engine & Compute Bounds")
    
    w = 3.75
    add_card(slide, 0.8, 1.55, w, 3.65, "SOFTMAX SPEND CLASSIFIER")
    tx1 = slide.shapes.add_textbox(Inches(1.0), Inches(2.0), Inches(w - 0.4), Inches(3.0))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Mathematical Formulation:", "P(y = k | x) = exp(w_k^T x + b_k) / sum_j exp(w_j^T x + b_j)."),
        ("Parameter Count:", "143 inputs x 11 classes + 11 biases = exactly 1,584 parameters."),
        ("Pure Dart Execution:", "Runs in 0.008 ms (8 microseconds) with zero external C++ runtimes."),
        ("Convex Loss Guarantee:", "Convex cross-entropy loss landscape guarantees convergence under federated updates.")
    ], default_size=9.0)
    
    add_card(slide, 4.8, 1.55, w, 3.65, "MAD OUTLIER ANOMALY DETECTOR")
    tx2 = slide.shapes.add_textbox(Inches(5.0), Inches(2.0), Inches(w - 0.4), Inches(3.0))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Mathematical Formulation:", "Z_i = (x_i - Median(X_c)) / (1.4826 * MAD(X_c))."),
        ("Category-Conditional:", "Evaluates outlier status against the specific category spend baseline."),
        ("50% Breakdown Point:", "Resistant to massive legitimate bills (e.g., annual rent) corrupting thresholds."),
        ("Empirical ROC-AUC:", "Evaluated against 439 injected anomalies: Achieved 0.9901 ROC-AUC.")
    ], default_size=9.0)
    
    add_card(slide, 8.8, 1.55, w, 3.65, "DECOMPOSED HOLT FORECASTER")
    tx3 = slide.shapes.add_textbox(Inches(9.0), Inches(2.0), Inches(w - 0.4), Inches(3.0))
    tf3 = tx3.text_frame
    tf3.word_wrap = True
    style_text_block(tf3, [
        ("Mathematical Formulation:", "S_30 = Monthly Recurring Commitments + 30 * s_daily."),
        ("Decoupled Components:", "Separates fixed obligations (rent, SIPs, utilities) from daily discretionary burn."),
        ("Confidence Intervals:", "Generates 95% predictive confidence intervals dynamically."),
        ("Empirical Forecast Error:", "13.24% Median MAPE (comfortably beating the <= 15.0% SLA ceiling).")
    ], default_size=9.0)
    
    # Bottom comparison card
    add_card(slide, 0.8, 5.35, 11.733, 1.5, "ARCHITECTURAL PARADIGM: WHY LINEAR + STATISTICAL BEATS ON-DEVICE LLMS")
    tx_bot = slide.shapes.add_textbox(Inches(1.05), Inches(5.75), Inches(11.2), Inches(0.95))
    tf_bot = tx_bot.text_frame
    tf_bot.word_wrap = True
    style_text_block(tf_bot, [
        ("On-Device SLM (e.g., Llama-3-1B / Gemma-2B):", "Requires 1.5–2.0 GB RAM, 300–800 ms inference latency, massive thermal battery drain, and non-deterministic text outputs."),
        ("BSI Edge Engine (Linear + MAD + Holt):", "Requires 6.3 KB RAM, 0.008 ms latency (8 µs), zero background battery impact, strictly deterministic outputs, and mathematically provable convergence.")
    ], default_size=9.0)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "On the edge, we run three complementary algorithms. First, a linear multinomial Softmax classifier for 11 spend categories. "
        "Second, a robust anomaly detector using Median Absolute Deviation, which achieves a 0.9901 ROC-AUC. "
        "Third, a decomposed forecaster that separates recurring commitments from daily burn, achieving a 13.24% median MAPE.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Why not use an on-device Small Language Model (SLM) for SMS parsing?\n"
        "A: An on-device SLM requires 1.5–2 GB RAM and takes 300–800 ms per message, draining battery on budget devices. Our linear model executes in 8 microseconds with ~6.3 KB RAM."
    )

# ==============================================================================
# SLIDE 9: Federated Learning & Distributed Differential Privacy
# ==============================================================================
def build_slide_9():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Federated Learning & Distributed Differential Privacy", "Collaborative Consensus & Rigorous Privacy Bounds")
    
    img_path = os.path.join(ASSETS_DIR, "fig_fl_aggregation_flow.png")
    if os.path.exists(img_path):
        slide.shapes.add_picture(img_path, Inches(0.8), Inches(1.55), Inches(6.0), Inches(5.3))
    
    # Right column with 2 cards
    add_card(slide, 7.0, 1.55, 5.533, 2.55, "THE 11-STEP TRAINING LIFECYCLE")
    tx1 = slide.shapes.add_textbox(Inches(7.2), Inches(1.95), Inches(5.1), Inches(2.05))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("1. Client Selection:", "Stratified sampling of K = 20 devices across 6 geographic metros."),
        ("2. Local SGD:", "12 epochs of mini-batch gradient descent with local learning rate η_l = 0.65."),
        ("3. Sensitivity Clipping:", "L2 norm bounded at C = 2.0 per client update (||Δw||_2 <= 2.0)."),
        ("4. Distributed DP & SecAgg+:", "Local Gaussian noise (σ = 1.2) added on-device + pairwise zero-sum masking."),
        ("5. Server Consensus:", "FedAvg aggregation with exponential server learning rate decay: η_s = 2.2 * 0.95^(t-1).")
    ], default_size=8.5)
    
    add_card(slide, 7.0, 4.25, 5.533, 2.6, "RÉNYI DP ACCOUNTING & REVIEWER DEFENSE")
    tx2 = slide.shapes.add_textbox(Inches(7.2), Inches(4.65), Inches(5.1), Inches(2.1))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Rényi DP Formulation:", "Tracks cumulative divergence across orders α in [1.1, 64] with sub-sampling ratio q = 0.20."),
        ("Reported Budget Result:", "ε = 6.0071 at δ = 10^-5 across 18 completed rounds."),
        ("Mathematical Cause of 0.007 Overshoot:", "Round 17 was at ε = 5.8866; completing Round 18 added discrete RDP divergence reaching 6.0071 (+0.11% discretization artifact)."),
        ("Engineering Remediation:", "Dynamic early stopping at Round 17 strictly enforces ε <= 6.000 while maintaining 91.35% validation accuracy.")
    ], default_size=8.5)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "Federated learning proceeds through an 11-step training round. Phones train locally using mini-batch SGD, clip parameter deltas to norm 2.0, "
        "add local Gaussian noise, and apply SecAgg+ masks. The server recovers the aggregate delta and updates canonical weights using server learning rate decay. "
        "Our Rényi DP accountant bounds privacy loss at epsilon = 6.007.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Why did epsilon reach 6.007 instead of strictly 6.0?\n"
        "A: That 0.007 overshoot is a round-boundary artifact from completing Round 18. Round 17 was at epsilon = 5.8866. Halting at Round 17 strictly enforces epsilon < 6.0 while maintaining 91.35% accuracy."
    )

# ==============================================================================
# SLIDE 10: Experimental Results & The 5 MLOps Quality Gates
# ==============================================================================
def build_slide_10():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Experimental Results & The 5 MLOps Quality Gates", "Model Governance, Verified Metrics & Production Rollout Gates")
    
    img_path = os.path.join(ASSETS_DIR, "fig3_convergence.png")
    if os.path.exists(img_path):
        slide.shapes.add_picture(img_path, Inches(0.8), Inches(1.55), Inches(5.4), Inches(5.3))
    
    # Right column with Scorecard Table & Details
    headers = ["MLOps Governance Gate", "Target SLA", "Verified Benchmark", "Gate Status"]
    rows = [
        ["1. Categorization Accuracy", "Acc >= 88.0%", "91.72% Validation Acc", "PASSED (Production Ready)"],
        ["2. Category Macro-F1", "F1 >= 0.850", "0.870 Macro-F1", "PASSED (Balanced Recall)"],
        ["3. 30-Day Forecast Error", "MAPE <= 15.0%", "13.24% Median MAPE", "PASSED (Reliable Liquidity)"],
        ["4. Anomaly ROC-AUC", "AUC >= 0.750", "0.9901 ROC-AUC", "PASSED (High-Fidelity MAD)"],
        ["5. Distilled Edge Latency", "Time <= 500 ms", "0.008 ms (8 µs)", "PASSED (58,000x Headroom)"]
    ]
    col_widths = [1.9, 1.1, 1.6, 1.533]
    add_table_custom(slide, 6.4, 1.55, 6.133, 3.3, headers, rows, col_widths, status_col_idx=3)
    
    add_card(slide, 6.4, 5.0, 6.133, 1.85, "AUTOMATED PRODUCTION GATE INVARIANT")
    tx = slide.shapes.add_textbox(Inches(6.6), Inches(5.4), Inches(5.7), Inches(1.35))
    tf = tx.text_frame
    tf.word_wrap = True
    style_text_block(tf, [
        ("Automated CI/CD Circuit Breaker:", "If any single metric fails during federated evaluation, the global checkpoint is rejected and prior verified weights are retained."),
        ("Substantial Safety Headroom:", "All 5 gates passed comfortably in Round 18, demonstrating production readiness."),
        ("Convergence Speed:", "Model achieved >88.0% baseline accuracy by Round 6, reaching 91.72% at Round 18.")
    ], default_size=8.5)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "Before any model checkpoint is accepted for fleet rollout, it must pass five automated MLOps governance gates. "
        "As shown in the scorecard, all five criteria passed with comfortable margins: 91.72% accuracy against an 88% threshold, "
        "0.870 Macro-F1, 13.24% forecast MAPE, 0.9901 anomaly AUC, and 0.008 ms edge latency.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: What occurs if a single gate fails during an intermediate training round?\n"
        "A: The deployment pipeline rejects the update, discards the candidate weights, and retains the previous verified model checkpoint."
    )

# ==============================================================================
# SLIDE 11: A/B Benchmark: Isolated Local vs. Federated Collaboration
# ==============================================================================
def build_slide_11():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "A/B Benchmark: Isolated Local vs. Federated Collaboration", "Quantifying the Federation Lift on Heterogeneous Clients")
    
    img_path = os.path.join(ASSETS_DIR, "fig5_regional_comparison.png")
    if os.path.exists(img_path):
        slide.shapes.add_picture(img_path, Inches(0.8), Inches(1.55), Inches(5.5), Inches(5.3))
    
    # Right column with 2 Cards
    add_card(slide, 6.5, 1.55, 6.033, 2.55, "A/B EXPERIMENT SETUP & EMPIRICAL RESULTS")
    tx1 = slide.shapes.add_textbox(Inches(6.7), Inches(1.95), Inches(5.6), Inches(2.05))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Equal Compute Baseline:", "100 devices trained locally in complete isolation for 216 epochs (identical total compute budget to 18 FL rounds x 12 epochs)."),
        ("Isolated Local-Only Training:", "82.60% Fleet Mean Accuracy (Wide variance: Min 67.98%, Max 87.67%, Std 4.8%)."),
        ("Collaborative Federated Learning:", "91.72% Fleet Mean Accuracy (Narrow variance: Min 90.07%, Max 92.01%, Std 0.5%)."),
        ("The Fleet Federation Lift:", "+9.12 percentage points (+9.12 pp) average accuracy boost across all 100 devices.")
    ], default_size=9.0)
    
    add_card(slide, 6.5, 4.25, 6.033, 2.6, "EQUITY & FAIRNESS FOR DISADVANTAGED DEVICES")
    tx2 = slide.shapes.add_textbox(Inches(6.7), Inches(4.65), Inches(5.6), Inches(2.1))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Massive Lift for Tail Devices:", "The lowest-performing isolated device was lifted from 67.98% to 90.07% (+22.09 pp gain!)."),
        ("Root Cause Analysis:", "Non-IID persona skew starves isolated devices of uncommon transaction categories (e.g., Medical, Education)."),
        ("Collaborative Representation Sharing:", "Federated consensus exposes local models to global representations without sharing sensitive raw data.")
    ], default_size=9.0)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "To quantify the utility of federation, we conducted an A/B benchmark against 100 devices training in isolation for the same 216 epochs. "
        "Isolated devices averaged 82.60% accuracy, with some lagging at 67.98% due to sparse personal history. "
        "Federated learning lifts fleet accuracy to 91.72%—a 9.12 percentage point gain—and elevates the worst-performing device to over 90%.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Why did isolated models exhibit such high variance?\n"
        "A: In non-IID settings, individual users frequently encounter merchant categories they have never transacted with before. Collaborative federated training provides exposure to collective representations without sharing private data."
    )

# ==============================================================================
# SLIDE 12: Knowledge Distillation & Edge Latency SLA
# ==============================================================================
def build_slide_12():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Knowledge Distillation & Edge Latency SLA", "Model Compression, Accuracy Disambiguation & Runtime Benchmark")
    
    w = 3.75
    add_card(slide, 0.8, 1.55, w, 5.3, "DISTILLATION PIPELINE")
    tx1 = slide.shapes.add_textbox(Inches(1.0), Inches(2.05), Inches(w - 0.4), Inches(4.6))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Teacher Model:", "Global consensus model trained via FedAvg (91.72% validation accuracy)."),
        ("Synthetic Feature Pool:", "1,000 label-free synthetic vectors sampled in cloud (zero user PII)."),
        ("Temperature Scaling:", "T = 3.0 smooths probability distribution targets for student supervision."),
        ("Loss Function:", "Kullback-Leibler (KL) divergence over soft probability targets."),
        ("Zero Data Egress:", "Phones download only distilled student weights.")
    ], default_size=9.0)
    
    add_card(slide, 4.8, 1.55, w, 5.3, "ACCURACY DISAMBIGUATION")
    tx2 = slide.shapes.add_textbox(Inches(5.0), Inches(2.05), Inches(w - 0.4), Inches(4.6))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Student–Teacher Agreement:", "83.7% Top-1 match rate on synthetic unlabeled vectors."),
        ("Generalization Accuracy:", "88.94% validation accuracy on real held-out transaction data."),
        ("Reviewer Clarification:", "Agreement measures match rate on synthetic proxy vectors; soft-target distillation acts as a regularizer, enabling the student to generalize effectively to 88.94% on real validation data."),
        ("Compression Benefit:", "Ensures instant model readiness across all edge clients.")
    ], default_size=9.0)
    
    add_card(slide, 8.8, 1.55, w, 5.3, "LATENCY SLA BENCHMARK")
    tx3 = slide.shapes.add_textbox(Inches(9.0), Inches(2.05), Inches(w - 0.4), Inches(4.6))
    tf3 = tx3.text_frame
    tf3.word_wrap = True
    style_text_block(tf3, [
        ("Measured Inference Latency:", "0.008 ms (8 microseconds) using time.perf_counter()."),
        ("Benchmarking Hardware:", "Apple Silicon ARM64 CPU, macOS Darwin, Python 3.12, Apple Accelerate BLAS/LAPACK."),
        ("Computational FLOPs:", "1,573 multiply-accumulate operations (<500 CPU cycles)."),
        ("SLA Headroom:", "Production SLA is 500 ms; BSI executes in 8 µs (>58,000x safety headroom).")
    ], default_size=9.0)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "To ensure the mobile client remains responsive, we perform cloud knowledge distillation. The global teacher model evaluates 1,000 synthetic, "
        "label-free feature vectors at temperature T = 3.0, training a mobile student model. The student achieves 83.7% top-1 agreement with the teacher "
        "and retains an 88.94% validation accuracy, while executing in just 8 microseconds on Apple Silicon ARM64 hardware.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Why does the student have 88.94% accuracy if teacher agreement is 83.7%?\n"
        "A: Agreement measures how often top-1 predictions match on synthetic data. On real validation distributions, soft-target distillation acts as a regularizer, enabling the student to generalize effectively."
    )

# ==============================================================================
# SLIDE 13: Population Econometrics & P2P Relational Debt Graph
# ==============================================================================
def build_slide_13():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Population Econometrics & P2P Relational Debt Graph", "Privacy-Safe Fleet Insights & Automated Debt Cycle Netting")
    
    img_path1 = os.path.join(ASSETS_DIR, "fig7_inequality_fragility.png")
    img_path2 = os.path.join(ASSETS_DIR, "fig8_cohorts_network.png")
    if os.path.exists(img_path1):
        slide.shapes.add_picture(img_path1, Inches(0.8), Inches(1.55), Inches(5.6), Inches(2.55))
    if os.path.exists(img_path2):
        slide.shapes.add_picture(img_path2, Inches(0.8), Inches(4.25), Inches(5.6), Inches(2.55))
        
    # Right column with 2 Cards
    add_card(slide, 6.6, 1.55, 5.933, 2.55, "MACROECONOMIC FLEET INDICATORS (ZERO RAW PII)")
    tx1 = slide.shapes.add_textbox(Inches(6.8), Inches(1.95), Inches(5.5), Inches(2.05))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Gini Inequality Coefficient:", "Calculated from privacy-safe category aggregates across 6 metros without accessing individual transaction logs."),
        ("HHI Concentration Index:", "Herfindahl-Hirschman Index < 1,500 across all 6 metros, confirming healthy merchant competition."),
        ("Regional PPP Indices:", "Quantifies relative purchasing power (Mumbai/Bangalore 1.18 vs. Chennai 0.89)."),
        ("4 Spending Cohorts:", "Identified via privacy-safe K-Means clustering over coarse aggregates.")
    ], default_size=8.5)
    
    add_card(slide, 6.6, 4.25, 5.933, 2.55, "RELATIONAL P2P DEBT MULTIGRAPH (networkx)")
    tx2 = slide.shapes.add_textbox(Inches(6.8), Inches(4.65), Inches(5.5), Inches(2.05))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Floating Debt Volume:", "Directed multigraph tracks ₹602,832 floating volume across 384 split transactions."),
        ("64.2% Bilateral Reciprocity:", "High mutual settlement rates observed within peer groups."),
        ("Debt Cycle Netting:", "Detects closed triangular loops (A -> B -> C -> A) to eliminate debt without liquidity friction."),
        ("Privacy Protection:", "Operates exclusively on user-consented split events explicitly logged for group settlement.")
    ], default_size=8.5)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "From privacy-safe aggregates, BSI computes population-level economic intelligence. We calculate Gini inequality indices, "
        "Herfindahl-Hirschman merchant concentration, and regional purchasing power parity. Additionally, our directed network graph tracks "
        "peer-to-peer split expenses, identifying triangular debt cycles that can be settled simultaneously without liquidity friction.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Does the P2P graph violate the privacy firewall?\n"
        "A: No. Split events are explicitly tagged by users for group settlement. Furthermore, only graph-level metrics (reciprocity ratios, component sizes) are surfaced to the central dashboard."
    )

# ==============================================================================
# SLIDE 14: Executive 7-Tab Analytical Dashboard & Mobile REST Bridge
# ==============================================================================
def build_slide_14():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Executive 7-Tab Analytical Dashboard & Mobile REST Bridge", "Production-Ready Web Console & Live Mobile Sync Bridge")
    
    img_dash = os.path.join(ASSETS_DIR, "dashboard_screenshot.png")
    img_mob = os.path.join(ASSETS_DIR, "mobile_app_mockup.png")
    
    if os.path.exists(img_dash):
        slide.shapes.add_picture(img_dash, Inches(0.8), Inches(1.55), Inches(4.8), Inches(5.3))
    if os.path.exists(img_mob):
        slide.shapes.add_picture(img_mob, Inches(5.8), Inches(1.55), Inches(3.1), Inches(5.3))
        
    # Right column with 2 Cards
    add_card(slide, 9.1, 1.55, 3.433, 2.55, "7-TAB WEB CONSOLE (PORT 5050)")
    tx1 = slide.shapes.add_textbox(Inches(9.25), Inches(1.95), Inches(3.1), Inches(2.05))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Executive Tabs:", "Overview, Federated AI, Privacy, Spend Trends, Analytics, Reconciliation, System/P2P."),
        ("8 Chart.js Visualizations:", "Bundled locally with zero external CDN dependencies for offline security."),
        ("Live Fleet Metrics:", "Visualizes fleet spend (₹20.68M), income (₹20.69M), and RDP privacy accounting.")
    ], default_size=8.5)
    
    add_card(slide, 9.1, 4.25, 3.433, 2.6, "MOBILE REST SYNC ENDPOINTS")
    tx2 = slide.shapes.add_textbox(Inches(9.25), Inches(4.65), Inches(3.1), Inches(2.1))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("GET /api/mobile/bootstrap:", "Downloads global weights (1,584 floats)."),
        ("POST /api/mobile/update:", "Submits clipped, DP-noised weight deltas."),
        ("POST /api/mobile/summary:", "Submits pre-aggregated coarse histograms."),
        ("POST /api/mobile/round/advance:", "Advances round and triggers FedAvg.")
    ], default_size=8.5)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "The central server provides a responsive 7-tab dashboard and five mobile sync endpoints. The dashboard visualizes fleet liquidity, "
        "diurnal curves, and privacy accounting. The mobile API allows real Android devices to connect over Wi-Fi or USB adb to download weights "
        "and upload updates in real time.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: Why run the server on port 5050 instead of port 5000?\n"
        "A: On macOS, port 5000 is occupied by the AirPlay Receiver daemon. Port 5050 avoids network binding conflicts."
    )

# ==============================================================================
# SLIDE 15: Individual Contributions, Limitations, Conclusion & Future Roadmap
# ==============================================================================
def build_slide_15():
    slide = prs.slides.add_slide(blank_layout)
    add_header(slide, "Individual Contributions, Limitations, Conclusion & Roadmap", "Team Evaluation, Scientific Boundaries & Future Extensions")
    
    w = 3.75
    add_card(slide, 0.8, 1.55, w, 5.3, "STUDENT CONTRIBUTIONS")
    tx1 = slide.shapes.add_textbox(Inches(1.0), Inches(2.05), Inches(w - 0.4), Inches(4.6))
    tf1 = tx1.text_frame
    tf1.word_wrap = True
    style_text_block(tf1, [
        ("Yashraj Sandeep Sakunde (230953172):", "Federated Learning core engine, Rényi DP accountant, server FedAvg orchestration, 5 MLOps deployment gates, slide deck lead."),
        ("Aditanshu Jayanta Sahu (230953444):", "143-D feature contract invariant, regex SMS parser, SQLCipher database encryption layer, MAD anomaly detector."),
        ("Anuj Shukla (230953470):", "Econometric statistics engine (Gini/HHI/PPP), NetworkX P2P debt multigraph, Flask REST API & 7-tab dashboard console.")
    ], default_size=9.0)
    
    add_card(slide, 4.8, 1.55, w, 5.3, "CURRENT SYSTEM LIMITATIONS")
    tx2 = slide.shapes.add_textbox(Inches(5.0), Inches(2.05), Inches(w - 0.4), Inches(4.6))
    tf2 = tx2.text_frame
    tf2.word_wrap = True
    style_text_block(tf2, [
        ("Simulation Fleet:", "Evaluated across 100 virtual simulated devices rather than 100 physical smartphones."),
        ("SecAgg+ Key Exchange:", "Implemented via PRNG zero-sum masks rather than full Diffie-Hellman cryptographic key agreement."),
        ("Transaction Stream:", "Tested on realistic synthetic Indian bank SMS templates rather than live commercial bank SMS feeds.")
    ], default_size=9.0)
    
    add_card(slide, 8.8, 1.55, w, 5.3, "FUTURE WORK & CONCLUSION")
    tx3 = slide.shapes.add_textbox(Inches(9.0), Inches(2.05), Inches(w - 0.4), Inches(4.6))
    tf3 = tx3.text_frame
    tf3.word_wrap = True
    style_text_block(tf3, [
        ("Native Flutter Mobile Client:", "Production release to Google Play Store with Android Keystore encryption."),
        ("Byzantine-Robust Aggregation:", "Integrate Multi-Krum and Bulyan algorithms to defend against malicious poisoned updates."),
        ("Post-Quantum Cryptography:", "Upgrade to lattice-based post-quantum secure aggregation (Kyber / Dilithium)."),
        ("Final Project Conclusion:", "BSI mathematically proves that consumer privacy and collective artificial intelligence can coexist, setting a new benchmark for compliant consumer fintech.")
    ], default_size=9.0)
    
    set_notes(slide,
        "SPEAKER SCRIPT:\n"
        "To conclude: our team divided responsibilities across the federated learning core, edge algorithms, and cloud econometric analytics. "
        "While our current 100-device simulation runs in Python, the mathematical and algorithmic foundations are fully validated. "
        "BSI establishes that personal finance management can be private by default, secure by design, and collectively intelligent. "
        "Thank you, and we welcome your questions.\n\n"
        "ANTICIPATED VIVA DEFENSE:\n"
        "Q: What is the single most important next step to commercialize BSI?\n"
        "A: Implementing Android READ_SMS permission flows with declared financial use justifications on the Google Play Store, backed by hardware Keystore SQLCipher storage."
    )

def main():
    print("Building 15-Slide Executive Presentation...")
    build_slide_1()
    build_slide_2()
    build_slide_3()
    build_slide_4()
    build_slide_5()
    build_slide_6()
    build_slide_7()
    build_slide_8()
    build_slide_9()
    build_slide_10()
    build_slide_11()
    build_slide_12()
    build_slide_13()
    build_slide_14()
    build_slide_15()
    
    prs.save(OUTPUT_PPTX)
    print(f"Presentation successfully saved to: {OUTPUT_PPTX}")
    print(f"Total slides generated: {len(prs.slides)}")

if __name__ == "__main__":
    main()
