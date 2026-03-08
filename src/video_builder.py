"""
video_builder.py
PIL で全テキストを描画し、MoviePy で音声と合成して MP4 を生成するモジュール

レイアウト (1080x1080px):
  上部 IMAGE_HEIGHT(450px): DALL-E 画像（アスペクト比保持・余白は背景色）
  ─────────────── アクセントバー (4px)
  下部 TEXT_AREA_H(626px): PIL で textbbox() を使った積み上げテキスト

全テキスト要素が TEXT_AREA_H に収まらない場合、
フォントサイズを 0.9 倍して再計算する。
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from moviepy import (
    AudioArrayClip,
    AudioFileClip,
    ImageClip,
    concatenate_audioclips,
)
from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont

load_dotenv()

# ── 定数 ──────────────────────────────────────────────────────────────────────
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1080
FPS = 24

BG_COLOR = (13, 27, 42)         # #0d1b2a
ACCENT_COLOR_PIL = (99, 102, 241)
AUDIO_FPS = 44100

IMAGE_HEIGHT = 450              # 写真エリア高さ
ACCENT_H = 4
TEXT_Y_START = IMAGE_HEIGHT + ACCENT_H   # 454
TEXT_AREA_H = VIDEO_HEIGHT - TEXT_Y_START  # 626px

TEXT_PADDING_TOP = 32           # テキストエリア内の上余白
TEXT_PADDING_X = 60             # 左右余白（片側）
MAX_TEXT_W = VIDEO_WIDTH - TEXT_PADDING_X * 2  # 960px

# フォント候補
_EN_FONTS = [
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/calibri.ttf",
    "C:/Windows/Fonts/msgothic.ttc",
]
_JP_FONTS = [
    "C:/Windows/Fonts/msgothic.ttc",
    "C:/Windows/Fonts/meiryo.ttc",
    "C:/Windows/Fonts/yugothm.ttc",
    "C:/Windows/Fonts/arial.ttf",
]


def _find_font(candidates: list[str]) -> str:
    for p in candidates:
        if Path(p).exists():
            return p
    raise FileNotFoundError(f"フォントが見つかりません: {candidates}")


FONT_EN_PATH = _find_font(_EN_FONTS)
FONT_JP_PATH = _find_font(_JP_FONTS)

print(f"[video_builder] 英語フォント: {FONT_EN_PATH}")
print(f"[video_builder] 日本語フォント: {FONT_JP_PATH}")


# ── フォントサイズ決定 ────────────────────────────────────────────────────────

def _word_base_size(word: str) -> int:
    n = len(word)
    if n <= 10:
        return 72
    elif n <= 14:
        return 60
    return 48


# ── テキスト要素定義 ──────────────────────────────────────────────────────────

def _build_text_items(
    word: str,
    pronunciation: str,
    part_of_speech: str,
    japanese: str,
    example_sentence: str,
    example_japanese: str,
) -> list[dict]:
    """各テキスト要素を辞書リストで返す（after_gap: 次要素との余白）"""
    items = [
        {
            "text": word,
            "font_path": FONT_EN_PATH,
            "font_size": _word_base_size(word),
            "color": (255, 255, 255),
            "after_gap": 8,
        },
    ]
    if pronunciation:
        items.append({
            "text": pronunciation,
            "font_path": FONT_EN_PATH,
            "font_size": 36,
            "color": (147, 197, 253),   # #93c5fd
            "after_gap": 6,
        })
    items += [
        {
            "text": f"[{part_of_speech}]",
            "font_path": FONT_EN_PATH,
            "font_size": 32,
            "color": (148, 163, 184),   # #94a3b8
            "after_gap": 10,
        },
        {
            "text": japanese,
            "font_path": FONT_JP_PATH,
            "font_size": 48,
            "color": (251, 191, 36),    # #fbbf24
            "after_gap": 14,
        },
        {
            "text": example_sentence,
            "font_path": FONT_EN_PATH,
            "font_size": 30,
            "color": (255, 255, 255),
            "after_gap": 8,
        },
        {
            "text": example_japanese,
            "font_path": FONT_JP_PATH,
            "font_size": 28,
            "color": (148, 163, 184),   # #94a3b8
            "after_gap": 0,
        },
    ]
    return items


# ── PIL テキスト描画ユーティリティ ────────────────────────────────────────────

def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """テキストを max_w 以内で折り返した行リストを返す"""
    words = text.split(" ")
    lines: list[str] = []
    current = ""
    for w in words:
        test = (current + " " + w).strip()
        bbox = font.getbbox(test)
        if bbox[2] - bbox[0] <= max_w:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines or [""]


def _measure_item_height(
    item: dict,
    scale: float,
    draw: ImageDraw.ImageDraw,
    max_w: int,
) -> int:
    """1テキスト要素の総描画高さ（行合計 + after_gap）を返す"""
    fs = max(int(item["font_size"] * scale), 12)
    font = ImageFont.truetype(item["font_path"], fs)
    lines = _wrap_text(item["text"], font, max_w)
    total = 0
    for line in lines:
        bb = draw.textbbox((0, 0), line, font=font)
        total += bb[3] - bb[1] + 4   # 行間 4px
    total += item["after_gap"]
    return total


def _total_text_height(
    items: list[dict],
    scale: float,
    draw: ImageDraw.ImageDraw,
    max_w: int,
) -> int:
    return sum(_measure_item_height(i, scale, draw, max_w) for i in items)


def _draw_text_items(
    draw: ImageDraw.ImageDraw,
    items: list[dict],
    scale: float,
    start_y: int,
    canvas_w: int,
    max_w: int,
) -> None:
    """積み上げ方式でテキスト要素を描画する"""
    current_y = start_y
    for item in items:
        fs = max(int(item["font_size"] * scale), 12)
        font = ImageFont.truetype(item["font_path"], fs)
        lines = _wrap_text(item["text"], font, max_w)
        for line in lines:
            bb = draw.textbbox((0, 0), line, font=font)
            text_w = bb[2] - bb[0]
            x = (canvas_w - text_w) // 2
            draw.text((x, current_y), line, font=font, fill=item["color"])
            line_h = bb[3] - bb[1]
            current_y += line_h + 4   # 行間
        current_y += item["after_gap"]


# ── フレーム画像生成 ──────────────────────────────────────────────────────────

def _build_frame(
    image_path: Path,
    word: str,
    pronunciation: str,
    part_of_speech: str,
    japanese: str,
    example_sentence: str,
    example_japanese: str,
) -> np.ndarray:
    """1080x1080 の PIL フレームを numpy 配列 (H,W,3) で返す"""

    # ── キャンバス ────────────────────────────────────────────────────────
    canvas = PILImage.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), BG_COLOR)

    # ── 写真（アスペクト比保持 + 余白埋め） ──────────────────────────────
    photo = PILImage.open(str(image_path)).convert("RGB")
    pw, ph = photo.size
    ratio = min(VIDEO_WIDTH / pw, IMAGE_HEIGHT / ph)
    nw, nh = int(pw * ratio), int(ph * ratio)
    photo_resized = photo.resize((nw, nh), PILImage.LANCZOS)
    px = (VIDEO_WIDTH - nw) // 2
    py = (IMAGE_HEIGHT - nh) // 2
    canvas.paste(photo_resized, (px, py))

    # ── アクセントバー ────────────────────────────────────────────────────
    draw = ImageDraw.Draw(canvas)
    draw.rectangle(
        [(0, IMAGE_HEIGHT), (VIDEO_WIDTH, IMAGE_HEIGHT + ACCENT_H)],
        fill=ACCENT_COLOR_PIL,
    )

    # ── テキスト要素リスト ────────────────────────────────────────────────
    items = _build_text_items(
        word, pronunciation, part_of_speech,
        japanese, example_sentence, example_japanese,
    )

    # ── フォントスケール計算（TEXT_AREA_H に収まるまで 0.9 倍） ────────
    available_h = TEXT_AREA_H - TEXT_PADDING_TOP
    scale = 1.0
    while scale > 0.2:
        total_h = _total_text_height(items, scale, draw, MAX_TEXT_W)
        if total_h <= available_h:
            break
        scale *= 0.9

    if scale < 1.0:
        print(f"[video_builder] フォント縮小: scale={scale:.2f}")

    # ── テキスト描画 ──────────────────────────────────────────────────────
    text_start_y = TEXT_Y_START + TEXT_PADDING_TOP
    _draw_text_items(draw, items, scale, text_start_y, VIDEO_WIDTH, MAX_TEXT_W)

    return np.array(canvas)


# ── 音声ユーティリティ ────────────────────────────────────────────────────────

def make_silence(duration: float) -> AudioArrayClip:
    n = int(AUDIO_FPS * duration)
    return AudioArrayClip(np.zeros((n, 2), dtype=np.float32), fps=AUDIO_FPS)


# ── メインクラス ──────────────────────────────────────────────────────────────

class VideoBuilder:
    def __init__(self, output_dir: str = "outputs/videos") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def build(
        self,
        word: str,
        part_of_speech: str,
        pronunciation: str,
        japanese: str,
        example_sentence: str,
        example_japanese: str,
        image_path: Path,
        word_audio_path: Path,
        sentence_audio_path: Path,
    ) -> Path:
        """1単語分のMP4動画を生成して保存する"""
        safe = word.replace(" ", "_").lower()
        output_path = self.output_dir / f"{safe}.mp4"

        print(f"[video_builder] 動画生成中: {word}")

        # ── フレーム画像を PIL で生成 → ImageClip に変換 ─────────────────
        frame_array = _build_frame(
            image_path, word, pronunciation, part_of_speech,
            japanese, example_sentence, example_japanese,
        )

        # ── 音声 ─────────────────────────────────────────────────────────
        word_audio = AudioFileClip(str(word_audio_path))
        sentence_audio = AudioFileClip(str(sentence_audio_path))
        silence_dur = 0.5
        total_dur = word_audio.duration + silence_dur + sentence_audio.duration + 1.0
        full_audio = concatenate_audioclips([
            word_audio,
            make_silence(silence_dur),
            sentence_audio,
        ])

        # ── 静止フレームを動画に変換 ─────────────────────────────────────
        video = (
            ImageClip(frame_array)
            .with_duration(total_dur)
            .with_audio(full_audio)
        )

        video.write_videofile(
            str(output_path),
            fps=FPS,
            codec="libx264",
            audio_codec="aac",
            temp_audiofile=str(self.output_dir / "temp_audio.m4a"),
            remove_temp=True,
            logger=None,
            ffmpeg_params=["-crf", "28", "-preset", "fast"],
        )

        word_audio.close()
        sentence_audio.close()
        video.close()

        print(f"[video_builder] 動画を保存しました: {output_path}")
        return output_path


if __name__ == "__main__":
    print("VideoBuilder 初期化 OK")
