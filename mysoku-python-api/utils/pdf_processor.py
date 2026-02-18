"""PDF変換処理モジュール - PyMuPDFを使用"""

import fitz  # PyMuPDF
from PIL import Image
from pathlib import Path
import io


def pdf_to_image(pdf_path: str, dpi: int = 300) -> Image.Image:
    """PDFの1ページ目を画像に変換する"""
    doc = fitz.open(pdf_path)
    page = doc[0]

    # DPI指定でピクセルマップ生成
    zoom = dpi / 72  # 72dpiが基準
    matrix = fitz.Matrix(zoom, zoom)
    pixmap = page.get_pixmap(matrix=matrix)

    # PIL Imageに変換
    img = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)

    doc.close()
    return img


def image_to_pdf(image: Image.Image, output_path: str) -> str:
    """画像をPDFに変換して保存する"""
    # RGB変換（PNGのRGBAなど対応）
    if image.mode != "RGB":
        image = image.convert("RGB")

    image.save(output_path, "PDF", resolution=300)
    return output_path


def save_image(image: Image.Image, output_path: str) -> str:
    """画像をJPEGで保存する"""
    if image.mode != "RGB":
        image = image.convert("RGB")

    image.save(output_path, "JPEG", quality=95)
    return output_path
