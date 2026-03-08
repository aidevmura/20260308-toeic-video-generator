"""
audio_generator.py
OpenAI TTS APIを使用して英単語・例文の音声を生成するモジュール

キャッシュは使用しない。毎回 TTS APIで生成し、
画面に表示するテキストと音声テキストが常に同一になることを保証する。
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

TTS_MODEL = "tts-1"
TTS_VOICE = "nova"
TTS_SPEED = 0.9


class AudioGenerator:
    def __init__(self, output_dir: str = "outputs/audio") -> None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY が設定されていません。.env ファイルを確認してください。")
        self.client = OpenAI(api_key=api_key)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_word_audio(self, word: str) -> Path:
        """単語の発音音声を生成して保存する。毎回新規生成する。"""
        safe_word = word.replace(" ", "_").lower()
        output_path = self.output_dir / f"{safe_word}_word.mp3"
        print(f"[audio_generator] 単語音声生成中: {word}")
        self._synthesize(text=word, output_path=output_path, speed=0.8)
        return output_path

    def generate_sentence_audio(self, word: str, sentence: str) -> Path:
        """例文の音声を生成して保存する。
        渡された sentence がそのまま TTS に送られ、動画表示テキストと同一になる。
        毎回新規生成する。
        """
        safe_word = word.replace(" ", "_").lower()
        output_path = self.output_dir / f"{safe_word}_sentence.mp3"
        print(f"[audio_generator] 例文音声生成中: {word}")
        print(f"[audio_generator]   TTS テキスト: {sentence}")
        self._synthesize(text=sentence, output_path=output_path, speed=TTS_SPEED)
        return output_path

    def _synthesize(self, text: str, output_path: Path, speed: float = TTS_SPEED) -> None:
        """テキストを音声に変換してファイルに保存する（既存ファイルは上書き）"""
        response = self.client.audio.speech.create(
            model=TTS_MODEL,
            voice=TTS_VOICE,
            input=text,
            speed=speed,
        )
        response.stream_to_file(output_path)
        print(f"[audio_generator] 音声を保存しました: {output_path}")

    def generate_for_word(self, word: str, sentence: str) -> tuple[Path, Path]:
        """単語と例文の両方の音声を生成する。
        sentence は動画に表示するテキストと同一のものを渡すこと。
        返り値: (word_audio_path, sentence_audio_path)
        """
        word_path = self.generate_word_audio(word)
        sentence_path = self.generate_sentence_audio(word, sentence)
        return word_path, sentence_path


if __name__ == "__main__":
    generator = AudioGenerator()
    word_path, sentence_path = generator.generate_for_word(
        word="accomplish",
        sentence="She managed to accomplish all her goals by the end of the year.",
    )
    print(f"単語音声: {word_path}")
    print(f"例文音声: {sentence_path}")
