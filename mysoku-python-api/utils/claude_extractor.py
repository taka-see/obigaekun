"""Claude API連携モジュール - 業者情報・物件情報の抽出"""

import anthropic
import base64
import json
import logging
from io import BytesIO
from PIL import Image

logger = logging.getLogger(__name__)


class ClaudeExtractor:
    """Claude APIのVision機能で画像から情報を抽出する"""

    def __init__(self, api_key: str):
        self.client = anthropic.Anthropic(api_key=api_key)

    def _image_to_base64(self, image: Image.Image) -> str:
        """PIL ImageをBase64文字列に変換"""
        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=95)
        return base64.standard_b64encode(buffer.getvalue()).decode("utf-8")

    def _call_claude(self, image: Image.Image, prompt: str) -> dict:
        """Claude APIにVisionリクエストを送信してJSONを受け取る"""
        b64_image = self._image_to_base64(image)

        message = self.client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": b64_image,
                            },
                        },
                        {
                            "type": "text",
                            "text": prompt,
                        },
                    ],
                }
            ],
        )

        # レスポンスからJSONを抽出
        text = message.content[0].text
        # ```json ... ``` で囲まれている場合を処理
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]

        return json.loads(text.strip())

    def extract_vendor_info(self, vendor_area_image: Image.Image) -> dict:
        """業者情報エリアの画像から業者情報を抽出する"""
        prompt = """この不動産マイソク（販売図面）の業者情報エリアから、以下の情報をJSON形式で抽出してください。
読み取れない項目は空文字列""にしてください。

必ず以下のJSON形式のみで回答してください（説明文不要）:
```json
{
  "company": "会社名",
  "license": "免許番号（例: 東京都知事(1)第12345号）",
  "tel": "電話番号",
  "fax": "FAX番号",
  "address": "住所",
  "agent": "担当者名"
}
```"""

        try:
            result = self._call_claude(vendor_area_image, prompt)
            logger.info(f"業者情報抽出成功: {result.get('company', '不明')}")
            return result
        except Exception as e:
            logger.error(f"業者情報抽出失敗: {e}")
            raise

    def extract_property_info(self, full_image: Image.Image) -> dict:
        """マイソク全体画像から物件情報を抽出する"""
        prompt = """この不動産マイソク（販売図面）から、以下の物件情報をJSON形式で抽出してください。
読み取れない項目は空文字列""にしてください。数値項目で読み取れない場合は0にしてください。

必ず以下のJSON形式のみで回答してください（説明文不要）:
```json
{
  "type": "物件種別（マンション/戸建/土地のいずれか）",
  "property_name": "物件名・マンション名",
  "price": 0,
  "address": "所在地",
  "land_area": 0.0,
  "building_area": 0.0,
  "floor_plan": "間取り（例: 3LDK）",
  "age": "築年数（例: 築15年）",
  "structure": "構造（例: RC造）",
  "station_access": "最寄駅アクセス（例: 新宿駅徒歩5分）",
  "parking": "駐車場情報",
  "features": ["特徴1", "特徴2"],
  "description": "物件の簡単な説明文"
}
```

注意:
- priceは万円単位の数値（例: 5800万円なら5800）
- land_area, building_areaは平米単位の数値
- featuresは特徴的な点を配列で"""

        try:
            result = self._call_claude(full_image, prompt)
            logger.info(f"物件情報抽出成功: {result.get('property_name', '不明')}")
            return result
        except Exception as e:
            logger.error(f"物件情報抽出失敗: {e}")
            raise
