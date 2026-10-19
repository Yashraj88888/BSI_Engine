import os
import json
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

# Paths
ROOT_DIR = os.path.abspath(".")
ASSETS_DIR = os.path.join(ROOT_DIR, "artifacts/report_assets")
DATA_PATH = os.path.join(ROOT_DIR, "artifacts/dashboard.json")
OUTPUT_DOCX = os.path.join(ROOT_DIR, "BSI_Comprehensive_Project_Report.docx")

# Load real telemetry data
with open(DATA_PATH, "r", encoding="utf-8") as f:
    dashboard_data = json.load(f)

# Professional Executive Color Palette
COLOR_NAVY = RGBColor(30, 58, 138)      # #1E3A8A - Primary Headers
COLOR_TEAL = RGBColor(13, 148, 136)     # #0D9488 - Secondary Accent
COLOR_SLATE = RGBColor(31, 41, 55)      # #1F2937 - Deep Charcoal Body Text
COLOR_MUTED = RGBColor(100, 116, 139)   # #64748B - Captions & Subtitles
HEX_NAVY = "1E3A8A"
HEX_LIGHT_BG = "F8FAFC"
HEX_BORDER = "CBD5E1"
HEX_CALLOUT_BG = "F8FAFC"
HEX_CALLOUT_BORDER = "2563EB"

TOTAL_BODY_WIDTH_DXA = 9360  # 6.5 inches = 9360 dxa (Page 8.5" - 2x1.0" margins)
DEFAULT_FONT = 'Calibri'

def format_run(run, name=DEFAULT_FONT, size_pt=10.5, color=None, bold=False, italic=False):
    """
    Applies exact typography both at python-docx level and raw XML rFonts level
    ensuring identical rendering across all Word versions and operating systems.
    """
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:ascii="{name}" w:hAnsi="{name}" w:cs="{name}"/>')
        rPr.insert(0, rFonts)
    else:
        rFonts.set(qn('w:ascii'), name)
        rFonts.set(qn('w:hAnsi'), name)
        rFonts.set(qn('w:cs'), name)
    return run

def set_cell_shading(cell, color_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn('w:shd'))
    if shd is not None:
        tcPr.remove(shd)
    shd_xml = f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{color_hex}"/>'
    tcPr.append(parse_xml(shd_xml))

def add_styled_heading(doc, text, level):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    
    if level == 1:
        p.paragraph_format.space_before = Pt(18)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(text)
        format_run(run, name=DEFAULT_FONT, size_pt=15.5, color=COLOR_NAVY, bold=True)
        # Professional bottom accent border under H1
        pBdr = parse_xml(
            f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="4" w:color="{HEX_NAVY}"/></w:pBdr>'
        )
        p._p.get_or_add_pPr().append(pBdr)
    elif level == 2:
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(text)
        format_run(run, name=DEFAULT_FONT, size_pt=12.5, color=COLOR_TEAL, bold=True)
    elif level == 3:
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(text)
        format_run(run, name=DEFAULT_FONT, size_pt=11, color=COLOR_SLATE, bold=True)
    return p

def add_styled_paragraph(doc, text="", bold_prefix=None, space_after=6, justify=True):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if justify:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        
    if bold_prefix:
        r_bold = p.add_run(bold_prefix)
        format_run(r_bold, name=DEFAULT_FONT, size_pt=10.5, color=COLOR_SLATE, bold=True)
    if text:
        r_text = p.add_run(text)
        format_run(r_text, name=DEFAULT_FONT, size_pt=10.5, color=COLOR_SLATE)
    return p

def add_bullet_point(doc, text, bold_prefix=None):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r_bold = p.add_run(bold_prefix)
        format_run(r_bold, name=DEFAULT_FONT, size_pt=10, color=COLOR_SLATE, bold=True)
    r_text = p.add_run(text)
    format_run(r_text, name=DEFAULT_FONT, size_pt=10, color=COLOR_SLATE)
    return p

def add_callout(doc, text, title=None, is_equation=False):
    """
    Creates an executive callout box perfectly aligned with the 9360 dxa margin.
    For equations and multi-line formulas, lines are left-aligned so they never force-stretch.
    For prose, text is fully justified.
    """
    tbl = doc.add_table(rows=1, cols=1)
    tbl.autofit = False
    
    # Replace tblPr with exact specifications
    tblPr_xml = f'''
    <w:tblPr {nsdecls("w")}>
        <w:tblW w:w="{TOTAL_BODY_WIDTH_DXA}" w:type="dxa"/>
        <w:jc w:val="left"/>
        <w:tblInd w:w="0" w:type="dxa"/>
        <w:tblBorders>
            <w:top w:val="none"/>
            <w:left w:val="single" w:sz="36" w:space="0" w:color="{HEX_CALLOUT_BORDER}"/>
            <w:bottom w:val="none"/>
            <w:right w:val="none"/>
            <w:insideH w:val="none"/>
            <w:insideV w:val="none"/>
        </w:tblBorders>
        <w:tblLayout w:type="fixed"/>
        <w:tblCellMar>
            <w:top w:w="120" w:type="dxa"/>
            <w:bottom w:w="120" w:type="dxa"/>
            <w:left w:w="180" w:type="dxa"/>
            <w:right w:w="160" w:type="dxa"/>
        </w:tblCellMar>
    </w:tblPr>
    '''
    tbl._tbl.replace(tbl._tbl.tblPr, parse_xml(tblPr_xml))
    
    # Configure tblGrid
    tblGrid = tbl._tbl.tblGrid
    for c in list(tblGrid):
        tblGrid.remove(c)
    tblGrid.append(parse_xml(f'<w:gridCol {nsdecls("w")} w:w="{TOTAL_BODY_WIDTH_DXA}"/>'))
    
    # Cell width and shading
    cell = tbl.cell(0, 0)
    tcPr = cell._tc.get_or_add_tcPr()
    tcW = tcPr.find(qn('w:tcW'))
    if tcW is not None:
        tcW.set(qn('w:w'), str(TOTAL_BODY_WIDTH_DXA))
        tcW.set(qn('w:type'), 'dxa')
    set_cell_shading(cell, HEX_CALLOUT_BG)
    
    # Prevent row split
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    
    # Paragraph content
    first_p = cell.paragraphs[0]
    first_p.paragraph_format.space_before = Pt(2)
    first_p.paragraph_format.space_after = Pt(2)
    first_p.paragraph_format.line_spacing = 1.15
    
    current_p = first_p
    if title:
        current_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r_title = current_p.add_run(title)
        format_run(r_title, name=DEFAULT_FONT, size_pt=10.5, color=COLOR_NAVY, bold=True)
        # Create a new paragraph for the body text
        current_p = cell.add_paragraph()
        current_p.paragraph_format.space_before = Pt(2)
        current_p.paragraph_format.space_after = Pt(2)
        current_p.paragraph_format.line_spacing = 1.15
    
    # Determine if text is multi-line or equation
    lines = [ln.strip() for ln in text.strip().split('\n') if ln.strip()]
    if is_equation or len(lines) > 1:
        # For equations or multi-line content, render line-by-line left-aligned
        for idx, line in enumerate(lines):
            p_line = current_p if idx == 0 else cell.add_paragraph()
            p_line.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p_line.paragraph_format.space_before = Pt(1)
            p_line.paragraph_format.space_after = Pt(2)
            p_line.paragraph_format.line_spacing = 1.15
            r_line = p_line.add_run(line)
            format_run(r_line, name=DEFAULT_FONT, size_pt=9.5, color=COLOR_SLATE, italic=True)
    else:
        # Single-block prose: justified
        current_p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r_txt = current_p.add_run(text.strip())
        format_run(r_txt, name=DEFAULT_FONT, size_pt=9.5, color=COLOR_SLATE, italic=True)
    
    # Clean spacer paragraph after callout
    p_after = doc.add_paragraph()
    p_after.paragraph_format.space_before = Pt(0)
    p_after.paragraph_format.space_after = Pt(6)

def add_figure(doc, img_path, caption, width=Inches(6.5)):
    if not os.path.exists(img_path):
        print(f"Warning: image {img_path} not found")
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    run_img = p_img.add_run()
    run_img.add_picture(img_path, width=width)
    
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(10)
    run_cap = p_cap.add_run(caption)
    format_run(run_cap, name=DEFAULT_FONT, size_pt=9, color=COLOR_MUTED, italic=True)

def add_photo_placeholder(doc, title, description, caption=None, width_dxa=TOTAL_BODY_WIDTH_DXA, height_pt=170, aspect_hint='6.5" × 2.5" (300 DPI)'):
    """
    Creates an executive framed placeholder box with dashed borders, light shading,
    centered camera icon, detailed photo requirements, and an official figure caption.
    Users can paste or affix photos directly into this slot.
    """
    tbl = doc.add_table(rows=1, cols=1)
    tbl.autofit = False
    
    tblPr_xml = f'''
    <w:tblPr {nsdecls("w")}>
        <w:tblW w:w="{width_dxa}" w:type="dxa"/>
        <w:jc w:val="left"/>
        <w:tblInd w:w="0" w:type="dxa"/>
        <w:tblBorders>
            <w:top w:val="dashed" w:sz="12" w:space="0" w:color="64748B"/>
            <w:left w:val="dashed" w:sz="12" w:space="0" w:color="64748B"/>
            <w:bottom w:val="dashed" w:sz="12" w:space="0" w:color="64748B"/>
            <w:right w:val="dashed" w:sz="12" w:space="0" w:color="64748B"/>
        </w:tblBorders>
        <w:tblLayout w:type="fixed"/>
        <w:tblCellMar>
            <w:top w:w="160" w:type="dxa"/>
            <w:bottom w:w="160" w:type="dxa"/>
            <w:left w:w="200" w:type="dxa"/>
            <w:right w:w="200" w:type="dxa"/>
        </w:tblCellMar>
    </w:tblPr>
    '''
    tbl._tbl.replace(tbl._tbl.tblPr, parse_xml(tblPr_xml))
    
    tblGrid = tbl._tbl.tblGrid
    for c in list(tblGrid):
        tblGrid.remove(c)
    tblGrid.append(parse_xml(f'<w:gridCol {nsdecls("w")} w:w="{width_dxa}"/>'))
    
    row = tbl.rows[0]
    trPr = row._tr.get_or_add_trPr()
    # height_pt to dxa (1 pt = 20 dxa)
    h_dxa = int(height_pt * 20)
    trHeight = parse_xml(f'<w:trHeight {nsdecls("w")} w:val="{h_dxa}" w:hRule="atLeast"/>')
    trPr.append(trHeight)
    
    cell = row.cells[0]
    tcPr = cell._tc.get_or_add_tcPr()
    tcW = tcPr.find(qn('w:tcW'))
    if tcW is not None:
        tcW.set(qn('w:w'), str(width_dxa))
        tcW.set(qn('w:type'), 'dxa')
    set_cell_shading(cell, "F8FAFC")
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    
    p1 = cell.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.space_before = Pt(8)
    p1.paragraph_format.space_after = Pt(2)
    r_cam = p1.add_run("📷 [ PHOTO / SCREENSHOT RESERVED SPACE ]")
    format_run(r_cam, name=DEFAULT_FONT, size_pt=11, color=COLOR_NAVY, bold=True)
    
    p2 = cell.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_before = Pt(2)
    p2.paragraph_format.space_after = Pt(2)
    r_t = p2.add_run(title)
    format_run(r_t, name=DEFAULT_FONT, size_pt=10, color=COLOR_TEAL, bold=True)
    
    p3 = cell.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p3.paragraph_format.space_before = Pt(2)
    p3.paragraph_format.space_after = Pt(2)
    r_d = p3.add_run(description)
    format_run(r_d, name=DEFAULT_FONT, size_pt=9, color=COLOR_SLATE, italic=True)
    
    p4 = cell.add_paragraph()
    p4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p4.paragraph_format.space_before = Pt(2)
    p4.paragraph_format.space_after = Pt(8)
    r_dim = p4.add_run(f"Recommended Dimensions: {aspect_hint} | Format: PNG / JPG High Resolution")
    format_run(r_dim, name=DEFAULT_FONT, size_pt=8, color=COLOR_MUTED)
    
    if caption:
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(4)
        p_cap.paragraph_format.space_after = Pt(10)
        run_cap = p_cap.add_run(caption)
        format_run(run_cap, name=DEFAULT_FONT, size_pt=9, color=COLOR_MUTED, italic=True)
    else:
        p_after = doc.add_paragraph()
        p_after.paragraph_format.space_before = Pt(0)
        p_after.paragraph_format.space_after = Pt(6)

def add_styled_table(doc, headers, data, col_dxa_widths):
    """
    Creates a perfectly aligned table matching the 9360 dxa (6.5 inch) text margins.
    col_dxa_widths: list of integer dxa widths that sum to exactly 9360.
    """
    assert sum(col_dxa_widths) == TOTAL_BODY_WIDTH_DXA, (
        f"Sum of col_dxa_widths ({sum(col_dxa_widths)}) must equal TOTAL_BODY_WIDTH_DXA ({TOTAL_BODY_WIDTH_DXA})"
    )
    
    tbl = doc.add_table(rows=len(data) + 1, cols=len(headers))
    tbl.autofit = False
    
    # 1. Cleanly replace tblPr with exact OpenXML attributes
    tblPr_xml = f'''
    <w:tblPr {nsdecls("w")}>
        <w:tblW w:w="{TOTAL_BODY_WIDTH_DXA}" w:type="dxa"/>
        <w:jc w:val="left"/>
        <w:tblInd w:w="0" w:type="dxa"/>
        <w:tblBorders>
            <w:top w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
            <w:left w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
            <w:bottom w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
            <w:right w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
            <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
            <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
        </w:tblBorders>
        <w:tblLayout w:type="fixed"/>
        <w:tblCellMar>
            <w:top w:w="100" w:type="dxa"/>
            <w:bottom w:w="100" w:type="dxa"/>
            <w:left w:w="140" w:type="dxa"/>
            <w:right w:w="140" w:type="dxa"/>
        </w:tblCellMar>
    </w:tblPr>
    '''
    tbl._tbl.replace(tbl._tbl.tblPr, parse_xml(tblPr_xml))
    
    # 2. Update existing tblGrid
    tblGrid = tbl._tbl.tblGrid
    for c in list(tblGrid):
        tblGrid.remove(c)
    for w in col_dxa_widths:
        tblGrid.append(parse_xml(f'<w:gridCol {nsdecls("w")} w:w="{w}"/>'))
    
    # 3. Header Row Setup
    hdr_row = tbl.rows[0]
    trPr_hdr = hdr_row._tr.get_or_add_trPr()
    trPr_hdr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr_hdr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    
    for idx, heading in enumerate(headers):
        cell = hdr_row.cells[idx]
        tcPr = cell._tc.get_or_add_tcPr()
        tcW = tcPr.find(qn('w:tcW'))
        if tcW is not None:
            tcW.set(qn('w:w'), str(col_dxa_widths[idx]))
            tcW.set(qn('w:type'), 'dxa')
        
        set_cell_shading(cell, HEX_NAVY)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.05
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(heading)
        format_run(r, name=DEFAULT_FONT, size_pt=9.5, color=RGBColor(255, 255, 255), bold=True)

    # 4. Data Rows Setup
    for r_idx, row_values in enumerate(data):
        row = tbl.rows[r_idx + 1]
        trPr = row._tr.get_or_add_trPr()
        trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        
        bg_color = HEX_LIGHT_BG if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_values):
            cell = row.cells[c_idx]
            tcPr = cell._tc.get_or_add_tcPr()
            tcW = tcPr.find(qn('w:tcW'))
            if tcW is not None:
                tcW.set(qn('w:w'), str(col_dxa_widths[c_idx]))
                tcW.set(qn('w:type'), 'dxa')
            
            set_cell_shading(cell, bg_color)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.05
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(val))
            format_run(r, name=DEFAULT_FONT, size_pt=9, color=COLOR_SLATE)

    p_after = doc.add_paragraph()
    p_after.paragraph_format.space_before = Pt(0)
    p_after.paragraph_format.space_after = Pt(8)
    return tbl

print("Optimized report_utils compiled successfully.")
