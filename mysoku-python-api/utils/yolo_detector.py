"""YOLO物体検出モジュール - 業者情報エリアの検出"""

from pathlib import Path
from typing import Optional
from PIL import Image
import logging

logger = logging.getLogger(__name__)


class YOLODetector:
    """YOLOv8による業者情報エリア検出"""

    def __init__(self, model_path: str = None):
        self.model = None
        self.model_path = model_path

        if model_path and Path(model_path).exists():
            try:
                from ultralytics import YOLO
                self.model = YOLO(model_path)
                logger.info(f"YOLOモデル読み込み完了: {model_path}")
            except Exception as e:
                logger.warning(f"YOLOモデル読み込み失敗: {e}")

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    def detect(self, image: Image.Image, confidence: float = 0.5) -> Optional[dict]:
        """
        画像から業者情報エリアを検出する

        Returns:
            検出結果の辞書 {"x1": int, "y1": int, "x2": int, "y2": int, "confidence": float}
            検出できない場合は None
        """
        if not self.is_loaded:
            logger.warning("YOLOモデル未読み込み - スタブモードで動作")
            return self._stub_detect(image)

        results = self.model(image, conf=confidence)

        if len(results) == 0 or len(results[0].boxes) == 0:
            return None

        # 最も信頼度の高い検出結果を採用
        boxes = results[0].boxes
        best_idx = boxes.conf.argmax().item()
        box = boxes.xyxy[best_idx].cpu().numpy()
        conf = boxes.conf[best_idx].item()

        return {
            "x1": int(box[0]),
            "y1": int(box[1]),
            "x2": int(box[2]),
            "y2": int(box[3]),
            "confidence": round(conf, 3),
        }

    def _stub_detect(self, image: Image.Image) -> Optional[dict]:
        """
        スタブモード: YOLOモデルがない場合の仮検出
        マイソクの業者情報は通常、下部20%のエリアにある
        """
        w, h = image.size

        return {
            "x1": 0,
            "y1": int(h * 0.80),
            "x2": w,
            "y2": h,
            "confidence": 0.0,  # スタブであることを示す
        }
