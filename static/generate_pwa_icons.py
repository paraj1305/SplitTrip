import os
from PIL import Image, ImageDraw, ImageFont

def generate_placeholder(size, text, output_path, bg_color=(99, 102, 241), text_color=(255, 255, 255)):
    """Generates a solid color placeholder image with text."""
    img = Image.new('RGB', size, color=bg_color)
    d = ImageDraw.Draw(img)
    # Just draw text in the center without custom font to keep it simple
    try:
        # Try to load a default font, otherwise it's tiny
        font = ImageFont.load_default()
        text_bbox = d.textbbox((0, 0), text, font=font)
        text_w = text_bbox[2] - text_bbox[0]
        text_h = text_bbox[3] - text_bbox[1]
        
        # Scale up simple text roughly
        scale = min(size[0] // (text_w + 10), size[1] // (text_h + 10))
        if scale > 1:
            try:
                # If truetype is available on OS, try using arial
                font = ImageFont.truetype("arial.ttf", scale * 10)
            except IOError:
                pass
    except Exception:
        font = None

    d.text((size[0]/2, size[1]/2), text, fill=text_color, anchor="mm", font=font)
    img.save(output_path)
    print(f"Generated placeholder {output_path}")

def generate_icons(source_image_path, output_dir):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    sizes = [72, 96, 128, 144, 152, 192, 384, 512]
    
    # Generate screenshots for manifest (Desktop and Mobile)
    generate_placeholder((1280, 720), "Desktop View Placeholder", os.path.join(output_dir, "screenshot-desktop.png"), bg_color=(240, 240, 240), text_color=(50, 50, 50))
    generate_placeholder((720, 1280), "Mobile View Placeholder", os.path.join(output_dir, "screenshot-mobile.png"), bg_color=(240, 240, 240), text_color=(50, 50, 50))

    try:
        with Image.open(source_image_path) as img:
            img = img.convert("RGBA")
            for size in sizes:
                resized_img = img.resize((size, size), Image.Resampling.LANCZOS)
                output_path = os.path.join(output_dir, f'icon-{size}x{size}.png')
                resized_img.save(output_path, "PNG")
                print(f"Generated {output_path}")

            bg_color = (255, 255, 255, 255)
            maskable = Image.new("RGBA", (512, 512), bg_color)
            padded_size = int(512 * 0.8)
            padded_img = img.resize((padded_size, padded_size), Image.Resampling.LANCZOS)
            offset = ((512 - padded_size) // 2, (512 - padded_size) // 2)
            maskable.paste(padded_img, offset, padded_img)
            maskable_path = os.path.join(output_dir, 'maskable_icon.png')
            maskable.save(maskable_path, "PNG")
            print(f"Generated {maskable_path}")

            apple_touch = img.resize((180, 180), Image.Resampling.LANCZOS)
            apple_path = os.path.join(output_dir, 'apple-touch-icon.png')
            apple_touch.save(apple_path, "PNG")
            print(f"Generated {apple_path}")
            
            favicon = img.resize((32, 32), Image.Resampling.LANCZOS)
            favicon_path = os.path.join(output_dir, 'favicon.png')
            favicon.save(favicon_path, "PNG")
            print(f"Generated {favicon_path}")

        print("All PWA icons generated successfully from source image!")
        
    except FileNotFoundError:
        print(f"Warning: Could not find source image at {source_image_path}")
        print("Generating placeholder icons instead so PWA doesn't fail...")
        for size in sizes:
            generate_placeholder((size, size), f"Splitly\n{size}", os.path.join(output_dir, f'icon-{size}x{size}.png'))
        generate_placeholder((512, 512), "Splitly\nMaskable", os.path.join(output_dir, 'maskable_icon.png'))
        generate_placeholder((180, 180), "Splitly\nApple", os.path.join(output_dir, 'apple-touch-icon.png'))
        generate_placeholder((32, 32), "S", os.path.join(output_dir, 'favicon.png'))

    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    source_image = os.path.join(BASE_DIR, "logo.png")
    output_directory = os.path.join(BASE_DIR, "pwa", "icons")
    
    generate_icons(source_image, output_directory)
