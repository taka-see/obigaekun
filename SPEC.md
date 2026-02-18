# マイソク帯替えシステム 開発仕様書

## 1. プロジェクト概要

### 1.1 システム名
マイソク帯替え自動化システム

### 1.2 目的
不動産業界のマイソク（販売図面PDF）の業者情報を自動検出し、自社情報に置き換える処理を完全自動化する。

### 1.3 主要機能
- PDF内の業者情報エリアを機械学習（YOLO）で自動検出
- Claude APIで業者情報・物件情報を抽出
- 自社情報に自動置き換え
- 処理結果をWordPress物件管理システムに自動登録

---

## 2. システムアーキテクチャ

### 2.1 全体構成
```
┌─────────────────────────────────┐
│  React SPA Frontend             │  https://mysoku-tool.com
│  - ファイルアップロード UI         │
│  - 物件一覧・詳細表示             │
│  - ダッシュボード                │
└────────┬────────────────────────┘
         │
         ├──→ WordPress REST API (認証・データ保存)
         │    https://mysoku-tool.com/wp-json/
         │
         └──→ Python API (帯替え処理)
              https://api.mysoku-tool.com
```

### 2.2 リポジトリ構成
```
📦 mysoku-tool/
├── 📁 mysoku-python-api/          ← Python API（独立リポジトリ）
├── 📁 mysoku-wordpress-plugin/    ← WordPressプラグイン（独立リポジトリ）
└── 📁 mysoku-react-cms/           ← React SPA（既存リポジトリ）
```

---

## 3. Python API仕様

### 3.1 技術スタック
- **言語**: Python 3.11+
- **フレームワーク**: FastAPI
- **機械学習**: YOLOv8 (Ultralytics)
- **AI API**: Claude API (Anthropic)
- **画像処理**: OpenCV, Pillow
- **PDF処理**: PyMuPDF

### 3.2 ディレクトリ構成
```
mysoku-python-api/
├── main.py                      ← FastAPI メインファイル
├── requirements.txt             ← 依存ライブラリ
├── .env                         ← 環境変数（APIキー等）
├── .gitignore
├── README.md
├── models/
│   └── best.pt                  ← YOLO学習済みモデル
├── utils/
│   ├── yolo_detector.py         ← YOLO推論処理
│   ├── claude_extractor.py      ← Claude API連携
│   ├── pdf_processor.py         ← PDF変換・処理
│   └── image_replacer.py        ← 画像置き換え処理
└── temp/                        ← 一時ファイル保存先
    └── {user_id}/
        ├── input.pdf
        ├── input.jpg
        ├── vendor_area.jpg
        └── output.pdf
```

### 3.3 APIエンドポイント

#### POST /process

**リクエスト:**
```
Content-Type: multipart/form-data

Fields:
- pdf: File (マイソクPDFファイル)
- company_info: JSON string (自社情報)
- user_id: string (ユーザーID)
```

**company_info の構造:**
```json
{
  "company": "Keller Williams Tokorozawa",
  "license": "東京都知事(X)第XXXXX号",
  "tel": "04-XXXX-XXXX",
  "fax": "04-XXXX-XXXX",
  "address": "埼玉県所沢市...",
  "agent": "たかし"
}
```

**レスポンス:**
```json
{
  "status": "success",
  "output_url": "https://api.mysoku-tool.com/download/{user_id}/output.pdf",
  "vendor_info": {
    "company": "ABC不動産",
    "license": "東京都知事(1)第12345号",
    "tel": "03-1234-5678",
    "fax": "03-1234-5679",
    "address": "東京都新宿区...",
    "agent": "田中太郎"
  },
  "property_info": {
    "type": "マンション",
    "property_name": "〇〇マンション",
    "price": 5800,
    "address": "東京都新宿区...",
    "land_area": 80.5,
    "building_area": 75.2,
    "floor_plan": "3LDK",
    "age": "築15年",
    "structure": "RC造",
    "station_access": "新宿駅徒歩5分",
    "parking": "1台",
    "features": ["南向き", "角部屋", "リフォーム済"],
    "description": "駅近で便利な..."
  }
}
```

**エラーレスポンス:**
```json
{
  "status": "error",
  "detail": "業者情報エリアを検出できませんでした"
}
```

#### GET /download/{user_id}/output.pdf

**レスポンス:**
- Content-Type: application/pdf
- 帯替え済みPDFファイル

#### GET /health

**レスポンス:**
```json
{
  "status": "ok",
  "yolo_loaded": true,
  "claude_api_available": true
}
```

### 3.4 処理フロー
```
1. PDFファイル受信
   ↓
2. PDF → 画像変換（300dpi）
   ↓
3. YOLO推論：業者情報エリアの座標検出
   - 入力: マイソク画像
   - 出力: (x1, y1, x2, y2) 座標
   ↓
4. 検出エリアを切り抜き
   ↓
5. Claude API呼び出し①：業者情報抽出
   - 入力: 切り抜き画像（Base64）
   - 出力: JSON (会社名、免許番号、電話、FAX、住所、担当者)
   ↓
6. Claude API呼び出し②：物件情報抽出
   - 入力: マイソク全体画像（Base64）
   - 出力: JSON (物件名、価格、住所、面積、間取り、築年数等)
   ↓
7. 画像編集：業者情報エリアを白塗り
   ↓
8. 自社情報を描画
   - フォント: Noto Sans CJK JP
   - レイアウト: 元の位置に合わせて配置
   ↓
9. 画像 → PDF変換
   ↓
10. 一時ディレクトリに保存
   ↓
11. レスポンス返却
```

### 3.5 環境変数 (.env)
```bash
ANTHROPIC_API_KEY=sk-ant-xxxxx
PYTHON_API_SECRET=your-super-secret-key-12345
YOLO_MODEL_PATH=./models/best.pt
TEMP_DIR=./temp
MAX_FILE_SIZE_MB=10
```

### 3.6 requirements.txt
```
fastapi==0.109.0
uvicorn==0.27.0
anthropic==0.18.0
ultralytics==8.1.0
opencv-python==4.9.0.80
pillow==10.2.0
pymupdf==1.23.0
python-multipart==0.0.9
pydantic==2.5.0
python-dotenv==1.0.0
```

---

## 4. YOLO学習仕様

### 4.1 学習データ

**必要枚数:**
- 最低: 100枚
- 推奨: 150-200枚

**データバリエーション:**
- 大手仲介会社: 20%
- 地場の中小不動産会社: 70%
- 個人経営の小規模店: 10%

**物件種別:**
- マンション: 40%
- 戸建: 40%
- 土地: 20%

### 4.2 アノテーション

**ツール:** Label Studio

**ラベル:**
- クラス名: `vendor_info`
- 形式: 矩形（Bounding Box）

**アノテーション範囲:**
業者情報エリア全体（会社名、免許番号、電話、FAX、住所、担当者が全て含まれる範囲）

**フォーマット:** YOLO形式
```
<class_id> <x_center> <y_center> <width> <height>
```

### 4.3 学習パラメータ
```python
model = YOLO('yolov8n.pt')  # nano版（軽量・高速）

results = model.train(
    data='dataset/data.yaml',
    epochs=100,
    imgsz=640,
    batch=16,
    patience=20,
    device='cpu',  # またはGPU: 'cuda' or '0'
    optimizer='Adam',
    lr0=0.01,
    plots=True
)
```

**目標精度:**
- mAP50: 90%以上
- 検出失敗率: 5%以下

### 4.4 データセット構成
```
dataset/
├── images/
│   ├── train/  (80%の画像)
│   └── val/    (20%の画像)
├── labels/
│   ├── train/  (対応するアノテーション .txt)
│   └── val/
└── data.yaml
```

**data.yaml:**
```yaml
train: ./dataset/images/train
val: ./dataset/images/val
nc: 1
names: ['vendor_info']
```

---

## 5. WordPress プラグイン仕様

### 5.1 プラグイン情報

**プラグイン名:** Mysoku Tool  
**説明:** マイソク帯替えツール - 物件管理プラグイン  
**バージョン:** 1.0.0  

### 5.2 ディレクトリ構成
```
mysoku-wordpress-plugin/
├── mysoku-tool.php                   ← プラグインメイン
├── includes/
│   ├── class-property-cpt.php        ← カスタム投稿タイプ
│   ├── class-rest-api.php            ← REST API拡張
│   ├── class-meta-fields.php         ← カスタムフィールド
│   └── class-python-api-client.php   ← Python API通信
├── admin/
│   ├── settings.php                  ← 設定画面
│   ├── property-list-columns.php     ← 一覧カスタマイズ
│   └── css/
│       └── admin-style.css
└── README.md
```

### 5.3 カスタム投稿タイプ: property

**設定:**
```php
register_post_type('property', [
    'labels' => [
        'name' => '物件',
        'singular_name' => '物件',
    ],
    'public' => true,
    'show_in_rest' => true,
    'supports' => ['title', 'editor', 'thumbnail'],
    'menu_icon' => 'dashicons-building',
    'has_archive' => true,
    'rewrite' => ['slug' => 'properties'],
]);
```

### 5.4 カスタムフィールド（全てREST API公開）

**物件基本情報:**
- `property_type`: 物件種別（マンション/戸建/土地）
- `property_name`: 物件名
- `price`: 価格（万円）
- `address`: 住所
- `land_area`: 土地面積（㎡）
- `building_area`: 建物面積（㎡）
- `floor_plan`: 間取り
- `age`: 築年数
- `structure`: 構造
- `station_access`: 最寄駅アクセス
- `parking`: 駐車場
- `features`: 特徴（JSON配列）

**元の業者情報:**
- `original_vendor_company`: 元の会社名
- `original_vendor_license`: 元の免許番号
- `original_vendor_tel`: 元の電話番号
- `original_vendor_fax`: 元のFAX番号
- `original_vendor_address`: 元の住所
- `original_vendor_agent`: 元の担当者名

**ファイル情報:**
- `processed_pdf_url`: 帯替え済みPDF URL
- `extracted_at`: 抽出日時

### 5.5 REST APIエンドポイント拡張

#### GET /wp/v2/property
物件一覧取得（標準WordPressエンドポイント + カスタムフィールド）

#### GET /wp/v2/property/{id}
物件詳細取得

#### POST /wp/v2/property
物件作成（React SPAから直接叩く）

#### POST /mysoku/v1/process（オプション）
WordPress経由でPython APIを叩くプロキシエンドポイント

### 5.6 管理画面設定

**設定項目:**
- Python API URL（例: https://api.mysoku-tool.com）
- Python API Secret Key

**保存先:** wp_options テーブル
- `mysoku_python_api_url`
- `mysoku_python_api_key`

---

## 6. React SPA 実装仕様

### 6.1 新規実装ページ

#### /upload
マイソクアップロード画面

**機能:**
- ファイル選択UI
- アップロード進捗表示
- 処理ステータス表示
- 結果表示（物件情報・業者情報）
- PDFダウンロードリンク
- 物件詳細ページへのリンク

#### /properties
物件一覧画面（既存の可能性あり）

**機能:**
- 物件カード表示
- フィルタリング（種別、価格帯、キーワード）
- ページネーション

#### /properties/{id}
物件詳細画面

**機能:**
- 物件情報詳細表示
- 帯替え済みPDFダウンロード
- 元の業者情報表示
- お問い合わせフォーム

### 6.2 API通信レイヤー

#### services/pythonApi.js
```javascript
export const pythonApi = {
  processMysoku: async (pdfFile, companyInfo, userId) => {
    // Python APIにPOST /process
  },
  
  checkStatus: async (taskId) => {
    // 非同期処理の場合のステータス確認（オプション）
  }
};
```

#### services/wordpressApi.js
```javascript
export const wordpressApi = {
  getCurrentUser: async () => {
    // GET /wp/v2/users/me
  },
  
  getCompanyInfo: async () => {
    // ユーザーのmeta情報から会社情報取得
  },
  
  createProperty: async (propertyData) => {
    // POST /wp/v2/property
  },
  
  getProperties: async (params) => {
    // GET /wp/v2/property
  },
  
  getProperty: async (id) => {
    // GET /wp/v2/property/{id}
  }
};
```

### 6.3 処理フロー（React側）
```
1. ユーザーがPDFファイル選択
   ↓
2. 「処理開始」ボタンクリック
   ↓
3. wordpressApi.getCompanyInfo() で自社情報取得
   ↓
4. pythonApi.processMysoku() でPython APIに送信
   - ローディング表示
   - 進捗表示（オプション）
   ↓
5. Python APIからレスポンス受信
   - vendor_info（元の業者情報）
   - property_info（物件情報）
   - output_url（帯替え済みPDF URL）
   ↓
6. wordpressApi.createProperty() でWordPressに物件登録
   ↓
7. 結果画面表示
   - 抽出された情報をカード表示
   - PDFダウンロードボタン
   - 物件詳細ページへのリンク
```

---

## 7. インフラ構成

### 7.1 本番環境

**WordPress + React SPA:**
- サーバー: X-Server（既存）
- URL: https://mysoku-tool.com
- 役割: フロントエンド、会員管理、決済、物件データ保存

**Python API:**
- サーバー: ConoHa VPS 1GBプラン
- URL: https://api.mysoku-tool.com
- 役割: YOLO推論、Claude API連携、画像処理

### 7.2 DNS設定
```
Aレコード: api.mysoku-tool.com → ConoHa VPS IPアドレス
```

### 7.3 SSL証明書

Let's Encrypt（無料）
```bash
certbot --nginx -d api.mysoku-tool.com
```

### 7.4 Systemdサービス（Python API自動起動）
```ini
[Unit]
Description=Mysoku API
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/var/www/mysoku-python-api
Environment="PATH=/var/www/mysoku-python-api/venv/bin"
Environment="ANTHROPIC_API_KEY=sk-ant-xxxxx"
ExecStart=/var/www/mysoku-python-api/venv/bin/gunicorn main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
Restart=always

[Install]
WantedBy=multi-user.target
```

### 7.5 Nginx設定（リバースプロキシ）
```nginx
server {
    listen 80;
    server_name api.mysoku-tool.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 120s;
    }
}
```

---

## 8. セキュリティ

### 8.1 API認証

**Bearer Token認証:**
```
Authorization: Bearer {PYTHON_API_SECRET}
```

### 8.2 CORS設定
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://mysoku-tool.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 8.3 ファイルサイズ制限

- 最大ファイルサイズ: 10MB

### 8.4 Rate Limiting
```python
@limiter.limit("10/minute")
async def process_mysoku(...):
    ...
```

### 8.5 一時ファイル削除

処理完了後24時間で自動削除
```python
# Cron job
0 0 * * * find /var/www/mysoku-python-api/temp -type f -mtime +1 -delete
```

---

## 9. コスト試算

### 9.1 月間1,000枚処理の場合

| 項目 | コスト |
|------|--------|
| X-Server (WordPress) | ¥1,000 |
| ConoHa VPS 1GB | ¥968 |
| Claude API (1,000枚) | ¥500 |
| ドメイン | ¥100 |
| **合計** | **¥2,568/月** |

### 9.2 収益モデル

**従量課金:**
- 1枚あたり¥80-100

**月額サブスク:**
- 月額¥5,000で100枚まで
- 追加1枚¥30

**想定売上:**
- ¥80/枚 × 1,000枚 = ¥80,000/月
- 粗利: ¥77,432/月

---

## 10. 開発フェーズ

### Phase 1: 環境準備（Week 1）
- [ ] ConoHa VPS契約
- [ ] Python環境構築
- [ ] マイソクPDF収集（50-100枚）

### Phase 2: 機械学習（Week 2）
- [ ] Label Studioセットアップ
- [ ] アノテーション作業
- [ ] YOLO学習
- [ ] 精度確認（目標: mAP 90%以上）

### Phase 3: Python API実装（Week 3）
- [ ] FastAPI実装
- [ ] YOLO統合
- [ ] Claude API統合
- [ ] 画像処理実装
- [ ] テスト

### Phase 4: WordPress実装（Week 3-4）
- [ ] プラグイン開発
- [ ] カスタム投稿タイプ
- [ ] REST API拡張
- [ ] 管理画面

### Phase 5: React統合（Week 4）
- [ ] アップロード画面実装
- [ ] API連携
- [ ] 物件一覧・詳細実装
- [ ] UI/UX調整

### Phase 6: β版リリース（Week 5）
- [ ] 社内テスト
- [ ] β版ユーザー募集
- [ ] フィードバック収集
- [ ] 改善

### Phase 7: 本番リリース（Week 6）
- [ ] 最終テスト
- [ ] ドキュメント整備
- [ ] 決済連携（Stripe等）
- [ ] 正式リリース

---

## 11. エラーハンドリング

### 11.1 Python API側

**想定エラー:**
- YOLO検出失敗（業者情報エリアが見つからない）
- Claude API呼び出し失敗（タイムアウト、レート制限）
- 画像処理エラー（フォント読み込み失敗等）
- PDF変換エラー

**対処:**
```python
try:
    # 処理
except YOLODetectionError:
    return HTTPException(400, "業者情報エリアを検出できませんでした")
except ClaudeAPIError:
    return HTTPException(500, "AI抽出に失敗しました。再試行してください")
except Exception as e:
    logger.error(f"Unexpected error: {e}")
    return HTTPException(500, "予期しないエラーが発生しました")
```

### 11.2 React側

**エラー表示:**
- ユーザーフレンドリーなメッセージ
- リトライボタン
- サポート連絡先

---

## 12. テスト戦略

### 12.1 Python API

**ユニットテスト:**
```python
# pytest
def test_yolo_detection():
    # YOLO推論テスト
    
def test_claude_extraction():
    # Claude API呼び出しテスト
    
def test_pdf_conversion():
    # PDF変換テスト
```

**統合テスト:**
- E2Eでマイソク処理テスト
- 様々なフォーマットのマイソクでテスト

### 12.2 React

**コンポーネントテスト:**
- Jest + React Testing Library

**E2Eテスト:**
- Playwright または Cypress

---

## 13. モニタリング・ログ

### 13.1 ログ出力
```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/mysoku-api.log'),
        logging.StreamHandler()
    ]
)
```

### 13.2 監視項目

- API応答時間
- エラー率
- YOLO検出成功率
- Claude API呼び出し回数・コスト
- ディスク使用量（一時ファイル）

---

## 14. 今後の拡張案

### 14.1 機能追加
- 複数ページのマイソク対応
- バッチ処理（複数ファイル一括処理）
- 過去の処理履歴・再ダウンロード
- マイソクテンプレート選択機能

### 14.2 精度向上
- YOLO学習データ追加（500枚→1000枚）
- Claude Promptチューニング
- OCR精度向上（Tesseract併用）

### 14.3 ビジネス拡張
- API提供（他社へのライセンス販売）
- SaaS化（マルチテナント対応）
- モバイルアプリ

---

## 15. 参考資料

### 15.1 ドキュメント
- FastAPI: https://fastapi.tiangolo.com/
- Ultralytics YOLO: https://docs.ultralytics.com/
- Anthropic Claude API: https://docs.anthropic.com/
- WordPress REST API: https://developer.wordpress.org/rest-api/

### 15.2 開発ツール
- Claude Code: AI駆動コーディング支援
- Label Studio: アノテーションツール
- Postman: API テスト

---

**最終更新:** 2025-02-18  
**作成者:** たかし  
**バージョン:** 1.0
```

このMDファイルをプロジェクトのルートに `SPEC.md` として保存して、Claude Codeに渡せば完璧です！

Claude Codeへの指示例:
```
このSPEC.mdに基づいて、mysoku-python-apiのmain.pyを実装してください。
まずはFastAPIの基本構造とPOST /processエンドポイントの骨組みから始めてください。# マイソク帯替えシステム 開発仕様書

## 1. プロジェクト概要

### 1.1 システム名
マイソク帯替え自動化システム

### 1.2 目的
不動産業界のマイソク（販売図面PDF）の業者情報を自動検出し、自社情報に置き換える処理を完全自動化する。

### 1.3 主要機能
- PDF内の業者情報エリアを機械学習（YOLO）で自動検出
- Claude APIで業者情報・物件情報を抽出
- 自社情報に自動置き換え
- 処理結果をWordPress物件管理システムに自動登録

---

## 2. システムアーキテクチャ

### 2.1 全体構成
```
┌─────────────────────────────────┐
│  React SPA Frontend             │  https://mysoku-tool.com
│  - ファイルアップロード UI         │
│  - 物件一覧・詳細表示             │
│  - ダッシュボード                │
└────────┬────────────────────────┘
         │
         ├──→ WordPress REST API (認証・データ保存)
         │    https://mysoku-tool.com/wp-json/
         │
         └──→ Python API (帯替え処理)
              https://api.mysoku-tool.com
```

### 2.2 リポジトリ構成
```
📦 mysoku-tool/
├── 📁 mysoku-python-api/          ← Python API（独立リポジトリ）
├── 📁 mysoku-wordpress-plugin/    ← WordPressプラグイン（独立リポジトリ）
└── 📁 mysoku-react-cms/           ← React SPA（既存リポジトリ）
```

---

## 3. Python API仕様

### 3.1 技術スタック
- **言語**: Python 3.11+
- **フレームワーク**: FastAPI
- **機械学習**: YOLOv8 (Ultralytics)
- **AI API**: Claude API (Anthropic)
- **画像処理**: OpenCV, Pillow
- **PDF処理**: PyMuPDF

### 3.2 ディレクトリ構成
```
mysoku-python-api/
├── main.py                      ← FastAPI メインファイル
├── requirements.txt             ← 依存ライブラリ
├── .env                         ← 環境変数（APIキー等）
├── .gitignore
├── README.md
├── models/
│   └── best.pt                  ← YOLO学習済みモデル
├── utils/
│   ├── yolo_detector.py         ← YOLO推論処理
│   ├── claude_extractor.py      ← Claude API連携
│   ├── pdf_processor.py         ← PDF変換・処理
│   └── image_replacer.py        ← 画像置き換え処理
└── temp/                        ← 一時ファイル保存先
    └── {user_id}/
        ├── input.pdf
        ├── input.jpg
        ├── vendor_area.jpg
        └── output.pdf
```

### 3.3 APIエンドポイント

#### POST /process

**リクエスト:**
```
Content-Type: multipart/form-data

Fields:
- pdf: File (マイソクPDFファイル)
- company_info: JSON string (自社情報)
- user_id: string (ユーザーID)
```

**company_info の構造:**
```json
{
  "company": "Keller Williams Tokorozawa",
  "license": "東京都知事(X)第XXXXX号",
  "tel": "04-XXXX-XXXX",
  "fax": "04-XXXX-XXXX",
  "address": "埼玉県所沢市...",
  "agent": "たかし"
}
```

**レスポンス:**
```json
{
  "status": "success",
  "output_url": "https://api.mysoku-tool.com/download/{user_id}/output.pdf",
  "vendor_info": {
    "company": "ABC不動産",
    "license": "東京都知事(1)第12345号",
    "tel": "03-1234-5678",
    "fax": "03-1234-5679",
    "address": "東京都新宿区...",
    "agent": "田中太郎"
  },
  "property_info": {
    "type": "マンション",
    "property_name": "〇〇マンション",
    "price": 5800,
    "address": "東京都新宿区...",
    "land_area": 80.5,
    "building_area": 75.2,
    "floor_plan": "3LDK",
    "age": "築15年",
    "structure": "RC造",
    "station_access": "新宿駅徒歩5分",
    "parking": "1台",
    "features": ["南向き", "角部屋", "リフォーム済"],
    "description": "駅近で便利な..."
  }
}
```

**エラーレスポンス:**
```json
{
  "status": "error",
  "detail": "業者情報エリアを検出できませんでした"
}
```

#### GET /download/{user_id}/output.pdf

**レスポンス:**
- Content-Type: application/pdf
- 帯替え済みPDFファイル

#### GET /health

**レスポンス:**
```json
{
  "status": "ok",
  "yolo_loaded": true,
  "claude_api_available": true
}
```

### 3.4 処理フロー
```
1. PDFファイル受信
   ↓
2. PDF → 画像変換（300dpi）
   ↓
3. YOLO推論：業者情報エリアの座標検出
   - 入力: マイソク画像
   - 出力: (x1, y1, x2, y2) 座標
   ↓
4. 検出エリアを切り抜き
   ↓
5. Claude API呼び出し①：業者情報抽出
   - 入力: 切り抜き画像（Base64）
   - 出力: JSON (会社名、免許番号、電話、FAX、住所、担当者)
   ↓
6. Claude API呼び出し②：物件情報抽出
   - 入力: マイソク全体画像（Base64）
   - 出力: JSON (物件名、価格、住所、面積、間取り、築年数等)
   ↓
7. 画像編集：業者情報エリアを白塗り
   ↓
8. 自社情報を描画
   - フォント: Noto Sans CJK JP
   - レイアウト: 元の位置に合わせて配置
   ↓
9. 画像 → PDF変換
   ↓
10. 一時ディレクトリに保存
   ↓
11. レスポンス返却
```

### 3.5 環境変数 (.env)
```bash
ANTHROPIC_API_KEY=sk-ant-xxxxx
PYTHON_API_SECRET=your-super-secret-key-12345
YOLO_MODEL_PATH=./models/best.pt
TEMP_DIR=./temp
MAX_FILE_SIZE_MB=10
```

### 3.6 requirements.txt
```
fastapi==0.109.0
uvicorn==0.27.0
anthropic==0.18.0
ultralytics==8.1.0
opencv-python==4.9.0.80
pillow==10.2.0
pymupdf==1.23.0
python-multipart==0.0.9
pydantic==2.5.0
python-dotenv==1.0.0
```

---

## 4. YOLO学習仕様

### 4.1 学習データ

**必要枚数:**
- 最低: 100枚
- 推奨: 150-200枚

**データバリエーション:**
- 大手仲介会社: 20%
- 地場の中小不動産会社: 70%
- 個人経営の小規模店: 10%

**物件種別:**
- マンション: 40%
- 戸建: 40%
- 土地: 20%

### 4.2 アノテーション

**ツール:** Label Studio

**ラベル:**
- クラス名: `vendor_info`
- 形式: 矩形（Bounding Box）

**アノテーション範囲:**
業者情報エリア全体（会社名、免許番号、電話、FAX、住所、担当者が全て含まれる範囲）

**フォーマット:** YOLO形式
```
<class_id> <x_center> <y_center> <width> <height>
```

### 4.3 学習パラメータ
```python
model = YOLO('yolov8n.pt')  # nano版（軽量・高速）

results = model.train(
    data='dataset/data.yaml',
    epochs=100,
    imgsz=640,
    batch=16,
    patience=20,
    device='cpu',  # またはGPU: 'cuda' or '0'
    optimizer='Adam',
    lr0=0.01,
    plots=True
)
```

**目標精度:**
- mAP50: 90%以上
- 検出失敗率: 5%以下

### 4.4 データセット構成
```
dataset/
├── images/
│   ├── train/  (80%の画像)
│   └── val/    (20%の画像)
├── labels/
│   ├── train/  (対応するアノテーション .txt)
│   └── val/
└── data.yaml
```

**data.yaml:**
```yaml
train: ./dataset/images/train
val: ./dataset/images/val
nc: 1
names: ['vendor_info']
```

---

## 5. WordPress プラグイン仕様

### 5.1 プラグイン情報

**プラグイン名:** Mysoku Tool  
**説明:** マイソク帯替えツール - 物件管理プラグイン  
**バージョン:** 1.0.0  

### 5.2 ディレクトリ構成
```
mysoku-wordpress-plugin/
├── mysoku-tool.php                   ← プラグインメイン
├── includes/
│   ├── class-property-cpt.php        ← カスタム投稿タイプ
│   ├── class-rest-api.php            ← REST API拡張
│   ├── class-meta-fields.php         ← カスタムフィールド
│   └── class-python-api-client.php   ← Python API通信
├── admin/
│   ├── settings.php                  ← 設定画面
│   ├── property-list-columns.php     ← 一覧カスタマイズ
│   └── css/
│       └── admin-style.css
└── README.md
```

### 5.3 カスタム投稿タイプ: property

**設定:**
```php
register_post_type('property', [
    'labels' => [
        'name' => '物件',
        'singular_name' => '物件',
    ],
    'public' => true,
    'show_in_rest' => true,
    'supports' => ['title', 'editor', 'thumbnail'],
    'menu_icon' => 'dashicons-building',
    'has_archive' => true,
    'rewrite' => ['slug' => 'properties'],
]);
```

### 5.4 カスタムフィールド（全てREST API公開）

**物件基本情報:**
- `property_type`: 物件種別（マンション/戸建/土地）
- `property_name`: 物件名
- `price`: 価格（万円）
- `address`: 住所
- `land_area`: 土地面積（㎡）
- `building_area`: 建物面積（㎡）
- `floor_plan`: 間取り
- `age`: 築年数
- `structure`: 構造
- `station_access`: 最寄駅アクセス
- `parking`: 駐車場
- `features`: 特徴（JSON配列）

**元の業者情報:**
- `original_vendor_company`: 元の会社名
- `original_vendor_license`: 元の免許番号
- `original_vendor_tel`: 元の電話番号
- `original_vendor_fax`: 元のFAX番号
- `original_vendor_address`: 元の住所
- `original_vendor_agent`: 元の担当者名

**ファイル情報:**
- `processed_pdf_url`: 帯替え済みPDF URL
- `extracted_at`: 抽出日時

### 5.5 REST APIエンドポイント拡張

#### GET /wp/v2/property
物件一覧取得（標準WordPressエンドポイント + カスタムフィールド）

#### GET /wp/v2/property/{id}
物件詳細取得

#### POST /wp/v2/property
物件作成（React SPAから直接叩く）

#### POST /mysoku/v1/process（オプション）
WordPress経由でPython APIを叩くプロキシエンドポイント

### 5.6 管理画面設定

**設定項目:**
- Python API URL（例: https://api.mysoku-tool.com）
- Python API Secret Key

**保存先:** wp_options テーブル
- `mysoku_python_api_url`
- `mysoku_python_api_key`

---

## 6. React SPA 実装仕様

### 6.1 新規実装ページ

#### /upload
マイソクアップロード画面

**機能:**
- ファイル選択UI
- アップロード進捗表示
- 処理ステータス表示
- 結果表示（物件情報・業者情報）
- PDFダウンロードリンク
- 物件詳細ページへのリンク

#### /properties
物件一覧画面（既存の可能性あり）

**機能:**
- 物件カード表示
- フィルタリング（種別、価格帯、キーワード）
- ページネーション

#### /properties/{id}
物件詳細画面

**機能:**
- 物件情報詳細表示
- 帯替え済みPDFダウンロード
- 元の業者情報表示
- お問い合わせフォーム

### 6.2 API通信レイヤー

#### services/pythonApi.js
```javascript
export const pythonApi = {
  processMysoku: async (pdfFile, companyInfo, userId) => {
    // Python APIにPOST /process
  },
  
  checkStatus: async (taskId) => {
    // 非同期処理の場合のステータス確認（オプション）
  }
};
```

#### services/wordpressApi.js
```javascript
export const wordpressApi = {
  getCurrentUser: async () => {
    // GET /wp/v2/users/me
  },
  
  getCompanyInfo: async () => {
    // ユーザーのmeta情報から会社情報取得
  },
  
  createProperty: async (propertyData) => {
    // POST /wp/v2/property
  },
  
  getProperties: async (params) => {
    // GET /wp/v2/property
  },
  
  getProperty: async (id) => {
    // GET /wp/v2/property/{id}
  }
};
```

### 6.3 処理フロー（React側）
```
1. ユーザーがPDFファイル選択
   ↓
2. 「処理開始」ボタンクリック
   ↓
3. wordpressApi.getCompanyInfo() で自社情報取得
   ↓
4. pythonApi.processMysoku() でPython APIに送信
   - ローディング表示
   - 進捗表示（オプション）
   ↓
5. Python APIからレスポンス受信
   - vendor_info（元の業者情報）
   - property_info（物件情報）
   - output_url（帯替え済みPDF URL）
   ↓
6. wordpressApi.createProperty() でWordPressに物件登録
   ↓
7. 結果画面表示
   - 抽出された情報をカード表示
   - PDFダウンロードボタン
   - 物件詳細ページへのリンク
```

---

## 7. インフラ構成

### 7.1 本番環境

**WordPress + React SPA:**
- サーバー: X-Server（既存）
- URL: https://mysoku-tool.com
- 役割: フロントエンド、会員管理、決済、物件データ保存

**Python API:**
- サーバー: ConoHa VPS 1GBプラン
- URL: https://api.mysoku-tool.com
- 役割: YOLO推論、Claude API連携、画像処理

### 7.2 DNS設定
```
Aレコード: api.mysoku-tool.com → ConoHa VPS IPアドレス
```

### 7.3 SSL証明書

Let's Encrypt（無料）
```bash
certbot --nginx -d api.mysoku-tool.com
```

### 7.4 Systemdサービス（Python API自動起動）
```ini
[Unit]
Description=Mysoku API
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/var/www/mysoku-python-api
Environment="PATH=/var/www/mysoku-python-api/venv/bin"
Environment="ANTHROPIC_API_KEY=sk-ant-xxxxx"
ExecStart=/var/www/mysoku-python-api/venv/bin/gunicorn main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
Restart=always

[Install]
WantedBy=multi-user.target
```

### 7.5 Nginx設定（リバースプロキシ）
```nginx
server {
    listen 80;
    server_name api.mysoku-tool.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 120s;
    }
}
```

---

## 8. セキュリティ

### 8.1 API認証

**Bearer Token認証:**
```
Authorization: Bearer {PYTHON_API_SECRET}
```

### 8.2 CORS設定
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://mysoku-tool.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 8.3 ファイルサイズ制限

- 最大ファイルサイズ: 10MB

### 8.4 Rate Limiting
```python
@limiter.limit("10/minute")
async def process_mysoku(...):
    ...
```

### 8.5 一時ファイル削除

処理完了後24時間で自動削除
```python
# Cron job
0 0 * * * find /var/www/mysoku-python-api/temp -type f -mtime +1 -delete
```

---

## 9. コスト試算

### 9.1 月間1,000枚処理の場合

| 項目 | コスト |
|------|--------|
| X-Server (WordPress) | ¥1,000 |
| ConoHa VPS 1GB | ¥968 |
| Claude API (1,000枚) | ¥500 |
| ドメイン | ¥100 |
| **合計** | **¥2,568/月** |

### 9.2 収益モデル

**従量課金:**
- 1枚あたり¥80-100

**月額サブスク:**
- 月額¥5,000で100枚まで
- 追加1枚¥30

**想定売上:**
- ¥80/枚 × 1,000枚 = ¥80,000/月
- 粗利: ¥77,432/月

---

## 10. 開発フェーズ

### Phase 1: 環境準備（Week 1）
- [ ] ConoHa VPS契約
- [ ] Python環境構築
- [ ] マイソクPDF収集（50-100枚）

### Phase 2: 機械学習（Week 2）
- [ ] Label Studioセットアップ
- [ ] アノテーション作業
- [ ] YOLO学習
- [ ] 精度確認（目標: mAP 90%以上）

### Phase 3: Python API実装（Week 3）
- [ ] FastAPI実装
- [ ] YOLO統合
- [ ] Claude API統合
- [ ] 画像処理実装
- [ ] テスト

### Phase 4: WordPress実装（Week 3-4）
- [ ] プラグイン開発
- [ ] カスタム投稿タイプ
- [ ] REST API拡張
- [ ] 管理画面

### Phase 5: React統合（Week 4）
- [ ] アップロード画面実装
- [ ] API連携
- [ ] 物件一覧・詳細実装
- [ ] UI/UX調整

### Phase 6: β版リリース（Week 5）
- [ ] 社内テスト
- [ ] β版ユーザー募集
- [ ] フィードバック収集
- [ ] 改善

### Phase 7: 本番リリース（Week 6）
- [ ] 最終テスト
- [ ] ドキュメント整備
- [ ] 決済連携（Stripe等）
- [ ] 正式リリース

---

## 11. エラーハンドリング

### 11.1 Python API側

**想定エラー:**
- YOLO検出失敗（業者情報エリアが見つからない）
- Claude API呼び出し失敗（タイムアウト、レート制限）
- 画像処理エラー（フォント読み込み失敗等）
- PDF変換エラー

**対処:**
```python
try:
    # 処理
except YOLODetectionError:
    return HTTPException(400, "業者情報エリアを検出できませんでした")
except ClaudeAPIError:
    return HTTPException(500, "AI抽出に失敗しました。再試行してください")
except Exception as e:
    logger.error(f"Unexpected error: {e}")
    return HTTPException(500, "予期しないエラーが発生しました")
```

### 11.2 React側

**エラー表示:**
- ユーザーフレンドリーなメッセージ
- リトライボタン
- サポート連絡先

---

## 12. テスト戦略

### 12.1 Python API

**ユニットテスト:**
```python
# pytest
def test_yolo_detection():
    # YOLO推論テスト
    
def test_claude_extraction():
    # Claude API呼び出しテスト
    
def test_pdf_conversion():
    # PDF変換テスト
```

**統合テスト:**
- E2Eでマイソク処理テスト
- 様々なフォーマットのマイソクでテスト

### 12.2 React

**コンポーネントテスト:**
- Jest + React Testing Library

**E2Eテスト:**
- Playwright または Cypress

---

## 13. モニタリング・ログ

### 13.1 ログ出力
```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/mysoku-api.log'),
        logging.StreamHandler()
    ]
)
```

### 13.2 監視項目

- API応答時間
- エラー率
- YOLO検出成功率
- Claude API呼び出し回数・コスト
- ディスク使用量（一時ファイル）

---

## 14. 今後の拡張案

### 14.1 機能追加
- 複数ページのマイソク対応
- バッチ処理（複数ファイル一括処理）
- 過去の処理履歴・再ダウンロード
- マイソクテンプレート選択機能

### 14.2 精度向上
- YOLO学習データ追加（500枚→1000枚）
- Claude Promptチューニング
- OCR精度向上（Tesseract併用）

### 14.3 ビジネス拡張
- API提供（他社へのライセンス販売）
- SaaS化（マルチテナント対応）
- モバイルアプリ

---

## 15. 参考資料

### 15.1 ドキュメント
- FastAPI: https://fastapi.tiangolo.com/
- Ultralytics YOLO: https://docs.ultralytics.com/
- Anthropic Claude API: https://docs.anthropic.com/
- WordPress REST API: https://developer.wordpress.org/rest-api/

### 15.2 開発ツール
- Claude Code: AI駆動コーディング支援
- Label Studio: アノテーションツール
- Postman: API テスト

---

**最終更新:** 2025-02-18  
**作成者:** たかし  
**バージョン:** 1.0
```

このMDファイルをプロジェクトのルートに `SPEC.md` として保存して、Claude Codeに渡せば完璧です！

Claude Codeへの指示例:
```
このSPEC.mdに基づいて、mysoku-python-apiのmain.pyを実装してください。
まずはFastAPIの基本構造とPOST /processエンドポイントの骨組みから始めてください。