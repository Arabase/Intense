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
IMAGE_THEMES = {1, 2}
#IMAGE_THEMES = set()

# укажите нужные номера; пустое множество — брать все
TARGET_THEMES = {1}

# Настройки голоса (мужской диктор)
VOICE_AR = "ar-SA-HamedNeural"
VOICE_RU = "ru-RU-DmitryNeural"
SPEECH_RATE = "+0%"
CONCURRENCY_LIMIT = 7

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
        {"name": "Аудио_Рус"},
        {"name": "Reserved_12"},
        {"name": "Reserved_13"},
        {"name": "Reserved_14"},
        {"name": "Reserved_15"},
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
                <div class="audio-btn">{{Аудио_Рус}}</div>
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
                <div class="audio-btn">{{Аудио_Рус}}</div>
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

def clean_for_tts(raw):
    if not raw or raw == "---":
        return ""
    s = re.sub(r"\\sep\s*(?:\{\})?", " ، ", raw)
    s = re.sub(r"\\vb\{([^{}]+)\}\{([^{}]+)\}", r"\1 ، \2", s)
    s = re.sub(r"\\ar\{([^{}]+)\}", r"\1", s)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()

def clean_ru_for_tts(raw):
    if not raw or raw == "---":
        return ""
    s = re.sub(r"\\ar\{[^{}]+\}", "", raw)
    s = re.sub(r"\([^()]*\)", "", s)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()

def get_audio_filename(phrase, speaker):
    if not phrase:
        return ""
    tag = hashlib.md5(f"{speaker}:{SPEECH_RATE}:{phrase}".encode()).hexdigest()[:12]
    return f"arabase_{tag}.mp3"

async def generate_single_audio(sem, phrase, speaker, dest, done, total):
    async with sem:
        for attempt in range(1, 6):
            try:
                tts = edge_tts.Communicate(
                    phrase, speaker, rate=SPEECH_RATE, max_retries=3, retry_delay=2.0
                )
                await tts.save(str(dest))
                await asyncio.sleep(0.35)
                done[0] += 1
                print(f"[{done[0]}/{total}] {speaker}: {phrase[:30]}", flush=True)
                return
            except Exception as e:
                if attempt == 5:
                    print(f"[ОШИБКА] '{phrase}' ({speaker}): {e}", flush=True)
                else:
                    print(f"[Повтор {attempt}/4] Ждём {2 ** attempt}с для '{phrase[:20]}'...", flush=True)
                    await asyncio.sleep(2 ** attempt)


async def generate_all_audios(queue):
    if not queue:
        print("Все аудиофайлы уже в кэше.")
        return
    total = len(queue)
    print(f"Генерация {total} новых MP3-файлов...")
    sem = asyncio.Semaphore(CONCURRENCY_LIMIT)
    done = [0]
    await asyncio.gather(*[
        generate_single_audio(sem, phrase, speaker, dest, done, total)
        for dest, (phrase, speaker) in queue.items()
    ])

def make_tag(text):
    """Формирует валидный тег Anki без пробелов."""
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s+", "_", text.strip())

def sanitize_ru_voice(src):
    if not src or src == "---":
        return ""
    out = re.sub(r"\\ar\{[^{}]+\}", "", src)
    out = re.sub(r"<[^>]+>", "", out)
    return re.sub(r"\s+", " ", out).strip()

def parse_tex_file(filepath):
    raw = re.sub(r"(?<!\\)%.*", "", filepath.read_text(encoding="utf-8"))
    t_num, t_ru, t_ar = "", "", ""
    m_theme = re.search(r"\\vocabtheme", raw)
    if m_theme:
        vals, _ = extract_braced_args(raw, m_theme.end(), 3)
        if vals:
            t_num, t_ru, t_ar = vals
    t_idx = int(t_num) if t_num.isdigit() else 0
    s_ru, s_ar, rows, cursor = "", "", [], 0
    rx = re.compile(r"\\(vocabsec|vocabentry)\b")
    while (m := rx.search(raw, cursor)):
        if m.group(1) == "vocabsec":
            vals, cursor = extract_braced_args(raw, m.end(), 2)
            if vals:
                s_ru, s_ar = vals
        else:
            vals, cursor = extract_braced_args(raw, m.end(), 5)
            if vals and len(vals) == 5:
                e_id, alt_f, main_f, tr_f, note_f = vals
                t_slug = f"{t_idx:02d}_{make_tag(t_ru)}" if t_idx > 0 else make_tag(t_ru)
                s_slug = make_tag(re.sub(r"^\d+\.\s*", "", s_ru))
                tag = f"Арабский_Интенсив::{t_slug}" + (f"::{s_slug}" if s_slug else "")
                uid = f"T{t_num}_{e_id}"
                ar_main, ar_alt, ru_txt = clean_for_tts(main_f), clean_for_tts(alt_f), clean_ru_for_tts(tr_f)
                has_pic = (t_idx in IMAGE_THEMES) and ("\\vb{" not in main_f)
                rows.append({
                    "id": uid, "theme": f"Тема №{t_num}: {t_ru} ({t_ar})",
                    "section": f"{s_ru} ({s_ar})", "main_disp": clean_for_display(main_f),
                    "alt_disp": clean_for_display(alt_f), "trans": clean_for_display(tr_f),
                    "note": clean_for_display(note_f), "tts_main": ar_main,
                    "tts_alt": ar_alt, "tts_ru": ru_txt,
                    "file_main": get_audio_filename(ar_main, VOICE_AR),
                    "file_alt": get_audio_filename(ar_alt, VOICE_AR),
                    "file_ru": get_audio_filename(ru_txt, VOICE_RU),
                    "img_file": f"arabase_img_{uid}.jpg" if has_pic else "",
                    "tag": tag, "theme_int": t_idx, "theme_ru": t_ru,
                })
    return rows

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
        for fk, tk, spk in [("file_main", "tts_main", VOICE_AR), ("file_alt", "tts_alt", VOICE_AR), ("file_ru", "tts_ru", VOICE_RU)]:
            if item[fk]:
                fp = AUDIO_DIR / item[fk]
                media_files.add(str(fp))
                if not fp.exists() or fp.stat().st_size == 0:
                    audio_tasks[fp] = (item[tk], spk)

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

        sound_ru = f"[sound:{item['file_ru']}]" if item["file_ru"] else ""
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
                sound_ru,
                "",
                "",
                "",
                "",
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

