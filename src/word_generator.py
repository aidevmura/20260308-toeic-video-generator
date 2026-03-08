"""
word_generator.py
Claude APIを使用してTOEIC単語リストと例文を生成するモジュール
"""

import json
import os
import re
from typing import Any

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class WordEntry(BaseModel):
    word: str
    part_of_speech: str
    pronunciation: str
    japanese: str
    example_sentence: str
    example_japanese: str
    image_prompt: str


class WordList(BaseModel):
    words: list[WordEntry]


SYSTEM_PROMPT = """You are an expert TOEIC vocabulary teacher.
Generate TOEIC vocabulary words appropriate for the 400-point level.
Always respond in valid JSON format only."""

USER_PROMPT_TEMPLATE = """Generate {count} TOEIC vocabulary words suitable for the 400-point level.
For each word, provide:
- word: the English word
- part_of_speech: noun/verb/adjective/adverb
- pronunciation: IPA pronunciation notation (e.g. "/əˈvеɪləbl/")
- japanese: Japanese translation (concise, 1-3 words)
- example_sentence: a simple, natural example sentence using the word (this exact sentence will be used for TTS audio)
- example_japanese: Japanese translation of the example sentence
- image_prompt: a short English description for DALL-E image generation (describe a scene that illustrates the example sentence, no text/letters in image)

Respond ONLY with a JSON object in this exact format:
{{
  "words": [
    {{
      "word": "...",
      "part_of_speech": "...",
      "pronunciation": "...",
      "japanese": "...",
      "example_sentence": "...",
      "example_japanese": "...",
      "image_prompt": "..."
    }}
  ]
}}"""


class WordGenerator:
    def __init__(self) -> None:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY が設定されていません。.env ファイルを確認してください。")
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = "claude-sonnet-4-5"

    def generate(
        self, count: int = 10, exclude_words: list[str] | None = None
    ) -> list[WordEntry]:
        """指定した数のTOEIC単語を生成して返す。exclude_words に含まれる単語は生成しない。"""
        print(f"[word_generator] Claude APIで {count} 件の単語を生成中...")

        prompt = USER_PROMPT_TEMPLATE.format(count=count)
        if exclude_words:
            exclusion = ", ".join(exclude_words)
            prompt += (
                f"\n\nIMPORTANT: Do NOT include any of these words: {exclusion}"
            )

        message = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            system=SYSTEM_PROMPT,
        )

        raw_text = message.content[0].text
        cleaned = self._extract_json(raw_text)

        try:
            data: dict[str, Any] = json.loads(cleaned)
        except json.JSONDecodeError as e:
            print(f"[word_generator] JSONパースエラー: {e}")
            print(f"[word_generator] レスポンス全文:\n{raw_text}")
            raise

        word_list = WordList(**data)

        print(f"[word_generator] {len(word_list.words)} 件の単語を生成しました。")
        return word_list.words

    def _extract_json(self, text: str) -> str:
        """レスポンスからJSONブロックを抽出してクリーニングする"""
        match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if match:
            return match.group(1).strip()
        return text.strip()

    def save_to_json(self, words: list[WordEntry], output_path: str) -> None:
        """単語リストをJSONファイルに保存する"""
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(
                [w.model_dump() for w in words],
                f,
                ensure_ascii=False,
                indent=2,
            )
        print(f"[word_generator] 単語リストを保存しました: {output_path}")

    def load_from_json(self, json_path: str) -> list[WordEntry]:
        """JSONファイルから単語リストを読み込む"""
        with open(json_path, encoding="utf-8") as f:
            data = json.load(f)
        # pronunciationフィールドが存在しない旧データには空文字を補完
        for item in data:
            item.setdefault("pronunciation", "")
        return [WordEntry(**item) for item in data]


if __name__ == "__main__":
    generator = WordGenerator()
    words = generator.generate(count=3)
    for w in words:
        print(f"  {w.word} {w.pronunciation} ({w.part_of_speech}): {w.japanese}")
        print(f"    例文: {w.example_sentence}")
