# Crie um arquivo create_favicon.py
from PIL import Image, ImageDraw

# Cria um ícone simples 32x32
img = Image.new('RGB', (32, 32), color=(74, 144, 226))
draw = ImageDraw.Draw(img)
draw.rectangle([8, 8, 24, 24], fill=(255, 255, 255))
img.save('static/favicon.ico')