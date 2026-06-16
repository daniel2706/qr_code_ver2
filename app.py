from __future__ import annotations

import io
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Iterable

import pandas as pd
import qrcode
import streamlit as st
from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

try:
    import win32api
    import win32print
except ImportError:  # App can still generate/download PDFs on non-Windows systems.
    win32api = None
    win32print = None


APP_TITLE = "QR Barcode Sticker Generator"
DEFAULT_LABEL_WIDTH_MM = 44.0
DEFAULT_LABEL_HEIGHT_MM = 54.0
MAX_ROWS = 100
DEFAULT_ROWS = 10

st.set_page_config(page_title=APP_TITLE, page_icon="▣", layout="wide")


@st.cache_data(show_spinner=False)
def make_qr_png(value: str, box_size: int = 12, border: int = 2) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(value)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    output = io.BytesIO()
    image.save(output, format="PNG", dpi=(300, 300))
    return output.getvalue()


def clean_values(values: Iterable[object]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = "" if pd.isna(value) else str(value).strip()
        if text and text not in seen:
            result.append(text)
            seen.add(text)
    return result


def display_value(value: str, hidden_prefix: str = "") -> str:
    """Return label text while keeping the original value encoded in the QR."""
    prefix = hidden_prefix.strip()
    if prefix and value.startswith(prefix):
        return value[len(prefix):]
    return value


def generate_pdf(
    values: list[str],
    label_width_mm: float,
    label_height_mm: float,
    show_text: bool = True,
    hidden_prefix: str = "",
) -> bytes:
    output = io.BytesIO()
    page_size = (label_width_mm * mm, label_height_mm * mm)
    pdf = canvas.Canvas(output, pagesize=page_size, pageCompression=1)
    page_w, page_h = page_size

    # Tuned for sticker printing: the label text is intentionally much larger
    # and placed closer to the QR code.
    side_margin = 2.5 * mm
    top_margin = 3.0 * mm
    qr_bottom = 9.2 * mm if show_text else 3.0 * mm
    text_baseline = 6.6 * mm
    max_qr_width = page_w - (2 * side_margin)
    max_qr_height = page_h - top_margin - qr_bottom
    qr_size = min(max_qr_width, max_qr_height)
    qr_x = (page_w - qr_size) / 2
    qr_y = qr_bottom

    for value in values:
        qr_bytes = make_qr_png(value)
        image = Image.open(io.BytesIO(qr_bytes))
        pdf.drawInlineImage(image, qr_x, qr_y, width=qr_size, height=qr_size)

        if show_text:
            font_size = 20  # 2.5x larger than the previous 8 pt text.
            min_font_size = 8
            pdf.setFont("Helvetica-Bold", font_size)
            max_width = page_w - (2 * side_margin)
            display_text = display_value(value, hidden_prefix)
            while pdf.stringWidth(display_text, "Helvetica-Bold", font_size) > max_width and font_size > min_font_size:
                font_size -= 0.5
                pdf.setFont("Helvetica-Bold", font_size)
            if pdf.stringWidth(display_text, "Helvetica-Bold", font_size) > max_width:
                while len(display_text) > 4 and pdf.stringWidth(display_text + "…", "Helvetica-Bold", font_size) > max_width:
                    display_text = display_text[:-1]
                display_text += "…"
            pdf.drawCentredString(page_w / 2, text_baseline, display_text)

        pdf.showPage()

    pdf.save()
    return output.getvalue()


def get_printers() -> tuple[list[str], str | None]:
    if win32print is None:
        return [], None
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    printers = sorted({item[2] for item in win32print.EnumPrinters(flags)})
    try:
        default_printer = win32print.GetDefaultPrinter()
    except Exception:
        default_printer = None
    return printers, default_printer


def open_printer_properties(printer_name: str) -> None:
    # Opens the printer driver's native Windows properties dialog.
    subprocess.Popen(
        ["rundll32.exe", "printui.dll,PrintUIEntry", "/e", "/n", printer_name],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def find_sumatra() -> Path | None:
    candidates = [
        Path(__file__).with_name("SumatraPDF.exe"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "SumatraPDF" / "SumatraPDF.exe",
        Path(os.environ.get("ProgramFiles", "")) / "SumatraPDF" / "SumatraPDF.exe",
        Path(os.environ.get("ProgramFiles(x86)", "")) / "SumatraPDF" / "SumatraPDF.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def print_pdf(pdf_bytes: bytes, printer_name: str, copies: int) -> str:
    if os.name != "nt":
        raise RuntimeError("Fitur print langsung hanya tersedia ketika aplikasi dijalankan di Windows.")

    temp_dir = Path(tempfile.gettempdir()) / "qr_label_generator"
    temp_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = temp_dir / "qr_labels_44x54mm.pdf"
    pdf_path.write_bytes(pdf_bytes)

    sumatra = find_sumatra()
    if sumatra:
        settings = f"{copies}x"
        command = [
            str(sumatra),
            "-print-to",
            printer_name,
            "-print-settings",
            settings,
            "-silent",
            str(pdf_path),
        ]
        subprocess.run(command, check=True, timeout=120)
        return "Print job telah dikirim melalui SumatraPDF."

    if win32api is not None:
        # Uses the PDF application's Windows 'printto' command. Availability depends
        # on the installed default PDF reader.
        result = win32api.ShellExecute(0, "printto", str(pdf_path), f'"{printer_name}"', ".", 0)
        if result <= 32:
            raise RuntimeError(f"Windows gagal menjalankan perintah printto (kode {result}).")
        if copies > 1:
            return (
                "Print job telah dikirim melalui aplikasi PDF bawaan. "
                "Jumlah copy mengikuti pengaturan driver; untuk copy presisi, letakkan SumatraPDF.exe di folder aplikasi."
            )
        return "Print job telah dikirim melalui aplikasi PDF bawaan Windows."

    raise RuntimeError("Tidak ditemukan metode print. Instal pywin32 atau letakkan SumatraPDF.exe di folder aplikasi.")


def init_table() -> None:
    if "qr_rows" not in st.session_state:
        st.session_state.qr_rows = pd.DataFrame(
            {"No.": range(1, DEFAULT_ROWS + 1), "Serial / Text": [""] * DEFAULT_ROWS}
        )


def set_rows(count: int) -> None:
    current = st.session_state.qr_rows.copy()
    existing = current.get("Serial / Text", pd.Series(dtype=str)).tolist()
    existing = (existing + [""] * count)[:count]
    st.session_state.qr_rows = pd.DataFrame({"No.": range(1, count + 1), "Serial / Text": existing})


init_table()

st.title(APP_TITLE)
st.caption("Satu halaman PDF = satu stiker. Ukuran kertas dapat disesuaikan dalam milimeter. Maksimal 100 QR per batch.")

with st.sidebar:
    st.header("Pengaturan label")
    size_col_1, size_col_2 = st.columns(2)
    with size_col_1:
        label_width_mm = st.number_input(
            "Lebar (mm)",
            min_value=20.0,
            max_value=210.0,
            value=DEFAULT_LABEL_WIDTH_MM,
            step=0.5,
            format="%.1f",
        )
    with size_col_2:
        label_height_mm = st.number_input(
            "Tinggi (mm)",
            min_value=20.0,
            max_value=297.0,
            value=DEFAULT_LABEL_HEIGHT_MM,
            step=0.5,
            format="%.1f",
        )
    orientation = "Portrait" if label_height_mm >= label_width_mm else "Landscape"
    st.caption(f"Ukuran aktif: {label_width_mm:g} × {label_height_mm:g} mm · {orientation}")
    show_text = st.checkbox("Tampilkan serial di bawah QR", value=True)
    hide_prefix = st.checkbox("Sembunyikan prefix pada teks cetak", value=True, disabled=not show_text)
    hidden_prefix = st.text_input(
        "Prefix yang disembunyikan",
        value="AB~",
        help="Prefix hanya dihilangkan dari tulisan di bawah QR. Isi QR tetap lengkap.",
        disabled=not (show_text and hide_prefix),
    )
    effective_hidden_prefix = hidden_prefix if show_text and hide_prefix else ""
    row_count = st.number_input("Jumlah baris input", min_value=1, max_value=MAX_ROWS, value=len(st.session_state.qr_rows), step=1)
    if st.button("Terapkan jumlah baris", use_container_width=True):
        set_rows(int(row_count))
        st.rerun()

    st.divider()
    st.header("Printer")
    printers, default_printer = get_printers()
    if printers:
        default_index = printers.index(default_printer) if default_printer in printers else 0
        selected_printer = st.selectbox("Pilih printer", printers, index=default_index)
        copies = st.number_input("Copies", min_value=1, max_value=20, value=1, step=1)
        if st.button("Buka Printer Properties", use_container_width=True):
            try:
                open_printer_properties(selected_printer)
                st.success("Printer Properties dibuka di Windows.")
            except Exception as exc:
                st.error(f"Gagal membuka Printer Properties: {exc}")
    else:
        selected_printer = ""
        copies = 1
        st.warning("Printer Windows tidak terdeteksi. PDF tetap dapat dibuat dan diunduh.")

left, right = st.columns([1.45, 1])

with left:
    st.subheader("Input serial / text")
    st.caption("Isi langsung di tabel atau tempel daftar serial dari Excel, satu serial per baris.")

    with st.expander("Tempel daftar serial sekaligus"):
        pasted = st.text_area(
            "Daftar serial",
            placeholder="AB~HC28562\nAB~HC28563\nAB~HC28564",
            height=150,
            label_visibility="collapsed",
        )
        if st.button("Masukkan ke tabel"):
            pasted_values = clean_values(pasted.splitlines())[:MAX_ROWS]
            target_count = max(len(pasted_values), 1)
            st.session_state.qr_rows = pd.DataFrame(
                {"No.": range(1, target_count + 1), "Serial / Text": pasted_values or [""]}
            )
            st.rerun()

    edited = st.data_editor(
        st.session_state.qr_rows,
        hide_index=True,
        use_container_width=True,
        num_rows="fixed",
        column_config={
            "No.": st.column_config.NumberColumn("No.", disabled=True, width="small"),
            "Serial / Text": st.column_config.TextColumn(
                "Serial / Text",
                help="Contoh: AB~HC28562",
                required=False,
                width="large",
            ),
        },
        key="qr_editor",
        height=min(650, 38 * len(st.session_state.qr_rows) + 45),
    )
    st.session_state.qr_rows = edited

    values = clean_values(edited["Serial / Text"].tolist())[:MAX_ROWS]
    duplicate_count = len([x for x in edited["Serial / Text"].astype(str).str.strip() if x]) - len(values)
    info = f"{len(values)} QR siap dibuat"
    if duplicate_count > 0:
        info += f" · {duplicate_count} duplikat diabaikan"
    st.info(info)

with right:
    st.subheader("Preview")
    if values:
        preview_value = st.selectbox("Preview serial", values)
        preview_caption = display_value(preview_value, effective_hidden_prefix)
        st.image(make_qr_png(preview_value), caption=preview_caption, width=280)
        if effective_hidden_prefix and preview_value.startswith(effective_hidden_prefix):
            st.caption(f"Isi QR tetap: `{preview_value}` · Teks tercetak: `{preview_caption}`")
        st.caption(f"Preview hanya ilustrasi. File cetak menggunakan halaman fisik {label_width_mm:g} × {label_height_mm:g} mm.")
    else:
        st.empty()
        st.warning("Masukkan minimal satu serial untuk melihat preview.")

st.divider()

if values:
    pdf_bytes = generate_pdf(
        values,
        label_width_mm=float(label_width_mm),
        label_height_mm=float(label_height_mm),
        show_text=show_text,
        hidden_prefix=effective_hidden_prefix,
    )
    size_slug = f"{label_width_mm:g}x{label_height_mm:g}mm".replace(".", "p")
    filename = f"QR_Labels_{size_slug}_{len(values)}pcs.pdf"

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.download_button(
            f"Download PDF {label_width_mm:g} × {label_height_mm:g} mm",
            data=pdf_bytes,
            file_name=filename,
            mime="application/pdf",
            use_container_width=True,
            type="primary",
        )
    with col_b:
        csv_data = pd.DataFrame({"Serial / Text": values}).to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Download daftar CSV",
            data=csv_data,
            file_name="qr_serial_list.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col_c:
        can_print = bool(selected_printer)
        if st.button("Print semua label", disabled=not can_print, use_container_width=True):
            try:
                message = print_pdf(pdf_bytes, selected_printer, int(copies))
                st.success(message)
            except Exception as exc:
                st.error(f"Gagal mencetak: {exc}")

    st.caption(
        f"Saat mencetak, gunakan paper size {label_width_mm:g} × {label_height_mm:g} mm, orientation {orientation}, scale 100%/Actual Size, dan nonaktifkan Fit to Page."
    )
else:
    st.button("Print semua label", disabled=True)
