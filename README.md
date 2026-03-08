# TOEIC Video Generator

TOEIC 400点台に必要な英単語を自動収集し、各単語の学習動画（MP4）を自動生成するシステムです。

## 概要

各単語に対して以下の要素を含むMP4動画を生成します。

- 英単語 + 日本語訳
- 例文（英語）
- 例文のイメージ画像（DALL-E生成）
- 音声（OpenAI TTS生成）

## 必要要件

- Python 3.10+
- FFmpeg（MoviePy の動作に必要）

## セットアップ

### 1. リポジトリをクローン

```bash
git clone <repo-url>
cd 20260308_001_toeic-video-generator
```

### 2. 仮想環境を作成して依存パッケージをインストール

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

### 3. 環境変数を設定

```bash
cp .env.example .env
```

`.env` を開き、APIキーを設定してください。

```
ANTHROPIC_API_KEY=your_anthropic_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
```

### 4. FFmpegのインストール

```bash
# Windowsの場合（winget）
winget install ffmpeg

# またはチョコレートパッケージマネージャー
choco install ffmpeg
```

## 使い方

### 動画を生成する

```bash
python main.py
```

### オプション

```bash
python main.py --words 10        # 生成する単語数（デフォルト: 10）
python main.py --level 400       # TOEICスコアレベル（デフォルト: 400）
python main.py --output videos   # 出力先フォルダ名
```

## フォルダ構成

```
20260308_001_toeic-video-generator/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── main.py                      # エントリーポイント
├── src/
│   ├── word_generator.py        # Claude APIで単語・例文生成
│   ├── image_generator.py       # DALL-Eで画像生成
│   ├── audio_generator.py       # OpenAI TTSで音声生成
│   └── video_builder.py         # MoviePyで動画組み立て
└── outputs/
    ├── images/                  # 生成された画像（PNG）
    ├── audio/                   # 生成された音声（MP3）
    └── videos/                  # 生成された動画（MP4）
```

## 処理フロー

```
1. word_generator.py  → Claude APIで単語リスト・例文をJSON生成
2. image_generator.py → DALL-Eで各単語の例文イメージ画像を生成
3. audio_generator.py → OpenAI TTSで英単語・例文の音声を生成
4. video_builder.py   → 画像・音声・テキストを合成してMP4を出力
```

## 使用API

| API | 用途 |
|-----|------|
| Anthropic Claude | 単語リスト・例文の生成 |
| OpenAI DALL-E 3 | 例文のイメージ画像生成 |
| OpenAI TTS | 英単語・例文の音声合成 |

## 注意事項

- API呼び出しに料金が発生します。生成する単語数に注意してください。
- `outputs/` フォルダ内のファイルは `.gitignore` で除外されています。
