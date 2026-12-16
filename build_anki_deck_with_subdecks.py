import asyncio
import hashlib
import re
import sqlite3
import tempfile
import zipfile
from pathlib import Path
import edge_tts
import genanki
from PIL import Image

# === НАСТРОЙКИ ===
VOCAB_DIR = Path("src/vocabulary")
AUDIO_DIR = Path("audio_cache")
IMAGE_DIR = Path("image_cache")
OUTPUT_APKG = Path("Arabase_Vocabulary.apkg")

# Номера тем, для которых нужны картинки
#IMAGE_THEMES = {1, 2, 3, 5, 6, 7, 8, 13, 14}
IMAGE_THEMES = {1}
#IMAGE_THEMES = set()

# укажите нужные номера; пустое множество — брать все
TARGET_THEMES = {1}

# Настройки голоса (мужской диктор)
VOICE = "ar-SA-HamedNeural"
SPEECH_RATE = "+0%"
CONCURRENCY_LIMIT = 12

# Фиксированные ID модели и колоды
MODEL_ID = 1847293015
DECK_ID = 2094817263

# CSS-стили карточки
CARD_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Noto+Naskh+Arabic:wght@400;600;700&display=swap');

.card {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  font-size: 18px;
  text-align: center;
  color: #1f2937;
  background-color: #f9fafb;
  padding: 20px;
  line-height: 1.5;
}

.nightMode .card {
  color: #f3f4f6;
  background-color: #111827;
}

.meta-header {
  font-weight: 500;
  font-size: 16px;
  color: #374151;
  margin-bottom: 18px;
  padding-bottom: 8px;
  border-bottom: 1px solid #e5e7eb;
}

.nightMode .meta-header {
  color: #d1d5db;
  border-bottom-color: #374151;
}

.arabic-main {
  font-family: "Noto Naskh Arabic", "Traditional Arabic", "Geeza Pro", serif;
  font-size: 44px;
  font-weight: 700;
  direction: rtl;
  line-height: 1.8;
  color: #111827;
  margin: 10px 0;
}

.nightMode .arabic-main {
  color: #ffffff;
}

.arabic-alt {
  font-family: "Noto Naskh Arabic", "Traditional Arabic", "Geeza Pro", serif;
  font-size: 30px;
  font-weight: 400;
  direction: rtl;
  line-height: 1.7;
  color: #047857;
  margin-top: 4px;
}

.nightMode .arabic-alt {
  color: #34d399;
}

.alt-label {
  font-family: sans-serif;
  font-size: 13px;
  color: #6b7280;
  direction: ltr;
  display: inline-block;
  margin-right: 8px;
  vertical-align: middle;
}

.translation {
  font-size: 26px;
  font-weight: 600;
  color: #1d4ed8;
  margin: 15px 0;
}

.nightMode .translation {
  color: #60a5fa;
}

.card-image {
  margin: 15px auto;
}

.card-image img {
  max-width: 280px;
  max-height: 200px;
  border-radius: 12px;
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.12);
  object-fit: cover;
}

.note-box {
  margin-top: 16px;
  padding: 12px 16px;
  background-color: #ffffff;
  border-radius: 10px;
  border: 1px solid #e5e7eb;
  font-size: 15px;
  color: #374151;
  text-align: center;
}

.nightMode .note-box {
  background-color: #1f2937;
  border-color: #374151;
  color: #d1d5db;
}

.ar-inline {
  font-family: "Noto Naskh Arabic", serif;
  font-size: 21px;
  font-weight: 600;
  color: #b45309;
  padding: 0 3px;
}

.nightMode .ar-inline {
  color: #fbbf24;
}

hr#answer {
  border: none;
  border-top: 1px dashed #d1d5db;
  margin: 20px 0;
}

.nightMode hr#answer {
  border-top-color: #4b5563;
}

.audio-btn {
  margin: 6px 0 12px 0;
}
"""

# Описание модели (10 полей, добавлено поле Картинка)
ARABIC_MODEL = genanki.Model(
    MODEL_ID,
    "Арабско-Русский Интенсив (Arabase)",
    fields=[
        {"name": "ID"},
        {"name": "Тема"},
        {"name": "Раздел"},
        {"name": "Арабский_Осн"},
        {"name": "Арабский_Доп"},
        {"name": "Перевод"},
        {"name": "Примечание"},
        {"name": "Аудио_Осн"},
        {"name": "Аудио_Доп"},
        {"name": "Картинка"},
    ],
    templates=[
        {
            "name": "Арабский → Русский",
            "qfmt": """
                <div class="meta-header">{{Тема}} • {{Раздел}}</div>
                <div class="arabic-main">{{Арабский_Осн}}</div>
                <div class="audio-btn">{{Аудио_Осн}}</div>
                {{#Арабский_Доп}}
                  <div class="arabic-alt">
                    <span class="alt-label">(мн. / ж. / масдар)</span> {{Арабский_Доп}}
                  </div>
                  <div class="audio-btn">{{Аудио_Доп}}</div>
                {{/Арабский_Доп}}
            """,
            "afmt": """
                {{FrontSide}}
                <hr id="answer">
                <div class="translation">{{Перевод}}</div>
                {{#Картинка}}
                  <div class="card-image">{{Картинка}}</div>
                {{/Картинка}}
                {{#Примечание}}
                  <div class="note-box">{{Примечание}}</div>
                {{/Примечание}}
            """,
        },
        {
            "name": "Русский → Арабский",
            "qfmt": """
                <div class="meta-header">{{Тема}} • {{Раздел}}</div>
                <div class="translation">{{Перевод}}</div>
                {{#Картинка}}
                  <div class="card-image">{{Картинка}}</div>
                {{/Картинка}}
            """,
            "afmt": """
                {{FrontSide}}
                <hr id="answer">
                <div class="arabic-main">{{Арабский_Осн}}</div>
                <div class="audio-btn">{{Аудио_Осн}}</div>
                {{#Арабский_Доп}}
                  <div class="arabic-alt">
                    <span class="alt-label">(мн. / ж. / масдар)</span> {{Арабский_Доп}}
                  </div>
                  <div class="audio-btn">{{Аудио_Доп}}</div>
                {{/Арабский_Доп}}
                {{#Примечание}}
                  <div class="note-box">{{Примечание}}</div>
                {{/Примечание}}
            """,
        },
    ],
    css=CARD_CSS,
)
def extract_braced_args(text, start_pos, num_args):
    """Извлекает аргументы в фигурных скобках {...} с учётом вложенности."""
    args = []
    pos = start_pos
    n = len(text)

    for _ in range(num_args):
        while pos < n and text[pos].isspace():
            pos += 1
        if pos >= n or text[pos] != "{":
            return None, pos

        depth = 0
        arg_start = pos + 1
        while pos < n:
            if text[pos] == "{":
                depth += 1
            elif text[pos] == "}":
                depth -= 1
                if depth == 0:
                    args.append(text[arg_start:pos].strip())
                    pos += 1
                    break
            pos += 1
    return args, pos

def clean_for_display(text):
    """Очищает LaTeX для красивого отображения на экране."""
    if not text or text == "---":
        return ""

    text = re.sub(r"\\sep\s*(?:\{\})?", " / ", text)
    text = re.sub(r"\\vb\{([^{}]+)\}\{([^{}]+)\}", r"\1 / \2", text)
    text = re.sub(r"\\ar\{([^{}]+)\}", r'<span dir="rtl" class="ar-inline">\1</span>', text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def clean_for_tts(text):
    """Подготавливает чистый текст для озвучки (с паузой-запятой и без HTML)."""
    if not text or text == "---":
        return ""


    text = re.sub(r"\\sep\s*(?:\{\})?", " ، ", text)
    text = re.sub(r"\\vb\{([^{}]+)\}\{([^{}]+)\}", r"\1 ، \2", text)
    text = re.sub(r"\\ar\{([^{}]+)\}", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def make_tag(text):
    """Формирует валидный тег Anki без пробелов."""
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s+", "_", text.strip())

def get_audio_filename(tts_text):
    """Генерирует уникальное имя MP3-файла на основе хэша текста и голоса."""
    if not tts_text:
        return ""
    digest = hashlib.md5(f"{VOICE}:{SPEECH_RATE}:{tts_text}".encode("utf-8")).hexdigest()[:12]
    return f"arabase_{digest}.mp3"

async def generate_single_audio(semaphore, tts_text, filepath, counter, total):
    """Асинхронно скачивает один MP3-файл через edge-tts."""
    async with semaphore:
        communicate = edge_tts.Communicate(tts_text, VOICE, rate=SPEECH_RATE)
        await communicate.save(str(filepath))
        counter[0] += 1
        if counter[0] % 50 == 0 or counter[0] == total:
            print(f"Озвучено файлов: {counter[0]} / {total}")

async def generate_all_audios(tasks_dict):
    """Запускает пакетную генерацию недостающих MP3-файлов."""
    if not tasks_dict:
        print("Все аудиофайлы уже в кэше.")
        return

    total = len(tasks_dict)
    print(f"Генерация {total} новых MP3-файлов (голос: {VOICE})...")
    semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)
    counter = [0]

    coros = [
        generate_single_audio(semaphore, text, path, counter, total)
        for path, text in tasks_dict.items()
    ]
    await asyncio.gather(*coros)

def parse_tex_file(filepath):
    """Парсит .tex файл и возвращает список словарей с данными карточек."""
    content = filepath.read_text(encoding="utf-8")
    content = re.sub(r"(?<!\\)%.*", "", content)

    theme_num, theme_ru, theme_ar = "", "", ""
    theme_match = re.search(r"\\vocabtheme", content)
    if theme_match:
        args, _ = extract_braced_args(content, theme_match.end(), 3)
        if args:
            theme_num, theme_ru, theme_ar = args

    theme_int = int(theme_num) if theme_num.isdigit() else 0
    current_sec_ru, current_sec_ar = "", ""
    entries = []
    pattern = re.compile(r"\\(vocabsec|vocabentry)\b")
    pos = 0

    while True:
        match = pattern.search(content, pos)
        if not match:
            break

        cmd = match.group(1)
        if cmd == "vocabsec":
            args, next_pos = extract_braced_args(content, match.end(), 2)
            if args:
                current_sec_ru, current_sec_ar = args
            pos = next_pos

        elif cmd == "vocabentry":
            args, next_pos = extract_braced_args(content, match.end(), 5)
            if args and len(args) == 5:
                entry_num, form_alt, form_main, translation, note = args

                tag_theme = (
                    f"{theme_int:02d}_{make_tag(theme_ru)}"
                    if theme_int > 0
                    else make_tag(theme_ru)
                )
                sec_clean = re.sub(r"^\d+\.\s*", "", current_sec_ru)
                tag_sec = make_tag(sec_clean)

                full_tag = f"Арабский_Интенсив::{tag_theme}"
                if tag_sec:
                    full_tag += f"::{tag_sec}"

                note_id_str = f"T{theme_num}_{entry_num}"
                tts_main = clean_for_tts(form_main)
                tts_alt = clean_for_tts(form_alt)

                # Ищем картинки только для предметных тем и не для глаголов (\vb)
                is_verb = "\\vb{" in form_main
                need_image = (theme_int in IMAGE_THEMES) and (not is_verb)
                img_filename = f"arabase_img_{note_id_str}.jpg" if need_image else ""

                entries.append({
                    "id": note_id_str,
                    "theme": f"Тема №{theme_num}: {theme_ru} ({theme_ar})",
                    "section": f"{current_sec_ru} ({current_sec_ar})",
                    "main_disp": clean_for_display(form_main),
                    "alt_disp": clean_for_display(form_alt),
                    "trans": clean_for_display(translation),
                    "note": clean_for_display(note),
                    "tts_main": tts_main,
                    "tts_alt": tts_alt,
                    "file_main": get_audio_filename(tts_main),
                    "file_alt": get_audio_filename(tts_alt),
                    "img_file": img_filename,
                    "tag": full_tag,
                    "theme_int": theme_int,
                    "theme_ru": theme_ru,
                })
            pos = next_pos

    return entries

def write_ordered_apkg(package, output_path):
    """Сохраняет .apkg и переупорядочивает карточки строго по темам (T1 -> T2 -> ...)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_apkg = Path(tmpdir) / "temp.apkg"
        package.write_to_file(tmp_apkg)

        with zipfile.ZipFile(tmp_apkg, "r") as zin:
            zin.extractall(tmpdir)

        db_path = Path(tmpdir) / "collection.anki2"
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()

        # Получаем ID карточек, тип шаблона (ord: 0 = Араб->Рус, 1 = Рус->Араб) и поля записи
        rows = cur.execute("""
            SELECT c.id, c.ord, n.flds
            FROM cards c
            JOIN notes n ON c.nid = n.id
        """).fetchall()

        # Сортируем: сначала по номеру темы, затем по номеру слова внутри темы, затем по направлению
        def sort_key(row):
            card_ord = row[1]
            note_id = row[2].split("\x1f")[0]  # Первое поле: ID (например, T1_15)
            m = re.match(r"T(\d+)_(\d+)", note_id)
            if m:
                return (int(m.group(1)), int(m.group(2)), card_ord)
            return (999, 999, card_ord)

        rows.sort(key=sort_key)

        # Записываем новый порядковый номер (due) для каждой карточки
        for new_due, (card_id, _, _) in enumerate(rows, start=1):
            cur.execute("UPDATE cards SET due = ? WHERE id = ?", (new_due, card_id))

        conn.commit()
        conn.close()

        # Переупаковываем обратно в итоговый .apkg
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in Path(tmpdir).iterdir():
                if item.name != "temp.apkg":
                    zout.write(item, item.name)


def main():
    if not VOCAB_DIR.exists():
        print(f"Ошибка: папка {VOCAB_DIR} не найдена.")
        return

    AUDIO_DIR.mkdir(exist_ok=True)
    IMAGE_DIR.mkdir(exist_ok=True)
    all_entries = []

    for tex_file in sorted(VOCAB_DIR.glob("*.tex")):
        file_entries = parse_tex_file(tex_file)
        if TARGET_THEMES:
            file_entries = [e for e in file_entries if e["theme_int"] in TARGET_THEMES]
        if file_entries:
            all_entries.extend(file_entries)
            print(f"Обработан {tex_file.name}: {len(file_entries)} записей")

    if not all_entries:
        print("Нет записей для выбранных тем. Проверьте TARGET_THEMES.")
        return

    audio_tasks = {}
    media_files = set()

    for item in all_entries:
        for file_key, text_key in [("file_main", "tts_main"), ("file_alt", "tts_alt")]:
            fname = item[file_key]
            if fname:
                fpath = AUDIO_DIR / fname
                media_files.add(str(fpath))
                if not fpath.exists() or fpath.stat().st_size == 0:
                    audio_tasks[fpath] = item[text_key]

    # 1. Генерируем аудио
    asyncio.run(generate_all_audios(audio_tasks))

    # 2. Собираем подколоды Anki
    decks = {}
    added_images_count = 0

    for item in all_entries:
        sound_main = f"[sound:{item['file_main']}]" if item["file_main"] else ""
        sound_alt = f"[sound:{item['file_alt']}]" if item["file_alt"] else ""
        img_html = ""

        # Проверяем локальную картинку в image_cache (только если тема в IMAGE_THEMES и не глагол)
        if item["img_file"]:
            base_stem = Path(item["img_file"]).stem  # например, arabase_img_T1_15
            found_img = None
            for ext in (".jpg", ".jpeg", ".png", ".webp"):
                candidate = IMAGE_DIR / f"{base_stem}{ext}"
                if candidate.exists() and candidate.stat().st_size > 0:
                    found_img = candidate
                    break

            if found_img:
                try:
                    with Image.open(found_img) as im:
                        if im.width > 400 or im.height > 400 or im.format != "JPEG":
                            rgb_im = im.convert("RGB")
                            rgb_im.thumbnail((400, 400))
                            rgb_im.save(found_img, "JPEG", quality=80, optimize=True)
                except Exception as e:
                    print(f"Не удалось обработать картинку {found_img.name}: {e}")

                img_html = f'<img src="{found_img.name}">'
                media_files.add(str(found_img))
                added_images_count += 1

        anki_note = genanki.Note(
            model=ARABIC_MODEL,
            fields=[
                item["id"],
                item["theme"],
                item["section"],
                item["main_disp"],
                item["alt_disp"],
                item["trans"],
                item["note"],
                sound_main,
                sound_alt,
                img_html,
            ],
            tags=[item["tag"]],
            guid=genanki.guid_for(item["id"]),
        )
        num = item["theme_int"]
        name = item["theme_ru"] or "Общее"
        d_title = f"Арабско-Русский Интенсив::{num:02d}. {name}" if num > 0 else f"Арабско-Русский Интенсив::{name}"
        if d_title not in decks:
            decks[d_title] = genanki.Deck(DECK_ID + num, d_title)
        decks[d_title].add_note(anki_note)

    package = genanki.Package(list(decks.values()))
    package.media_files = sorted(media_files)
    write_ordered_apkg(package, OUTPUT_APKG)

    print(f"\nГотово! Записей: {len(all_entries)} | Картинок добавлено: {added_images_count}")
    print(f"Пакет сохранён: {OUTPUT_APKG.resolve()}")


if __name__ == "__main__":
    main()

