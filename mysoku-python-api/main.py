"""マイソク帯替え自動化システム - Python API"""

import json
import logging
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from utils.pdf_processor import pdf_to_image, image_to_pdf, save_image
from utils.yolo_detector import YOLODetector
from utils.claude_extractor import ClaudeExtractor
from utils.image_replacer import replace_vendor_area

# --- 設定 ---
load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
PYTHON_API_SECRET = os.getenv("PYTHON_API_SECRET")
YOLO_MODEL_PATH = os.getenv("YOLO_MODEL_PATH", "./models/best.pt")
TEMP_DIR = os.getenv("TEMP_DIR", "./temp")
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "10"))

# --- ログ設定 ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# --- FastAPIアプリ ---
app = FastAPI(
    title="マイソク帯替えAPI",
    description="マイソク（販売図面PDF）の業者情報を自動検出し、自社情報に置き換えるAPI",
    version="1.0.0",
)

# CORS設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://mysoku-tool.com",
        "http://localhost:3000",  # 開発用
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- モジュール初期化 ---
yolo_detector = YOLODetector(YOLO_MODEL_PATH)
claude_extractor = None
if ANTHROPIC_API_KEY:
    claude_extractor = ClaudeExtractor(ANTHROPIC_API_KEY)
else:
    logger.warning("ANTHROPIC_API_KEY が未設定です。Claude API連携は無効です。")


# --- 認証 ---
async def verify_api_key(authorization: str = Header(None)):
    """Bearer Token認証"""
    if not PYTHON_API_SECRET:
        return  # シークレット未設定時はスキップ（開発用）

    if not authorization:
        raise HTTPException(status_code=401, detail="認証ヘッダーがありません")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or token != PYTHON_API_SECRET:
        raise HTTPException(status_code=401, detail="無効なAPIキーです")


# --- エンドポイント ---


@app.get("/health")
async def health_check():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "yolo_loaded": yolo_detector.is_loaded,
        "claude_api_available": claude_extractor is not None,
    }


@app.post("/process", dependencies=[Depends(verify_api_key)])
async def process_mysoku(
    pdf: UploadFile = File(...),
    company_info: str = Form(...),
    user_id: str = Form(None),
):
    """
    マイソクPDFを受け取り、帯替え処理を行う

    - pdf: マイソクPDFファイル
    - company_info: 自社情報JSON文字列
    - user_id: ユーザーID（省略時は自動生成）
    """
    # --- バリデーション ---
    if not pdf.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="PDFファイルのみ対応しています")

    # ファイルサイズチェック
    content = await pdf.read()
    if len(content) > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail=f"ファイルサイズが{MAX_FILE_SIZE_MB}MBを超えています",
        )

    # 自社情報のパース
    try:
        company = json.loads(company_info)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="company_infoが無効なJSONです")

    # ユーザーディレクトリ作成
    if not user_id:
        user_id = str(uuid.uuid4())[:8]
    user_dir = Path(TEMP_DIR) / user_id
    user_dir.mkdir(parents=True, exist_ok=True)

    try:
        # --- 1. PDF保存 ---
        pdf_path = user_dir / "input.pdf"
        pdf_path.write_bytes(content)
        logger.info(f"[{user_id}] PDF保存完了: {len(content)} bytes")

        # --- 2. PDF → 画像変換 ---
        full_image = pdf_to_image(str(pdf_path), dpi=300)
        save_image(full_image, str(user_dir / "input.jpg"))
        logger.info(f"[{user_id}] 画像変換完了: {full_image.size}")

        # --- 3. YOLO推論: 業者情報エリア検出 ---
        bbox = yolo_detector.detect(full_image)
        if bbox is None:
            raise HTTPException(
                status_code=400, detail="業者情報エリアを検出できませんでした"
            )
        logger.info(f"[{user_id}] 業者エリア検出: {bbox}")

        # --- 4. 検出エリアを切り抜き ---
        vendor_area = full_image.crop((bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]))
        save_image(vendor_area, str(user_dir / "vendor_area.jpg"))

        # --- 5 & 6. Claude API呼び出し ---
        vendor_info = {}
        property_info = {}

        if claude_extractor:
            # 業者情報抽出
            vendor_info = claude_extractor.extract_vendor_info(vendor_area)
            logger.info(f"[{user_id}] 業者情報抽出完了")

            # 物件情報抽出
            property_info = claude_extractor.extract_property_info(full_image)
            logger.info(f"[{user_id}] 物件情報抽出完了")
        else:
            logger.warning(f"[{user_id}] Claude API未設定 - 情報抽出スキップ")

        # --- 7 & 8. 帯替え処理 ---
        replaced_image = replace_vendor_area(full_image, bbox, company)

        # --- 9. 画像 → PDF変換 ---
        output_path = str(user_dir / "output.pdf")
        image_to_pdf(replaced_image, output_path)
        logger.info(f"[{user_id}] 帯替えPDF生成完了")

        # --- 10. レスポンス ---
        return {
            "status": "success",
            "output_url": f"/download/{user_id}/output.pdf",
            "vendor_info": vendor_info,
            "property_info": property_info,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[{user_id}] 処理エラー: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="処理中にエラーが発生しました")


@app.get("/download/{user_id}/output.pdf")
async def download_pdf(user_id: str):
    """帯替え済みPDFをダウンロードする"""
    file_path = Path(TEMP_DIR) / user_id / "output.pdf"

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="ファイルが見つかりません")

    return FileResponse(
        path=str(file_path),
        media_type="application/pdf",
        filename=f"mysoku_{user_id}.pdf",
    )
