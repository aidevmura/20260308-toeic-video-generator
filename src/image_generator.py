"""
image_generator.py
OpenAI DALL-E 3 APIを使用して例文のイメージ画像を生成するモジュール

- 毎回新規生成（キャッシュ不使用）
- 生成後に Pillow で 512x512 にリサイズして JPEG 圧縮保存（容量削減）
- 全プロンプトに統一スタイル指定を付加
"""

import os
from io import BytesIO
from pathlib import Path

import requests
from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image as PILImage

load_dotenv()

# DALL-E 3 は 1024x1024 で生成し、Pillow で 512x512 にリサイズして保存
IMAGE_API_SIZE = "1024x1024"
IMAGE_QUALITY = "standard"
IMAGE_STYLE = "vivid"
SAVE_SIZE = (512, 512)      # Pillow でリサイズ後のサイズ
JPEG_QUALITY = 85           # JPEG 圧縮品質

# 全画像に統一して付加するスタイル指定
STYLE_SUFFIX = (
    "flat design illustration, business people, clean modern style, "
    "colorful but soft colors, simple background, professional, "
    "no text, no letters, vector art style"
)


class ImageGenerator:
    def __init__(self, output_dir: str = "outputs/images") -> None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY が設定されていません。.env ファイルを確認してください。")
        self.client = OpenAI(api_key=api_key)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(self, word: str, image_prompt: str) -> Path:
        """単語に対応する画像を生成して保存する。毎回新規生成（JPEG形式）。"""
        safe_word = word.replace(" ", "_").lower()
        output_path = self.output_dir / f"{safe_word}.jpg"

        print(f"[image_generator] 画像生成中: {word}")

        # 統一スタイルをプロンプト末尾に付加
        prompt = f"{image_prompt}. {STYLE_SUFFIX}"
        print(f"[image_generator]   プロンプト: {prompt[:80]}...")

        response = self.client.images.generate(
            model="dall-e-3",
            prompt=prompt,
            size=IMAGE_API_SIZE,
            quality=IMAGE_QUALITY,
            style=IMAGE_STYLE,
            n=1,
        )

        image_url = response.data[0].url
        self._download_and_compress(image_url, output_path)

        print(f"[image_generator] 画像を保存しました: {output_path}")
        return output_path

    def _download_and_compress(self, url: str, save_path: Path) -> None:
        """URLから画像をダウンロードし、512x512にリサイズしてJPEG保存する"""
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()

        img = PILImage.open(BytesIO(resp.content)).convert("RGB")
        img_resized = img.resize(SAVE_SIZE, PILImage.LANCZOS)
        img_resized.save(str(save_path), "JPEG", quality=JPEG_QUALITY, optimize=True)

    def generate_batch(
        self,
        word_prompt_pairs: list[tuple[str, str]],
    ) -> dict[str, Path]:
        """複数の単語に対して画像を一括生成する"""
        results: dict[str, Path] = {}
        for word, prompt in word_prompt_pairs:
            try:
                path = self.generate(word, prompt)
                results[word] = path
            except Exception as e:
                print(f"[image_generator] エラー ({word}): {e}")
        return results


if __name__ == "__main__":
    generator = ImageGenerator()
    path = generator.generate(
        word="accomplish",
        image_prompt="A person successfully finishing a project and celebrating at a desk",
    )
    print(f"生成した画像: {path}")
