from PIL import Image, ImageFilter


SRC = "static/images/thirdeye-logo.png"
DST = "static/images/thirdeye-logo-transparent.png"


def main():
    img = Image.open(SRC).convert("RGBA")
    width, height = img.size
    alpha = Image.new("L", (width, height), 255)
    alpha_pixels = alpha.load()

    step = max(1, min(width, height) // 120)
    border = []
    for x in range(0, width, step):
        border.append(img.getpixel((x, 0))[:3])
        border.append(img.getpixel((x, height - 1))[:3])
    for y in range(0, height, step):
        border.append(img.getpixel((0, y))[:3])
        border.append(img.getpixel((width - 1, y))[:3])

    bg_r, bg_g, bg_b = tuple(sum(color[i] for color in border) // len(border) for i in range(3))

    for y in range(height):
        y_pos = y / height
        for x in range(width):
            r, g, b, _ = img.getpixel((x, y))
            max_channel = max(r, g, b)
            min_channel = min(r, g, b)
            saturation = 0 if max_channel == 0 else (max_channel - min_channel) / max_channel
            distance = ((r - bg_r) ** 2 + (g - bg_g) ** 2 + (b - bg_b) ** 2) ** 0.5

            remove = 0
            if distance < 76 and max_channel < 118:
                remove = max(remove, max(0, min(255, int((92 - distance) * 3.2))))
            if max_channel < 88 and b >= g - 8 and b >= r - 2 and saturation < 0.72:
                remove = max(remove, 210 if max_channel < 58 else 145)
            if y_pos < 0.34 and max_channel < 128 and b >= r and g >= r - 12:
                remove = max(remove, 170)
            if max_channel < 34 and saturation < 0.55:
                remove = 255

            is_cricket_red = r > 130 and g < 115
            is_electric_blue = b > 130 and g > 110 and r < 110
            is_bright_text = r > 185 and g > 185 and b > 185
            if is_cricket_red or is_electric_blue or is_bright_text:
                remove = 0

            alpha_pixels[x, y] = max(0, 255 - remove)

    alpha = alpha.filter(ImageFilter.GaussianBlur(0.7))
    output = img.copy()
    output.putalpha(alpha)
    output.save(DST)
    print(DST)


if __name__ == "__main__":
    main()
