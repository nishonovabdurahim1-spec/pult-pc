from PIL import Image, ImageDraw

def draw(s=256):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s // 5, fill=(11, 7, 22, 255))
    d.rounded_rectangle((int(s * .3), int(s * .14), int(s * .7), int(s * .86)), radius=s // 10,
                        outline=(61, 245, 208, 255), width=max(2, s // 20))
    d.ellipse((int(s * .45), int(s * .7), int(s * .55), int(s * .8)), fill=(255, 79, 216, 255))
    return im
