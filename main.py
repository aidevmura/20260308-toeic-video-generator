"""
main.py
TOEIC Video Generator エントリーポイント

使い方:
    python main.py --words 3 --version v7
    python main.py --from-db --category toeic_400 --count 3 --version v7
    python main.py --compile --category toeic_400 --volume 1
    python main.py --words 5 --exclude-words "meeting,schedule"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.audio_generator import AudioGenerator
from src.image_generator import ImageGenerator
from src.video_builder import VideoBuilder
from src.word_generator import WordEntry, WordGenerator

VIDEOS_BASE_DIR = Path("outputs/videos")
WORDS_JSON_PATH = Path("outputs/words.json")


# ── バージョン自動採番 ────────────────────────────────────────────────────────

def _next_version() -> str:
    i = 1
    while (VIDEOS_BASE_DIR / f"v{i}").exists():
        i += 1
    return f"v{i}"


def _resolve_output_dir(version: str | None, output_dir: str | None) -> str:
    if version:
        return str(VIDEOS_BASE_DIR / version)
    if output_dir:
        return output_dir
    auto_ver = _next_version()
    print(f"[main] バージョン自動採番: {auto_ver}")
    return str(VIDEOS_BASE_DIR / auto_ver)


# ── 引数パース ────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="TOEIC 400点レベルの単語学習動画を自動生成します"
    )
    parser.add_argument("--words", type=int, default=10,
                        help="生成する単語数（デフォルト: 10）")
    parser.add_argument("--version", type=str, default=None,
                        help="出力バージョン名 (例: v7)")
    parser.add_argument("--output-dir", type=str, default=None,
                        help="動画の出力先ディレクトリ")
    parser.add_argument("--skip-existing", action="store_true",
                        help="すでに動画が存在する単語をスキップ")
    parser.add_argument("--words-only", action="store_true",
                        help="単語リストのみ生成してJSONに保存")
    parser.add_argument("--from-json", type=str, default=None,
                        help="JSONファイルから単語リストを読み込む")
    parser.add_argument("--exclude-words", type=str, default=None,
                        help="除外する単語をカンマ区切りで指定")
    parser.add_argument("--save-json", type=str, default=None,
                        help="生成した単語リストの保存先JSONパス")

    # DB 連携オプション
    parser.add_argument("--from-db", action="store_true",
                        help="DBから未生成単語を取得して動画生成する")
    parser.add_argument("--category", type=str, default="toeic_400",
                        help="対象カテゴリ (toeic_400 / toeic_500 / toeic_600)")
    parser.add_argument("--count", type=int, default=10,
                        help="DBから取得する単語数")

    # 結合オプション
    parser.add_argument("--compile", action="store_true",
                        help="生成済み動画を1本に結合する")
    parser.add_argument("--volume", type=int, default=1,
                        help="結合するボリューム番号（デフォルト: 1）")

    return parser.parse_args()


# ── 単語ロード ────────────────────────────────────────────────────────────────

def load_or_generate_words(
    generator: WordGenerator,
    args: argparse.Namespace,
) -> list[WordEntry]:

    # DB から取得
    if args.from_db:
        from db.word_manager import get_pending_words
        pending = get_pending_words(args.category, args.count)
        if not pending:
            print(f"[main] DB に未生成単語がありません（カテゴリ: {args.category}）")
            sys.exit(0)
        print(f"[main] DB から {len(pending)} 件の単語を取得しました。")
        # DB 単語を WordEntry に変換（Claude は呼ばない）
        return _db_rows_to_entries(generator, pending)

    # JSON から読み込み
    if args.from_json:
        json_path = Path(args.from_json)
        if not json_path.exists():
            print(f"エラー: JSONファイルが見つかりません: {json_path}")
            sys.exit(1)
        print(f"JSONから単語リストを読み込みます: {json_path}")
        return generator.load_from_json(str(json_path))

    # Claude API で新規生成
    exclude_words = (
        [w.strip() for w in args.exclude_words.split(",") if w.strip()]
        if args.exclude_words else None
    )
    words = generator.generate(count=args.words, exclude_words=exclude_words)
    save_path = args.save_json or str(WORDS_JSON_PATH)
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    generator.save_to_json(words, save_path)
    return words


def _db_rows_to_entries(
    generator: WordGenerator,
    rows: list[dict],
) -> list[WordEntry]:
    """DB 行を Claude API で WordEntry に変換する"""
    word_names = [r["word"] for r in rows]
    print(f"[main] Claude API で {len(word_names)} 件の単語情報を生成中...")
    entries = generator.generate(count=len(word_names), exclude_words=None)

    # 生成された単語がDBの単語と一致しない場合があるため、
    # DB の単語リストをベースに一致するものを使い、残りは生成済みエントリから補完
    entry_map = {e.word.lower(): e for e in entries}
    result = []
    for row in rows:
        w = row["word"]
        if w in entry_map:
            result.append(entry_map[w])
        else:
            # 近い単語が生成された場合は先頭から順に使う
            if entries:
                e = entries.pop(0)
                # word を DB の単語名で上書き
                result.append(e.model_copy(update={"word": w}))
    return result


# ── 動画生成ループ ────────────────────────────────────────────────────────────

def generate_videos(args: argparse.Namespace) -> None:
    output_dir = _resolve_output_dir(args.version, args.output_dir)

    print("=" * 60)
    print("  TOEIC Video Generator")
    print(f"  出力先: {output_dir}")
    print("=" * 60)

    word_gen = WordGenerator()
    image_gen = ImageGenerator(output_dir="outputs/images")
    audio_gen = AudioGenerator(output_dir="outputs/audio")
    video_builder = VideoBuilder(output_dir=output_dir)

    words = load_or_generate_words(word_gen, args)
    print(f"\n対象単語数: {len(words)} 件\n")

    if args.words_only:
        print(f"単語リストを出力しました: {args.save_json or WORDS_JSON_PATH}")
        return

    success_count = 0
    error_words: list[str] = []
    use_db = args.from_db

    for entry in tqdm(words, desc="動画生成中", unit="単語"):
        safe = entry.word.replace(" ", "_").lower()
        video_path = Path(output_dir) / f"{safe}.mp4"

        if args.skip_existing and video_path.exists():
            print(f"  スキップ: {entry.word}")
            success_count += 1
            continue

        try:
            image_path = image_gen.generate(entry.word, entry.image_prompt)

            word_audio_path, sentence_audio_path = audio_gen.generate_for_word(
                word=entry.word,
                sentence=entry.example_sentence,
            )

            built_path = video_builder.build(
                word=entry.word,
                part_of_speech=entry.part_of_speech,
                pronunciation=entry.pronunciation,
                japanese=entry.japanese,
                example_sentence=entry.example_sentence,
                example_japanese=entry.example_japanese,
                image_path=image_path,
                word_audio_path=word_audio_path,
                sentence_audio_path=sentence_audio_path,
            )

            # DB に生成済みを記録
            if use_db:
                from db.word_manager import mark_as_generated
                mark_as_generated(entry.word, str(built_path))

            success_count += 1

        except Exception as e:
            import traceback
            print(f"\n  エラー ({entry.word}): {e}")
            traceback.print_exc()
            error_words.append(entry.word)

    print("\n" + "=" * 60)
    print(f"  完了: {success_count} / {len(words)} 件")
    if error_words:
        print(f"  エラー単語: {', '.join(error_words)}")
    print(f"  出力先: {output_dir}/")
    print("=" * 60)


# ── エントリーポイント ────────────────────────────────────────────────────────

def main() -> None:
    args = parse_args()

    if args.compile:
        # 動画結合モード
        from src.video_compiler import VideoCompiler
        compiler = VideoCompiler(output_dir="outputs/compiled")
        compiler.compile(category=args.category, volume=args.volume)
    else:
        # 動画生成モード
        generate_videos(args)


if __name__ == "__main__":
    main()
