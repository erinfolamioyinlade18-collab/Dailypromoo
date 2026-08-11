import logging
import os
from io import BytesIO
from PIL import Image
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN")


def rgb_to_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def extract_palette(image_bytes: bytes, num_colors: int = 6):
    img = Image.open(BytesIO(image_bytes)).convert("RGB")

    img.thumbnail((200, 200))

    quantized = img.quantize(colors=num_colors, method=Image.MEDIANCUT)
    palette = quantized.getpalette()
    color_counts = quantized.getcolors()

    color_counts.sort(reverse=True, key=lambda x: x[0])

    total_pixels = sum(c[0] for c in color_counts)
    results = []

    for count, idx in color_counts[:num_colors]:
        r = palette[idx * 3]
        g = palette[idx * 3 + 1]
        b = palette[idx * 3 + 2]
        percentage = round((count / total_pixels) * 100, 1)
        results.append({
            "rgb": (r, g, b),
            "hex": rgb_to_hex((r, g, b)),
            "percentage": percentage
        })

    return results


def build_palette_image(colors: list, swatch_size: int = 150) -> bytes:
    width = swatch_size * len(colors)
    height = swatch_size
    palette_img = Image.new("RGB", (width, height))

    for i, color in enumerate(colors):
        swatch = Image.new("RGB", (swatch_size, swatch_size), color["rgb"])
        palette_img.paste(swatch, (i * swatch_size, 0))

    output = BytesIO()
    palette_img.save(output, format="PNG")
    output.seek(0)
    return output.getvalue()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎨 *Color Palette Bot*\n\n"
        "Send me any photo and I'll extract its dominant color palette — "
        "with HEX codes, RGB values, and a visual swatch strip.\n\n"
        "Just upload an image to get started.",
        parse_mode="Markdown"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Usage:\nJust send me a photo (as an image, not a file) and I'll return "
        "its top 6 dominant colors with HEX/RGB codes and a swatch image.",
        parse_mode="Markdown"
    )


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    status_msg = await update.message.reply_text("🎨 Extracting color palette...")

    try:
        photo = update.message.photo[-1]
        photo_file = await photo.get_file()
        image_bytes = await photo_file.download_as_bytearray()

        colors = extract_palette(bytes(image_bytes), num_colors=6)
        swatch_bytes = build_palette_image(colors)

        caption_lines = ["🎨 *Dominant Color Palette*\n"]
        for c in colors:
            caption_lines.append(f"`{c['hex']}`  RGB{c['rgb']}  ({c['percentage']}%)")
        caption = "\n".join(caption_lines)

        swatch_file = BytesIO(swatch_bytes)
        swatch_file.name = "palette.png"

        await update.message.reply_photo(
            photo=swatch_file,
            caption=caption,
            parse_mode="Markdown"
        )
        await status_msg.delete()

    except Exception as e:
        logger.error(f"Palette extraction error: {e}")
        await status_msg.edit_text("❌ Couldn't process that image. Please try a different photo.")


async def handle_non_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "⚠️ Please send an actual photo (not a document/file) so I can extract its colors."
    )


def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable is not set")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_non_photo))

    logger.info("ColorPaletteBot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
