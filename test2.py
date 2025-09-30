import base64
import io
import os
import re
import traceback

import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

load_dotenv(override=True)

REMOVE_BG_API_KEY = os.environ.get("REMOVE_BG_API_KEY", "YOUR_REMOVEBG_API_KEY")
STABILITY_API_KEY = os.environ.get["STABILITY_API_KEY"]

REMOVE_BACKGROUND_ENABLED = False  # True = удалять фон, False = использовать как есть

STABILITY_API_HOST = "https://api.stability.ai"
STABILITY_ENGINE_ID = "stable-diffusion-xl-1024-v1-0"
OUTPUT_IMAGE_SIZE = (
    1024,
    1024,
)
PRODUCT_MAX_SCALE = 0.8
MIN_INPUT_RESOLUTION_WARN = (600, 600)

FONT_PATH = "arial.ttf"
TEXT_COLOR = "white"
TEXT_STROKE_COLOR = "black"
TEXT_STROKE_WIDTH = 1
TEXT_BG_BOX_ENABLED = False
TEXT_BG_BOX_COLOR = (0, 0, 0, 128)
TEXT_BG_BOX_PADDING = 15


def remove_background(image_path):
    """Удаляет фон с изображения с помощью API remove.bg."""
    # (Код функции без изменений)
    if not REMOVE_BG_API_KEY or REMOVE_BG_API_KEY == "YOUR_REMOVEBG_API_KEY":
        print("Ошибка [remove_background]: Ключ API для remove.bg не установлен.")
        return None
    print(f"Удаление фона с изображения: {image_path}...")
    try:
        with open(image_path, "rb") as img_file:
            response = requests.post(
                "https://api.remove.bg/v1.0/removebg",
                files={"image_file": img_file},
                data={"size": "auto"},
                headers={"X-Api-Key": REMOVE_BG_API_KEY},
                timeout=30,
            )
        response.raise_for_status()
        print("Фон успешно удален через remove.bg.")
        return response.content
    except FileNotFoundError:
        print(f"Ошибка [remove_background]: Файл не найден по пути {image_path}")
        return None
    except requests.exceptions.RequestException as e:
        print(f"Ошибка [remove_background]: Ошибка при обращении к API remove.bg: {e}")
        if hasattr(e, "response") and e.response is not None:
            try:
                print(f"Ответ сервера remove.bg: {e.response.json()}")
            except requests.exceptions.JSONDecodeError:
                print(f"Ответ сервера remove.bg (не JSON): {e.response.text}")
        return None
    except Exception as e:
        print(f"Неожиданная ошибка [remove_background]: {e}")
        return None


def extract_key_specs_simple(description):
    """Извлекает *предопределенные* ключевые характеристики из текстового описания."""
    # (Код функции без изменений)
    print("Извлечение ключевых характеристик из описания...")
    specs = {}
    patterns = {
        "CPU": r"(Intel\s*(?:Celeron|Core\s*i\d)[\s\w]+|AMD\s*Ryzen\s*\d\s*\w+)",
        "RAM": r"(?:RAM|ОЗУ)\s*(\d+\s*(?:ГБ|GB))",
        "SSD": r"SSD\s*(\d+\s*(?:ГБ|GB))",
        "HDD": r"HDD\s*(\d+\s*(?:ГБ|GB|ТБ|TB))",
        "Screen": r"(\d{1,2}(?:\.\d)?)\s*\"",
        "OS": r"(Windows\s*\d*\s*(?:Pro|Home|S)?|macOS[\s\w]*|Linux|ChromeOS|Ubuntu|FreeDOS|Без\s*ОС)",
        "GPU": r"(Intel\s*(?:HD|UHD|Iris\s*Xe)\s*Graphics\s*\w*|NVIDIA\s*GeForce\s*[\w\d\s]+|AMD\s*Radeon\s*[\w\d\s]+)",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, description, re.IGNORECASE)
        if match:
            value = (
                match.group(1)
                if key in ["RAM", "SSD", "HDD", "Screen"]
                else match.group(0)
            )
            specs[key] = value.strip()
            print(f"  Найдено: {key} = {specs[key]}")
    important_keys = ["CPU", "RAM", "SSD", "Screen", "OS", "GPU"]
    attractive_specs = {k: specs[k] for k in important_keys if k in specs}
    if not attractive_specs:
        print("  Не удалось извлечь ключевые характеристики по заданным шаблонам.")
    return attractive_specs


def generate_background_stability(prompt, width, height):
    """Генерирует фоновое изображение с помощью API Stability AI."""
    # (Код функции без изменений)
    if not STABILITY_API_KEY or STABILITY_API_KEY == "YOUR_STABILITY_API_KEY":
        print("Ошибка [generate_background]: Ключ API для Stability AI не установлен.")
        return None
    print(f"Генерация фона Stability AI (промпт: '{prompt}')...")
    api_url = f"{STABILITY_API_HOST}/v1/generation/{STABILITY_ENGINE_ID}/text-to-image"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {STABILITY_API_KEY}",
    }
    payload = {
        "text_prompts": [{"text": prompt}],
        "cfg_scale": 7,
        "height": height,
        "width": width,
        "samples": 1,
        "steps": 30,
    }
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=120)
        response.raise_for_status()
        data = response.json()
        if (
            "artifacts" in data
            and len(data["artifacts"]) > 0
            and "base64" in data["artifacts"][0]
        ):
            img_base64 = data["artifacts"][0]["base64"]
            print("Фон успешно сгенерирован Stability AI.")
            return base64.b64decode(img_base64)
        else:
            print(
                "Ошибка [generate_background]: Неожиданный формат ответа от Stability AI."
            )
            print("Ответ сервера:", data)
            return None
    except requests.exceptions.RequestException as e:
        print(
            f"Ошибка [generate_background]: Ошибка при обращении к API Stability AI: {e}"
        )
        if hasattr(e, "response") and e.response is not None:
            try:
                print(f"Ответ сервера Stability AI: {e.response.json()}")
            except requests.exceptions.JSONDecodeError:
                print(f"Ответ сервера Stability AI (не JSON): {e.response.text}")
        return None
    except Exception as e:
        print(f"Неожиданная ошибка [generate_background]: {e}")
        return None


# --- УЛУЧШЕННАЯ Функция композитинга ---
def composite_image(background_bytes, product_bytes, specs, output_path):
    """
    Собирает финальное изображение: накладывает товар и текст на фон.
    Улучшенная версия с проверкой размера, адаптивным текстом и фоном под текст.

    Args:
        background_bytes (bytes): Байты фонового изображения (PNG/JPG).
        product_bytes (bytes): Байты изображения товара (PNG с прозрачностью!).
        specs (dict): Словарь с текстом характеристик для отображения.
        output_path (str): Путь для сохранения итогового изображения.

    Returns:
        bool: True в случае успеха, False в случае ошибки.
    """
    print("Сборка финального изображения (улучшенная версия)...")
    try:
        # Открываем изображения из байтов
        background_img = Image.open(io.BytesIO(background_bytes)).convert("RGBA")
        product_img = Image.open(io.BytesIO(product_bytes)).convert("RGBA")

        bg_width, bg_height = background_img.size
        product_width, product_height = product_img.size
        print(
            f"Размер фона: {bg_width}x{bg_height}, Размер товара: {product_width}x{product_height}"
        )

        # --- Проверка размера входного изображения товара ---
        if (
            product_width < MIN_INPUT_RESOLUTION_WARN[0]
            or product_height < MIN_INPUT_RESOLUTION_WARN[1]
        ):
            print(
                f"Предупреждение: Исходное изображение товара ({product_width}x{product_height}) "
                f"меньше рекомендуемого ({MIN_INPUT_RESOLUTION_WARN[0]}x{MIN_INPUT_RESOLUTION_WARN[1]}). "
                f"Качество итогового изображения может быть низким."
            )

        # --- Масштабирование товара ---
        # Рассчитываем масштаб, чтобы товар занял до PRODUCT_MAX_SCALE % меньшей стороны фона
        # (предотвращает слишком маленькое изображение на непропорциональных фонах)
        target_dim_w = bg_width * PRODUCT_MAX_SCALE
        target_dim_h = bg_height * PRODUCT_MAX_SCALE

        # Масштабируем, сохраняя пропорции, чтобы вписаться в target_dim_w x target_dim_h
        scale_ratio = 1.0
        if product_width > 0 and product_height > 0:
            scale_ratio = min(
                target_dim_w / product_width, target_dim_h / product_height
            )

        # Не позволяем сильно увеличивать очень маленькие картинки, чтобы избежать пикселизации
        # Если картинка меньше 1/4 целевого размера, ограничиваем увеличение до 4x
        # if scale_ratio > 4.0 and (product_width < target_dim_w / 4 or product_height < target_dim_h / 4):
        #      scale_ratio = 4.0
        # Убрал ограничение апскейла для MVP, но оставил комментарий

        new_prod_width = int(product_width * scale_ratio)
        new_prod_height = int(product_height * scale_ratio)

        # Используем LANCZOS для лучшего качества при ресайзе
        product_resized = product_img.resize(
            (new_prod_width, new_prod_height), Image.Resampling.LANCZOS
        )
        print(
            f"Товар масштабирован до: {new_prod_width}x{new_prod_height} (коэфф: {scale_ratio:.2f})"
        )

        # --- Позиционирование товара ---
        # Центрируем по горизонтали, немного смещаем вверх от центра по вертикали
        paste_x = (bg_width - new_prod_width) // 2
        paste_y = (bg_height - new_prod_height) // 2 - int(
            bg_height * 0.05
        )  # Сдвиг вверх на 5%

        # Накладываем товар на фон
        background_img.paste(product_resized, (paste_x, paste_y), product_resized)
        print(f"Товар размещен в позиции ({paste_x},{paste_y}).")

        # --- Подготовка и размещение текста ---
        if specs:
            # Адаптивный размер шрифта
            font_size = max(
                16, int(bg_height / 28)
            )  # Зависит от высоты фона, минимум 16pt
            print(f"Расчетный размер шрифта: {font_size}pt")
            try:
                font = ImageFont.truetype(FONT_PATH, font_size)
            except IOError:
                print(
                    f"Предупреждение: Не найден файл шрифта {FONT_PATH}. Используется шрифт по умолчанию."
                )
                font = ImageFont.load_default()  # Качество будет низким!

            draw = ImageDraw.Draw(background_img)

            # Рассчитываем размеры текстового блока заранее
            text_lines = [f"{key}: {value}" for key, value in specs.items()]
            max_text_width = 0
            line_height_approx = font_size * 1.3  # Примерная высота строки с отступом
            total_text_height = len(text_lines) * line_height_approx

            # Найдем максимальную ширину строки для выравнивания и фона
            for line in text_lines:
                try:  # Pillow >= 10.0.0
                    bbox = draw.textbbox((0, 0), line, font=font)
                    line_width = bbox[2] - bbox[0]
                except AttributeError:  # Pillow < 10.0.0
                    line_width, _ = draw.textsize(line, font=font)
                max_text_width = max(max_text_width, line_width)

            # Позиция для всего текстового блока (под товаром)
            text_block_y_start = (
                paste_y + new_prod_height + int(bg_height * 0.04)
            )  # Отступ 4% высоты фона
            text_block_x_start = (
                bg_width - max_text_width
            ) // 2  # Центрируем блок по горизонтали

            # --- Рисуем фон под текстом (если включено) ---
            if TEXT_BG_BOX_ENABLED:
                box_x0 = text_block_x_start - TEXT_BG_BOX_PADDING
                box_y0 = text_block_y_start - TEXT_BG_BOX_PADDING
                box_x1 = text_block_x_start + max_text_width + TEXT_BG_BOX_PADDING
                box_y1 = (
                    text_block_y_start + total_text_height + TEXT_BG_BOX_PADDING
                )  # Используем расчетную высоту

                # Ограничиваем выход за пределы изображения
                box_x0 = max(0, box_x0)
                box_y0 = max(0, box_y0)
                box_x1 = min(bg_width, box_x1)
                box_y1 = min(bg_height, box_y1)

                print(
                    f"Рисуем фон под текст в координатах: ({box_x0},{box_y0}) - ({box_x1},{box_y1})"
                )
                # Создаем отдельный слой для фона текста, чтобы управлять прозрачностью
                text_bg_layer = Image.new(
                    "RGBA", background_img.size, (255, 255, 255, 0)
                )
                draw_bg = ImageDraw.Draw(text_bg_layer)
                draw_bg.rectangle(
                    [(box_x0, box_y0), (box_x1, box_y1)], fill=TEXT_BG_BOX_COLOR
                )
                # Накладываем слой с фоном на основное изображение
                background_img = Image.alpha_composite(background_img, text_bg_layer)
                # Пересоздаем объект Draw, так как фон изменился
                draw = ImageDraw.Draw(background_img)

            # --- Рисуем строки текста ---
            current_y = text_block_y_start
            print("Добавление текста характеристик:")
            for line in text_lines:
                # Центрируем каждую строку внутри максимальной ширины блока
                try:  # Pillow >= 10.0.0
                    bbox = draw.textbbox((0, 0), line, font=font)
                    line_width = bbox[2] - bbox[0]
                except AttributeError:  # Pillow < 10.0.0
                    line_width, _ = draw.textsize(line, font=font)

                line_x = (
                    text_block_x_start + (max_text_width - line_width) // 2
                )  # Центрирование внутри блока

                # Рисуем текст с обводкой
                draw.text(
                    (line_x, current_y),
                    line,
                    fill=TEXT_COLOR,
                    font=font,
                    stroke_width=TEXT_STROKE_WIDTH,
                    stroke_fill=TEXT_STROKE_COLOR,
                )
                print(f"  - {line} в ({line_x},{current_y})")
                current_y += line_height_approx  # Переходим к следующей строке

        else:
            print("Нет характеристик для добавления на изображение.")

        # --- Сохранение результата ---
        background_img.save(output_path, "PNG")
        print(f"Финальное изображение успешно сохранено в: {output_path}")
        return True

    except FileNotFoundError:
        print(f"Ошибка [composite_image]: Файл шрифта не найден {FONT_PATH}")
        return False
    except Exception as e:
        print(f"Ошибка [composite_image]: Не удалось собрать изображение: {e}")
        traceback.print_exc()
        return False


# --- Основной блок выполнения (без изменений в логике, но убедитесь, что OUTPUT_IMAGE_SIZE передается в generate_background_stability) ---
if __name__ == "__main__":
    input_image_path = "product_no_bg.png"
    product_description = 'XU133 Ноутбук 14.1", Intel Celeron N4000, RAM 8 ГБ, SSD 256 ГБ, Intel HD Graphics 600, Windows Pro, серебристый, Русская раскладка'
    output_image_path = "final_product_image_v3.png"

    print("--- Запуск MVP генератора изображений (v3 Улучшенный) ---")
    print(f"Удаление фона {'ВКЛЮЧЕНО' if REMOVE_BACKGROUND_ENABLED else 'ВЫКЛЮЧЕНО'}")

    product_bytes = None

    # Шаг 1 (Опциональный): Получение изображения товара
    if REMOVE_BACKGROUND_ENABLED:
        # Тут нужен был бы input_image_path с фоном
        print(
            "Предупреждение: REMOVE_BACKGROUND_ENABLED=True, но скрипт ожидает input_image_path без фона."
        )
        product_bytes = remove_background(
            input_image_path
        )  # Попытка удалить фон, если включено
    else:
        print(
            f"Чтение исходного изображения (ожидается прозрачный фон): {input_image_path}"
        )
        try:
            with open(input_image_path, "rb") as f:
                product_bytes = f.read()
            print("Исходное изображение успешно прочитано.")
        except FileNotFoundError:
            print(f"Ошибка: Исходный файл не найден по пути {input_image_path}")
        except Exception as e:
            print(f"Ошибка при чтении файла {input_image_path}: {e}")

    if product_bytes:
        # Шаг 2: Извлечение характеристик
        key_specs = extract_key_specs_simple(product_description)

        # Шаг 3: Генерация фона
        product_type = "Product"
        match_type = re.match(r"(\w+)\s", product_description)
        if match_type:
            product_type = match_type.group(1)

        prompt_elements = [
            product_type,
            "on professional background",
            "clean",
            "tech theme",
            "minimalist design",
            "soft lighting",
            "product showcase",
            "neutral colors",
        ]
        if "серебристый" in product_description.lower():
            prompt_elements.append("silver color accents")
        elif "черный" in product_description.lower():
            prompt_elements.append("dark color scheme")
        background_prompt = ", ".join(prompt_elements)

        # Передаем корректные размеры для генерации фона
        background_bytes = generate_background_stability(
            background_prompt,
            OUTPUT_IMAGE_SIZE[0],  # Ширина
            OUTPUT_IMAGE_SIZE[1],  # Высота
        )

        if background_bytes:
            success = composite_image(
                background_bytes, product_bytes, key_specs, output_image_path
            )
            if not success:
                print("Ошибка на этапе сборки изображения.")
        else:
            print("Не удалось сгенерировать фон. Сборка изображения отменена.")
    else:
        print("Не удалось получить изображение товара. Сборка изображения отменена.")

    print("--- Выполнение MVP завершено ---")
