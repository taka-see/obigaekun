"""画像置き換え処理モジュール - 業者情報エリアの白塗り・自社情報描画"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# 日本語フォントのパス候補
FONT_PATHS = [
    # Linux
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    # macOS
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    # フォールバック
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _find_font(size: int = 20) -> ImageFont.FreeTypeFont:
    """利用可能な日本語フォントを探して返す"""
    for font_path in FONT_PATHS:
        if Path(font_path).exists():
            try:
                return ImageFont.truetype(font_path, size)
            except Exception:
                continue

    logger.warning("日本語フォントが見つかりません。デフォルトフォントを使用します")
    return ImageFont.load_default()


def replace_vendor_area(
    image: Image.Image,
    bbox: dict,
    company_info: dict,
) -> Image.Image:
    """
    業者情報エリアを白塗りし、自社情報を描画する

    Args:
        image: 元のマイソク画像
        bbox: 検出エリア {"x1", "y1", "x2", "y2"}
        company_info: 自社情報 {"company", "license", "tel", "fax", "address", "agent"}

    Returns:
        置き換え済みの画像
    """
    img = image.copy()
    draw = ImageDraw.Draw(img)

    x1, y1, x2, y2 = bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]

    # --- 1. 業者情報エリアを白塗り ---
    draw.rectangle([x1, y1, x2, y2], fill="white")

    # --- 2. 自社情報を描画 ---
    area_width = x2 - x1
    area_height = y2 - y1

    # フォントサイズをエリアの高さに合わせて調整
    # 6行分の情報を収めるため、高さの1/8程度を基準にする
    font_size = max(12, int(area_height / 8))
    font_large = _find_font(int(font_size * 1.3))  # 会社名は大きめ
    font_normal = _find_font(font_size)

    # 描画位置（エリア内にパディングを設けて配置）
    padding_x = int(area_width * 0.05)
    padding_y = int(area_height * 0.08)
    current_x = x1 + padding_x
    current_y = y1 + padding_y
    line_spacing = int(font_size * 1.5)

    # 会社名（大きめ）
    company = company_info.get("company", "")
    if company:
        draw.text((current_x, current_y), company, fill="black", font=font_large)
        current_y += int(font_size * 1.3 * 1.5)

    # 免許番号
    license_no = company_info.get("license", "")
    if license_no:
        draw.text((current_x, current_y), license_no, fill="black", font=font_normal)
        current_y += line_spacing

    # 住所
    address = company_info.get("address", "")
    if address:
        draw.text((current_x, current_y), address, fill="black", font=font_normal)
        current_y += line_spacing

    # TEL / FAX を横並び
    tel = company_info.get("tel", "")
    fax = company_info.get("fax", "")
    tel_fax_line = ""
    if tel:
        tel_fax_line += f"TEL: {tel}"
    if fax:
        tel_fax_line += f"  FAX: {fax}"
    if tel_fax_line:
        draw.text((current_x, current_y), tel_fax_line, fill="black", font=font_normal)
        current_y += line_spacing

    # 担当者
    agent = company_info.get("agent", "")
    if agent:
        draw.text((current_x, current_y), f"担当: {agent}", fill="black", font=font_normal)

    return img
