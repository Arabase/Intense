import asyncio
import hashlib
import io
import re
import time
from pathlib import Path
import edge_tts
import genanki
from PIL import Image
import requests

# === НАСТРОЙКИ ===
PIXABAY_API_KEY = "ТВОЙ API КЛЮЧ"

VOCAB_DIR = Path("src/vocabulary")
AUDIO_DIR = Path("audio_cache")
IMAGE_DIR = Path("image_cache")
OUTPUT_APKG = Path("Arabase_Vocabulary.apkg")

# Номера тем, для которых нужно автоматически искать картинки
#IMAGE_THEMES = {1, 2, 3, 5, 6, 7, 8, 13, 14}
IMAGE_THEMES = set()

# Настройки голоса (мужской диктор)
VOICE = "ar-SA-HamedNeural"
SPEECH_RATE = "+0%"
CONCURRENCY_LIMIT = 12

# Фиксированные ID модели и колоды
MODEL_ID = 1847293015
DECK_ID = 2094817263

# CSS-стили карточки
CARD_CSS = """
#@import url('https://googleapis.com');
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
  font-size: 16px;
  font-weight: 500;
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

def extract_search_query(translation):
    """Выделяет главное слово из русского перевода для точного поиска на Pixabay."""
    # Убираем уточнения в скобках: "вытяжка (кухонная)" -> "вытяжка"
    clean = re.sub(r"\([^)]*\)", "", translation)
    # Берём первый вариант до запятой или слеша: "духовка, печь" -> "духовка"
    clean = re.split(r"[,/]", clean)[0].strip()
    return clean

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

def download_pixabay_images(image_tasks):
    """Скачивает и сжимает картинки через Pixabay API с соблюдением лимита запросов."""
    if not image_tasks:
        print("Новых картинок для скачивания нет.")
        return

    if not PIXABAY_API_KEY or "ВСТАВЬТЕ" in PIXABAY_API_KEY:
        print("Внимание: API-ключ Pixabay не указан. Поиск картинок пропущен.")
        return

    total = len(image_tasks)
    print(f"Поиск и загрузка {total} картинок через Pixabay...")
    session = requests.Session()

    for idx, (fpath, query) in enumerate(image_tasks.items(), 1):
        try:
            params = {
                "key": PIXABAY_API_KEY,
                "q": query,
                "lang": "ru",
                "image_type": "vector",
                "safesearch": "true",
                "per_page": 3,
            }
            resp = session.get("https://pixabay.com/api/", params=params, timeout=10)
            
            # Если упёрлись в лимит 100 запросов в минуту — ждём и пробуем снова
            if resp.status_code == 429:
                print("Пауза 30 сек (лимит запросов Pixabay)...")
                time.sleep(30)
                resp = session.get("https://pixabay.com/api/", params=params, timeout=10)

            if resp.status_code != 200 or not resp.text.strip():
                print(f"Пропуск '{query}': сервер вернул код {resp.status_code}")
                continue

            data = resp.json()


            data = resp.json()
            hits = data.get("hits", [])

            if hits:
                img_url = hits[0].get("webformatURL")
                img_resp = session.get(img_url, timeout=10)
                
                # Сжимаем изображение до ширины 400px для экономии места
                img = Image.open(io.BytesIO(img_resp.content)).convert("RGB")
                img.thumbnail((400, 400))
                img.save(fpath, "JPEG", quality=80, optimize=True)
            else:
                # Создаём пустой файл-маркер, чтобы не искать это слово повторно
                fpath.touch()

        except Exception as e:
            print(f"Ошибка при поиске '{query}': {e}")

        if idx % 25 == 0 or idx == total:
            print(f"Обработано картинок: {idx} / {total}")

        # Небольшая пауза (~90 запросов в минуту, чтобы не превысить лимит Pixabay)
        time.sleep(0.65)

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
                    "search_query": extract_search_query(translation) if need_image else "",
                    "tag": full_tag,
                })
            pos = next_pos

    return entries

def main():
    if not VOCAB_DIR.exists():
        print(f"Ошибка: папка {VOCAB_DIR} не найдена.")
        return

    AUDIO_DIR.mkdir(exist_ok=True)
    IMAGE_DIR.mkdir(exist_ok=True)
    all_entries = []

    for tex_file in sorted(VOCAB_DIR.glob("*.tex")):
        file_entries = parse_tex_file(tex_file)
        all_entries.extend(file_entries)
        print(f"Обработан {tex_file.name}: {len(file_entries)} записей")

    audio_tasks = {}
    image_tasks = {}
    media_files = set()

    for item in all_entries:
        for file_key, text_key in [("file_main", "tts_main"), ("file_alt", "tts_alt")]:
            fname = item[file_key]
            if fname:
                fpath = AUDIO_DIR / fname
                media_files.add(str(fpath))
                if not fpath.exists() or fpath.stat().st_size == 0:
                    audio_tasks[fpath] = item[text_key]

        if item["img_file"]:
            img_path = IMAGE_DIR / item["img_file"]
            if not img_path.exists():
                image_tasks[img_path] = item["search_query"]

    # 1. Генерируем аудио
    asyncio.run(generate_all_audios(audio_tasks))

    # 2. Скачиваем картинки
    download_pixabay_images(image_tasks)

    # 3. Собираем колоду Anki
    deck = genanki.Deck(DECK_ID, "Арабско-Русский Интенсив (Arabase)")
    added_images_count = 0

    for item in all_entries:
        sound_main = f"[sound:{item['file_main']}]" if item["file_main"] else ""
        sound_alt = f"[sound:{item['file_alt']}]" if item["file_alt"] else ""
        img_html = ""
        if item["img_file"]:
            img_path = IMAGE_DIR / item["img_file"]
            # Добавляем картинку, только если файл существует и не пустой (размер > 0)
            if img_path.exists() and img_path.stat().st_size > 0:
                try:
                    with Image.open(img_path) as im:
                        # Сжимаем, если картинка больше 400px или сохранена не в JPEG
                        if im.width > 400 or im.height > 400 or im.format != "JPEG":
                            rgb_im = im.convert("RGB")
                            rgb_im.thumbnail((400, 400))
                            rgb_im.save(img_path, "JPEG", quality=80, optimize=True)
                except Exception as e:
                    print(f"Не удалось обработать картинку {img_path.name}: {e}")

                img_html = f'<img src="{item["img_file"]}">'
                media_files.add(str(img_path))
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
        deck.add_note(anki_note)

    package = genanki.Package(deck)
    package.media_files = sorted(media_files)
    package.write_to_file(OUTPUT_APKG)
    print(f"\nГотово! Записей: {len(all_entries)} | Картинок добавлено: {added_images_count}")
    print(f"Пакет сохранён: {OUTPUT_APKG.resolve()}")


if __name__ == "__main__":
    main()

