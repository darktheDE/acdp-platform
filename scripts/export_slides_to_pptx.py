#!/usr/bin/env python3
"""
export_slides_to_pptx.py - Export docs/academic/Slide_BaoVe_TLCN.html to PowerPoint (.pptx).

Modes:
  --mode native (default): True editable/selectable native PowerPoint shapes, tables, textboxes,
                           inline bold/italic runs, crisp embedded PNGs, and Speaker Notes,
                           measured directly from Playwright DOM at 1920x1080.
  --mode raster          : Optional 4K (3840x2160) raster screenshot export with Speaker Notes.

Usage:
    uv run --with python-pptx python scripts/export_slides_to_pptx.py
    uv run --with python-pptx python scripts/export_slides_to_pptx.py --mode raster
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import io
import re
import sys
from pathlib import Path
from typing import Any

from PIL import Image
from playwright.sync_api import sync_playwright
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "docs" / "academic" / "Slide_BaoVe_TLCN.html"
OUT_PPTX = ROOT / "docs" / "academic" / "Slide_BaoVe_TLCN.pptx"
BUILD_SCRIPT = ROOT / "scripts" / "build_tlcn_slides.py"
BG_PNG_PATH = Path(r"D:\Code\final-thesis\Quy dinh bao cao\RTIC - HCMUTE.png")

SLIDE_WIDTH_PX = 1920
SLIDE_HEIGHT_PX = 1080
EMU_PER_PX = 9525  # 1920 * 9525 = 18288000 EMU = 20.00 in; 1080 * 9525 = 10287000 EMU = 11.25 in
SLIDE_WIDTH_IN = 20.0
SLIDE_HEIGHT_IN = 11.25
FONT_NAME = "Calibri"
MAX_PNG_TOTAL_BYTES = 20 * 1024 * 1024

TEXT_SELECTORS = [
    ".cover-univ",
    ".cover-faculty",
    ".cover-tag",
    ".cover-title-vi",
    ".cover-title-en",
    ".cp-label",
    ".cp-line",
    ".cover-date",
    ".s-title",
    ".s-subtitle",
    ".s-footer",
    ".info-label",
    ".info-name",
    ".info-meta",
    ".info-student-row",
    ".sub-heading",
    ".agenda-idx",
    ".agenda-head",
    ".agenda-sub",
    ".agenda-range",
    ".cell-idx",
    ".cell-title",
    ".cell-desc",
    ".audience-line",
    ".clean-bullets li",
    ".diagram-caption",
    ".ipo-heading",
    ".ipo-keywords",
    ".ipo-sep",
    ".kpi-num",
    ".kpi-cap",
    ".col-heading",
    ".ref-num",
    ".ref-row > span:last-child",
    ".thanks-heading",
    ".thanks-desc",
    ".thanks-qa",
    ".thanks-contact > div",
]

DOM_EXTRACT_JS = r"""
(textSelectors) => {
  const slide = document.querySelector('section.slide.active');
  if (!slide) return null;

  function parseRgba(str) {
    if (!str) return null;
    const m = str.match(/rgba?\(\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\s*\)/i);
    if (!m) return null;
    return {
      r: Math.round(parseFloat(m[1])),
      g: Math.round(parseFloat(m[2])),
      b: Math.round(parseFloat(m[3])),
      a: m[4] === undefined ? 1 : parseFloat(m[4]),
    };
  }

  function rectObj(el) {
    const r = el.getBoundingClientRect();
    return { x: r.left, y: r.top, w: r.width, h: r.height };
  }

  function collectRuns(rootEl, defaultBold, defaultItalic, defaultColor, defaultSize) {
    const runs = [];
    function walk(node, bold, italic, color, sizePx) {
      if (node.nodeType === Node.TEXT_NODE) {
        let txt = node.nodeValue || '';
        // Collapse ASCII whitespace sequences (preserve \u00a0 non-breaking spaces)
        txt = txt.replace(/[ \t\r\n]+/g, ' ');
        if (txt.length > 0) {
          runs.push({ text: txt, bold, italic, color, sizePx });
        }
        return;
      }
      if (node.nodeType !== Node.ELEMENT_NODE) return;
      const cs = getComputedStyle(node);
      if (cs.display === 'none' || cs.visibility === 'hidden') return;
      const fw = cs.fontWeight;
      const isBold = bold || fw === 'bold' || parseInt(fw, 10) >= 600 || node.tagName === 'STRONG' || node.tagName === 'B';
      const isItalic = italic || cs.fontStyle === 'italic' || node.tagName === 'EM' || node.tagName === 'I';
      const col = parseRgba(cs.color) || color;
      const sz = parseFloat(cs.fontSize) || sizePx;
      for (const child of node.childNodes) {
        walk(child, isBold, isItalic, col, sz);
      }
    }
    walk(rootEl, defaultBold, defaultItalic, defaultColor, defaultSize);
    if (runs.length > 0) {
      runs[0].text = runs[0].text.replace(/^ +/, '');
      runs[runs.length - 1].text = runs[runs.length - 1].text.replace(/ +$/, '');
    }
    return runs.filter(r => r.text.length > 0);
  }

  function extractLineRects(el, side) {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    const w = parseFloat(cs[`border${side}Width`]) || 0;
    const col = parseRgba(cs[`border${side}Color`]);
    if (w <= 0 || !col || col.a <= 0.01) return null;
    if (side === 'Top') return { x: r.left, y: r.top, w: r.width, h: w, fill: col };
    if (side === 'Bottom') return { x: r.left, y: r.bottom - w, w: r.width, h: w, fill: col };
    if (side === 'Left') return { x: r.left, y: r.top, w: w, h: r.height, fill: col };
    if (side === 'Right') return { x: r.right - w, y: r.top, w: w, h: r.height, fill: col };
    return null;
  }

  // 1. Flat surface boxes
  const boxes = [];
  for (const sel of ['.diagram-frame', '.ipo-bar', '.ui-fig']) {
    for (const el of slide.querySelectorAll(sel)) {
      const r = rectObj(el);
      if (r.w <= 0 || r.h <= 0) continue;
      const cs = getComputedStyle(el);
      boxes.push({
        x: r.x, y: r.y, w: r.w, h: r.h,
        fill: parseRgba(cs.backgroundColor) || { r: 255, g: 255, b: 255, a: 1 },
        borderColor: parseRgba(cs.borderTopColor) || { r: 203, g: 213, b: 225, a: 1 },
        borderWidth: parseFloat(cs.borderTopWidth) || 1,
        topAccentWidth: sel === '.ipo-bar' ? (parseFloat(cs.borderTopWidth) || 3) : 0,
        topAccentColor: sel === '.ipo-bar' ? (parseRgba(cs.borderTopColor) || { r: 31, g: 73, b: 125, a: 1 }) : null,
      });
    }
  }

  // 2. Thin hairline rules & CSS section borders
  const rules = [];
  for (const sel of ['.s-title-rule', '.cover-rule', '.col-divider']) {
    for (const el of slide.querySelectorAll(sel)) {
      const r = rectObj(el);
      if (r.w <= 0 || r.h <= 0) continue;
      const cs = getComputedStyle(el);
      rules.push({ x: r.x, y: r.y, w: r.w, h: r.h, fill: parseRgba(cs.backgroundColor) || { r: 31, g: 73, b: 125, a: 1 } });
    }
  }
  const borderMap = [
    ['.flat-cell', ['Top']],
    ['.agenda-wrap', ['Top']],
    ['.agenda-item', ['Bottom']],
    ['.info-grid-2', ['Bottom']],
    ['.audience-line', ['Top']],
    ['.kpi-row', ['Top']],
    ['.cols-3-clean', ['Top']],
    ['.refs-2col', ['Top', 'Bottom']],
    ['.ipo-zone-mid', ['Left', 'Right']],
  ];
  for (const [sel, sides] of borderMap) {
    for (const el of slide.querySelectorAll(sel)) {
      for (const side of sides) {
        const line = extractLineRects(el, side);
        if (line) rules.push(line);
      }
    }
  }

  // 3. Embedded images (exact object-fit: contain box)
  const images = [];
  for (const im of slide.querySelectorAll('img')) {
    const r = rectObj(im);
    if (r.w <= 0 || r.h <= 0 || !im.naturalWidth || !im.naturalHeight) continue;
    const cs = getComputedStyle(im);
    let drawX = r.x, drawY = r.y, drawW = r.w, drawH = r.h;
    if (cs.objectFit === 'contain') {
      const natRatio = im.naturalWidth / im.naturalHeight;
      const boxRatio = r.w / r.h;
      if (natRatio > boxRatio) {
        drawW = r.w;
        drawH = r.w / natRatio;
        drawY = r.y + (r.h - drawH) / 2;
      } else {
        drawH = r.h;
        drawW = r.h * natRatio;
        drawX = r.x + (r.w - drawW) / 2;
      }
    }
    const bw = parseFloat(cs.borderTopWidth) || 0;
    const bc = parseRgba(cs.borderTopColor);
    images.push({
      src: im.getAttribute('src') || '',
      x: drawX, y: drawY, w: drawW, h: drawH,
      borderWidth: bw,
      borderColor: (bw > 0 && bc && bc.a > 0.01) ? bc : null,
    });
  }

  // 4. Native tables (.acad-table)
  const tables = [];
  for (const tbl of slide.querySelectorAll('.acad-table')) {
    const tr = rectObj(tbl);
    if (tr.w <= 0 || tr.h <= 0) continue;
    const headRow = tbl.querySelector('thead tr');
    const colWidths = headRow
      ? Array.from(headRow.children).map(th => th.getBoundingClientRect().width)
      : [];
    const allRows = Array.from(tbl.querySelectorAll('tr'));
    const rows = allRows.map((rowEl, rIdx) => {
      const isHeader = !!rowEl.closest('thead');
      const cells = Array.from(rowEl.children).map(cell => {
        const cs = getComputedStyle(cell);
        const col = parseRgba(cs.color) || { r: 30, g: 41, b: 59, a: 1 };
        const sz = parseFloat(cs.fontSize) || 22;
        const bold = isHeader || parseInt(cs.fontWeight, 10) >= 600 || cs.fontWeight === 'bold';
        return {
          runs: collectRuns(cell, bold, cs.fontStyle === 'italic', col, sz),
          align: cs.textAlign || 'left',
          padTop: parseFloat(cs.paddingTop) || 12,
          padRight: parseFloat(cs.paddingRight) || 14,
          padBottom: parseFloat(cs.paddingBottom) || 12,
          padLeft: parseFloat(cs.paddingLeft) || 14,
          bg: parseRgba(cs.backgroundColor),
        };
      });
      return {
        height: rowEl.getBoundingClientRect().height,
        isHeader,
        isLast: rIdx === allRows.length - 1,
        cells,
      };
    });
    tables.push({ x: tr.x, y: tr.y, w: tr.w, h: tr.h, colWidths, rows });
  }

  // 5. Native text blocks outside tables
  const texts = [];
  const seen = new Set();
  for (const sel of textSelectors) {
    for (const el of slide.querySelectorAll(sel)) {
      if (seen.has(el) || el.closest('table')) continue;
      const r = rectObj(el);
      if (r.w <= 0 || r.h <= 0) continue;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const defaultCol = parseRgba(cs.color) || { r: 17, g: 24, b: 39, a: 1 };
      const defaultSize = parseFloat(cs.fontSize) || 22;
      const defaultBold = parseInt(cs.fontWeight, 10) >= 600 || cs.fontWeight === 'bold';
      const defaultItalic = cs.fontStyle === 'italic';
      const runs = collectRuns(el, defaultBold, defaultItalic, defaultCol, defaultSize);
      if (runs.length === 0) continue;

      seen.add(el);
      const lhRaw = parseFloat(cs.lineHeight);
      const lineSpacing = (!isNaN(lhRaw) && defaultSize > 0) ? Math.max(1.0, Math.min(2.0, lhRaw / defaultSize)) : 1.25;

      // Exact centering alignment for footer/cover/kpi/caption elements
      let align = cs.textAlign || 'left';
      if (sel === '.s-footer' || sel === '.diagram-caption' || sel === '.kpi-num' || sel === '.kpi-cap') {
        align = 'center';
      } else if (sel === '.ipo-sep') {
        align = 'center';
      } else if (sel === '.agenda-range') {
        align = 'right';
      }

      texts.push({
        selector: sel,
        x: r.x,
        y: r.y,
        w: r.w,
        h: r.h,
        align,
        valign: (sel === '.ipo-sep') ? 'middle' : 'top',
        lineSpacing,
        isBullet: sel === '.clean-bullets li',
        runs,
      });
    }
  }

  return { boxes, rules, images, tables, texts };
}
"""


def px_to_emu(px: float) -> int:
    return int(round(px * EMU_PER_PX))


def px_to_pt(px: float) -> float:
    return round(px * 0.75, 1)


def rgb_from_dict(d: dict[str, Any] | None, fallback: tuple[int, int, int] = (31, 73, 125)) -> RGBColor:
    if not d:
        return RGBColor(*fallback)
    return RGBColor(int(d["r"]), int(d["g"]), int(d["b"]))


def strip_shape_shadow(shape: Any) -> None:
    shape.shadow.inherit = False
    sp = shape._element
    sp_pr = sp.spPr
    for old in sp_pr.findall(qn("a:effectLst")):
        sp_pr.remove(old)
    sp_pr.append(OxmlElement("a:effectLst"))
    # Clear PowerPoint theme style effectRef (idx="2" draws a drop shadow in PowerPoint & LibreOffice)
    p_style = sp.find(qn("p:style"))
    if p_style is not None:
        eff_ref = p_style.find(qn("a:effectRef"))
        if eff_ref is not None:
            eff_ref.set("idx", "0")


def blend_with_white(color: dict[str, Any] | None) -> RGBColor:
    """Blend semi-transparent fill with white for clean PowerPoint rendering."""
    if not color:
        return RGBColor(255, 255, 255)
    a = float(color.get("a", 1.0))
    r = round(color["r"] * a + 255 * (1 - a))
    g = round(color["g"] * a + 255 * (1 - a))
    b = round(color["b"] * a + 255 * (1 - a))
    return RGBColor(min(255, r), min(255, g), min(255, b))


def set_cell_border(tc: Any, side: str, hex_color: str | None, width_pt: float = 0.75) -> None:
    """Set a single cell border ('lnL', 'lnR', 'lnT', 'lnB') or noFill when hex_color is None."""
    tc_pr = tc.get_or_add_tcPr()
    tag = qn(f"a:{side}")
    for old in tc_pr.findall(tag):
        tc_pr.remove(old)
    ln = OxmlElement(f"a:{side}")
    if hex_color is None:
        ln.set("w", "0")
        ln.append(OxmlElement("a:noFill"))
    else:
        ln.set("w", str(int(round(width_pt * 12700))))
        ln.set("cap", "flat")
        ln.set("cmpd", "sng")
        ln.set("algn", "ctr")
        solid = OxmlElement("a:solidFill")
        srgb = OxmlElement("a:srgbClr")
        srgb.set("val", hex_color.lstrip("#").upper())
        solid.append(srgb)
        ln.append(solid)
        prst = OxmlElement("a:prstDash")
        prst.set("val", "solid")
        ln.append(prst)
    tc_pr.append(ln)


def load_speaker_notes() -> list[dict[str, str]]:
    spec = importlib.util.spec_from_file_location("build_tlcn_slides", BUILD_SCRIPT)
    if spec is None or spec.loader is None:
        return []
    mod = importlib.util.module_from_spec(spec)
    sys.modules["build_tlcn_slides"] = mod
    spec.loader.exec_module(mod)
    return list(getattr(mod, "SPEAKER_NOTES", []))


def attach_notes(slide: Any, notes: list[dict[str, str]], idx: int) -> None:
    if idx >= len(notes):
        return
    info = notes[idx]
    presenter = info.get("presenter", "").strip()
    body = info.get("notes", "").strip()
    lines = []
    if presenter and presenter != "—":
        lines.append(f"Người trình bày: {presenter}")
    if body:
        lines.append(body)
    if lines:
        slide.notes_slide.notes_text_frame.text = "\n".join(lines)


def decode_data_uri_png(src: str) -> bytes | None:
    m = re.match(r"^data:image/[^;]+;base64,(.+)$", src, flags=re.DOTALL)
    if not m:
        return None
    return base64.b64decode(m.group(1))


def add_native_table(slide: Any, tbl_data: dict[str, Any]) -> None:
    rows = tbl_data["rows"]
    if not rows:
        return
    nrows = len(rows)
    ncols = len(rows[0]["cells"])
    tbl_shape = slide.shapes.add_table(
        nrows,
        ncols,
        px_to_emu(tbl_data["x"]),
        px_to_emu(tbl_data["y"]),
        px_to_emu(tbl_data["w"]),
        px_to_emu(tbl_data["h"]),
    )
    table = tbl_shape.table

    # Disable PowerPoint built-in banded/theme styling so our explicit borders/fills render faithfully
    tbl_pr = table._tbl.tblPr
    for attr in ("bandRow", "firstRow", "bandCol", "firstCol", "lastRow", "lastCol"):
        tbl_pr.set(attr, "0")
    for style_id in list(tbl_pr.findall(qn("a:tableStyleId"))):
        tbl_pr.remove(style_id)

    # Set column widths
    col_widths = tbl_data.get("colWidths") or []
    if len(col_widths) == ncols:
        scale = tbl_data["w"] / max(1.0, sum(col_widths))
        for c_idx, cw in enumerate(col_widths):
            table.columns[c_idx].width = px_to_emu(cw * scale)

    # Populate rows & cells
    for r_idx, row in enumerate(rows):
        table.rows[r_idx].height = px_to_emu(row["height"])
        is_header = row["isHeader"]
        is_last = row["isLast"]
        for c_idx, c_data in enumerate(row["cells"]):
            cell = table.cell(r_idx, c_idx)
            cell.margin_left = px_to_emu(c_data["padLeft"])
            cell.margin_right = px_to_emu(c_data["padRight"])
            cell.margin_top = px_to_emu(c_data["padTop"])
            cell.margin_bottom = px_to_emu(c_data["padBottom"])
            cell.vertical_anchor = MSO_ANCHOR.TOP if not is_header else MSO_ANCHOR.MIDDLE

            cell.fill.solid()
            if is_header:
                cell.fill.fore_color.rgb = RGBColor(0xEA, 0xF0, 0xF6)
            else:
                cell.fill.fore_color.rgb = RGBColor(0xFB, 0xFC, 0xFE)

            # Horizontal-only academic borders
            tc = cell._tc
            set_cell_border(tc, "lnL", None)
            set_cell_border(tc, "lnR", None)
            if is_header:
                set_cell_border(tc, "lnT", "1F497D", 1.75)
                set_cell_border(tc, "lnB", "1F497D", 1.5)
            elif is_last:
                set_cell_border(tc, "lnT", None)
                set_cell_border(tc, "lnB", "1F497D", 1.75)
            else:
                set_cell_border(tc, "lnT", None)
                set_cell_border(tc, "lnB", "CBD5E1", 0.75)

            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.space_before = Pt(0)
            p.space_after = Pt(0)
            p.line_spacing = 1.25
            align = c_data["align"]
            if align == "center":
                p.alignment = PP_ALIGN.CENTER
            elif align == "right":
                p.alignment = PP_ALIGN.RIGHT
            else:
                p.alignment = PP_ALIGN.LEFT

            for r_info in c_data["runs"]:
                run = p.add_run()
                run.text = r_info["text"]
                run.font.name = FONT_NAME
                run.font.size = Pt(px_to_pt(r_info["sizePx"]))
                run.font.bold = bool(r_info["bold"])
                run.font.italic = bool(r_info["italic"])
                run.font.color.rgb = rgb_from_dict(r_info["color"], (30, 41, 59))


def add_native_textbox(slide: Any, t_data: dict[str, Any]) -> None:
    x = float(t_data["x"])
    y = float(t_data["y"])
    w = float(t_data["w"])
    h = float(t_data["h"])
    align = t_data["align"]
    is_bullet = bool(t_data["isBullet"])

    # Keep IPO keyword boxes strictly inside their own column hairlines
    if t_data.get("selector") == ".ipo-keywords":
        w = min(w + 6.0, SLIDE_WIDTH_PX - x - 8.0)
    elif is_bullet:
        x = max(0.0, x - 22.0)
        w = min(w + 42.0, SLIDE_WIDTH_PX - x - 8.0)
    elif align == "center":
        x = max(0.0, x - 34.0)
        w = min(w + 68.0, SLIDE_WIDTH_PX - x)
    elif align == "right":
        x = max(0.0, x - 28.0)
        w = w + 28.0
    else:
        w = min(w + 24.0, SLIDE_WIDTH_PX - x - 8.0)

    # Extra vertical slack so PowerPoint never clips descenders on single-line titles/footers
    h = h + 10.0

    tb = slide.shapes.add_textbox(px_to_emu(x), px_to_emu(y), px_to_emu(w), px_to_emu(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE if t_data.get("valign") == "middle" else MSO_ANCHOR.TOP

    p = tf.paragraphs[0]
    p.space_before = Pt(0)
    p.space_after = Pt(0)
    p.line_spacing = float(t_data.get("lineSpacing", 1.2))
    if align == "center":
        p.alignment = PP_ALIGN.CENTER
    elif align == "right":
        p.alignment = PP_ALIGN.RIGHT
    else:
        p.alignment = PP_ALIGN.LEFT

    if is_bullet:
        b_run = p.add_run()
        b_run.text = "•  "
        b_run.font.name = FONT_NAME
        first_sz = t_data["runs"][0]["sizePx"] if t_data["runs"] else 24
        b_run.font.size = Pt(px_to_pt(first_sz))
        b_run.font.bold = True
        b_run.font.color.rgb = RGBColor(0x1F, 0x49, 0x7D)

    for r_info in t_data["runs"]:
        run = p.add_run()
        run.text = r_info["text"]
        run.font.name = FONT_NAME
        run.font.size = Pt(px_to_pt(r_info["sizePx"]))
        run.font.bold = bool(r_info["bold"])
        run.font.italic = bool(r_info["italic"])
        run.font.color.rgb = rgb_from_dict(r_info["color"], (17, 24, 39))


def export_native_pptx(html_path: Path, out_path: Path, notes: list[dict[str, str]]) -> None:
    if not html_path.exists():
        raise FileNotFoundError(f"HTML slide deck not found: {html_path}")
    if not BG_PNG_PATH.exists():
        raise FileNotFoundError(f"Background PNG not found: {BG_PNG_PATH}")

    bg_bytes = BG_PNG_PATH.read_bytes()

    print("[1/3] Extracting DOM geometry & text runs via Playwright (1920x1080)...")
    slides_data: list[dict[str, Any]] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": SLIDE_WIDTH_PX, "height": SLIDE_HEIGHT_PX})
        page.goto(html_path.as_uri(), wait_until="networkidle")
        page.wait_for_timeout(200)
        total = page.locator("section.slide").count()
        for idx in range(total):
            page.evaluate(f"window.goToSlide({idx})")
            page.wait_for_timeout(60)
            data = page.evaluate(DOM_EXTRACT_JS, TEXT_SELECTORS)
            slides_data.append(data)
            print(
                f"      - Slide {idx + 1:02d}/{total}: "
                f"boxes={len(data['boxes'])}, rules={len(data['rules'])}, "
                f"imgs={len(data['images'])}, tables={len(data['tables'])}, texts={len(data['texts'])}"
            )
        browser.close()

    print(f"[2/3] Building native editable PPTX ({SLIDE_WIDTH_IN:.2f} x {SLIDE_HEIGHT_IN:.2f} in)...")
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_WIDTH_IN)
    prs.slide_height = Inches(SLIDE_HEIGHT_IN)
    blank_layout = prs.slide_layouts[6]

    for idx, data in enumerate(slides_data):
        slide = prs.slides.add_slide(blank_layout)

        # Layer 1: Exact official RTIC - HCMUTE.png background
        slide.shapes.add_picture(
            io.BytesIO(bg_bytes),
            left=0,
            top=0,
            width=prs.slide_width,
            height=prs.slide_height,
        )

        # Layer 2: Flat surface boxes
        for bx in data["boxes"]:
            shp = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE,
                px_to_emu(bx["x"]),
                px_to_emu(bx["y"]),
                px_to_emu(bx["w"]),
                px_to_emu(bx["h"]),
            )
            shp.fill.solid()
            shp.fill.fore_color.rgb = blend_with_white(bx["fill"])
            shp.line.color.rgb = rgb_from_dict(bx["borderColor"], (203, 213, 225))
            shp.line.width = Pt(max(0.75, px_to_pt(bx["borderWidth"])))
            strip_shape_shadow(shp)

            if bx.get("topAccentWidth", 0) > 0:
                acc = slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE,
                    px_to_emu(bx["x"]),
                    px_to_emu(bx["y"]),
                    px_to_emu(bx["w"]),
                    px_to_emu(bx["topAccentWidth"]),
                )
                acc.fill.solid()
                acc.fill.fore_color.rgb = rgb_from_dict(bx.get("topAccentColor"), (31, 73, 125))
                acc.line.fill.background()
                strip_shape_shadow(acc)

        # Layer 3: Thin hairline rules & section borders
        for rl in data["rules"]:
            ry = rl["y"]
            # Slight extra breathing room below Slide 01/16 headings for LibreOffice/PPT font metrics
            if idx in (0, 15) and rl["w"] > 100 and rl["w"] < 300:
                ry = ry + 8.0
            shp = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE,
                px_to_emu(rl["x"]),
                px_to_emu(ry),
                max(px_to_emu(1.0), px_to_emu(rl["w"])),
                max(px_to_emu(1.0), px_to_emu(rl["h"])),
            )
            shp.fill.solid()
            shp.fill.fore_color.rgb = blend_with_white(rl["fill"])
            shp.line.fill.background()
            strip_shape_shadow(shp)

        # Layer 4: Crisp embedded PNG images (diagrams, HCM-UTE logo, real UI screenshots)
        for im in data["images"]:
            raw_bytes = decode_data_uri_png(im["src"])
            if not raw_bytes:
                continue
            pic = slide.shapes.add_picture(
                io.BytesIO(raw_bytes),
                px_to_emu(im["x"]),
                px_to_emu(im["y"]),
                px_to_emu(im["w"]),
                px_to_emu(im["h"]),
            )
            if im.get("borderColor") and im.get("borderWidth", 0) > 0:
                pic.line.color.rgb = rgb_from_dict(im["borderColor"], (30, 41, 59))
                pic.line.width = Pt(max(0.75, px_to_pt(im["borderWidth"])))

        # Layer 5: Native PowerPoint tables
        for tbl in data["tables"]:
            add_native_table(slide, tbl)

        # Layer 6: Native selectable/editable textboxes
        for txt in data["texts"]:
            add_native_textbox(slide, txt)

        # Speaker notes
        attach_notes(slide, notes, idx)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"[3/3] Saved native PPTX: {out_path} ({size_mb:.2f} MB, {len(slides_data)} slides)")


def export_raster_pptx(html_path: Path, out_path: Path, notes: list[dict[str, str]]) -> None:
    if not html_path.exists():
        raise FileNotFoundError(f"HTML slide deck not found: {html_path}")

    png_frames: list[bytes] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": SLIDE_WIDTH_PX, "height": SLIDE_HEIGHT_PX}, device_scale_factor=2)
        page.goto(html_path.as_uri(), wait_until="networkidle")
        page.wait_for_timeout(250)
        page.evaluate(
            """() => {
                for (const sel of ['.hud-edge', '#notes-drawer', '#grid-overlay']) {
                    const el = document.querySelector(sel);
                    if (el) el.style.display = 'none';
                }
            }"""
        )
        total = page.locator("section.slide").count()
        print(f"[1/3] Capturing {total} slides at 4K (3840x2160)...")
        for i in range(total):
            page.evaluate(f"window.goToSlide({i})")
            page.wait_for_timeout(120)
            png_frames.append(page.screenshot(type="png", full_page=False))
        browser.close()

    total_png = sum(len(b) for b in png_frames)
    if total_png > MAX_PNG_TOTAL_BYTES:
        print("[2/3] Encoding 4K 4:4:4 JPEG (quality=95)...")
        frames = []
        for raw in png_frames:
            with Image.open(io.BytesIO(raw)) as img:
                buf = io.BytesIO()
                img.convert("RGB").save(buf, format="JPEG", quality=95, subsampling=0, optimize=True)
                frames.append(buf.getvalue())
    else:
        frames = png_frames

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_WIDTH_IN)
    prs.slide_height = Inches(SLIDE_HEIGHT_IN)
    blank_layout = prs.slide_layouts[6]
    for idx, img_bytes in enumerate(frames):
        slide = prs.slides.add_slide(blank_layout)
        slide.shapes.add_picture(io.BytesIO(img_bytes), 0, 0, prs.slide_width, prs.slide_height)
        attach_notes(slide, notes, idx)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"[3/3] Saved raster PPTX: {out_path} ({size_mb:.2f} MB, {len(frames)} slides)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Slide_BaoVe_TLCN.html to PowerPoint (.pptx)")
    parser.add_argument(
        "--mode",
        choices=("native", "raster"),
        default="native",
        help="native (default): editable text/tables/shapes; raster: 4K image slides",
    )
    args = parser.parse_args()

    notes = load_speaker_notes()
    if args.mode == "native":
        export_native_pptx(HTML_PATH, OUT_PPTX, notes)
    else:
        export_raster_pptx(HTML_PATH, OUT_PPTX, notes)


if __name__ == "__main__":
    main()
