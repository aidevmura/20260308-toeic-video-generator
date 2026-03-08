"""
src/video_compiler.py
生成済み単語動画を結合して1本のMP4にまとめるモジュール

処理:
  1. DBから指定カテゴリの生成済み動画を取得
  2. イントロ画面(3秒)を生成
  3. 各単語動画を結合
  4. アウトロ画面(3秒)を生成
  5. outputs/compiled/{output_name}.mp4 に出力
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont
from moviepy import (
    AudioArrayClip,
    ImageClip,
    VideoFileClip,
    concatenate_videoclips,
)

sys.path.insert(0, str(Path(__file__).parent.parent))
from db.word_manager import assign_volume, create_volume, get_generated_words, update_volume_video

VIDEO_W = 1080
VIDEO_H = 1080
FPS = 24
AUDIO_FPS = 44100
BG_COLOR = (13, 27, 42)
ACCENT_COLOR = (99, 102, 241)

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


FONT_EN = _find_font(_EN_FONTS)
FONT_JP = _find_font(_JP_FONTS)


def _make_silence(duration: float) -> AudioArrayClip:
    n = int(AUDIO_FPS * duration)
    return AudioArrayClip(np.zeros((n, 2), dtype=np.float32), fps=AUDIO_FPS)


def _draw_centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    y: int,
    color: tuple,
    canvas_w: int,
) -> int:
    """テキストを水平中央揃えで描画し、描画した高さを返す"""
    lines = text.split("\n")
    current_y = y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        x = (canvas_w - w) // 2
        draw.text((x, current_y), line, font=font, fill=color)
        current_y += h + 8
    return current_y


def _make_card_frame(
    title_lines: list[str],
    subtitle: str = "",
    accent_line: bool = True,
) -> np.ndarray:
    """タイトルカード用の PIL フレームを numpy 配列で返す"""
    canvas = PILImage.new("RGB", (VIDEO_W, VIDEO_H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    # アクセントバー
    if accent_line:
        draw.rectangle([(0, VIDEO_H // 2 - 2), (VIDEO_W, VIDEO_H // 2 + 2)],
                       fill=ACCENT_COLOR)

    center_y = VIDEO_H // 2 - (len(title_lines) * 80) // 2

    try:
        font_large = ImageFont.truetype(FONT_JP, 64)
        font_small = ImageFont.truetype(FONT_JP, 36)
        font_sub = ImageFont.truetype(FONT_EN, 30)
    except Exception:
        font_large = ImageFont.load_default()
        font_small = font_large
        font_sub = font_large

    # タイトル行
    y = center_y
    for line in title_lines:
        bbox = draw.textbbox((0, 0), line, font=font_large)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        draw.text(((VIDEO_W - w) // 2, y), line, font=font_large, fill=(255, 255, 255))
        y += h + 16

    # サブタイトル
    if subtitle:
        y += 20
        bbox = draw.textbbox((0, 0), subtitle, font=font_sub)
        w = bbox[2] - bbox[0]
        draw.text(((VIDEO_W - w) // 2, y), subtitle, font=font_sub,
                  fill=(148, 163, 184))

    return np.array(canvas)


def _make_intro_clip(category: str, volume: int, duration: float = 3.0) -> ImageClip:
    """イントロカードクリップを返す"""
    level = category.replace("toeic_", "")
    title_lines = [
        f"TOEIC {level}点レベル",
        f"必須単語 Vol.{volume}",
    ]
    frame = _make_card_frame(title_lines, subtitle="English Vocabulary")
    return (
        ImageClip(frame)
        .with_duration(duration)
        .with_audio(_make_silence(duration))
    )


def _make_outro_clip(duration: float = 3.0) -> ImageClip:
    """アウトロカードクリップを返す"""
    frame = _make_card_frame(
        title_lines=["チャンネル登録よろしくお願いします"],
        subtitle="Please Subscribe!",
    )
    return (
        ImageClip(frame)
        .with_duration(duration)
        .with_audio(_make_silence(duration))
    )


class VideoCompiler:
    def __init__(self, output_dir: str = "outputs/compiled") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def compile(
        self,
        category: str,
        volume: int,
        output_name: str | None = None,
    ) -> Path:
        """指定カテゴリの生成済み動画を1本に結合して返す"""

        # DB から生成済み動画を取得
        words = get_generated_words(category)
        if not words:
            raise ValueError(f"カテゴリ '{category}' に生成済み動画が見つかりません。")

        # volume_no が未割当の単語を今回のボリュームに割り当て
        unassigned = [w for w in words if w.get("volume_no") is None]
        if unassigned:
            assign_volume([w["id"] for w in unassigned], volume)
            words = get_generated_words(category)

        # 対象は今回のボリュームのみ
        target = [w for w in words if w.get("volume_no") == volume]
        if not target:
            target = words  # フォールバック: volume_no 未設定の場合は全件

        print(f"[compiler] {len(target)} 件の動画を結合します（{category} Vol.{volume}）")

        # 出力パス
        if output_name is None:
            level = category.replace("toeic_", "")
            output_name = f"TOEIC_{level}_vol{volume}"
        output_path = self.output_dir / f"{output_name}.mp4"

        # クリップ読み込み
        clips = []
        clips.append(_make_intro_clip(category, volume))

        for w in target:
            vpath = w.get("video_path")
            if not vpath or not Path(vpath).exists():
                print(f"  スキップ (動画ファイルなし): {w['word']}")
                continue
            print(f"  add: {w['word']} -> {vpath}")
            clips.append(VideoFileClip(str(vpath)))

        clips.append(_make_outro_clip())

        if len(clips) <= 2:
            raise ValueError("有効な単語動画が1件もありません。")

        # 結合・書き出し
        final = concatenate_videoclips(clips, method="compose")
        final.write_videofile(
            str(output_path),
            fps=FPS,
            codec="libx264",
            audio_codec="aac",
            temp_audiofile=str(self.output_dir / "temp_compile.m4a"),
            remove_temp=True,
            logger=None,
            ffmpeg_params=["-crf", "28", "-preset", "fast"],
        )

        for c in clips:
            c.close()
        final.close()

        # DB にボリューム記録
        vol_id = create_volume(
            title=f"TOEIC {category.replace('toeic_', '')}点 Vol.{volume}",
            category=category,
            level=int(category.replace("toeic_", "")),
            word_count=len(target),
        )
        update_volume_video(vol_id, str(output_path))

        print(f"[compiler] [OK] compile done: {output_path}")
        return output_path


if __name__ == "__main__":
    compiler = VideoCompiler()
    print("VideoCompiler 初期化 OK")
