#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Create icon files from a source PNG
"""

import os
import subprocess
from PIL import Image

def create_icons(source_png):
    """Create icon sets from a source PNG"""
    if not os.path.exists(source_png):
        print(f"Source PNG not found: {source_png}")
        return False
    
    print(f"Creating icons from {source_png}...")
    
    # Create iconset directory
    iconset_dir = "xrd_icon.iconset"
    os.makedirs(iconset_dir, exist_ok=True)
    
    # Sizes needed for macOS iconset
    sizes = [
        (16, "icon_16x16.png"),
        (32, "icon_16x16@2x.png"),
        (32, "icon_32x32.png"),
        (64, "icon_32x32@2x.png"),
        (128, "icon_128x128.png"),
        (256, "icon_128x128@2x.png"),
        (256, "icon_256x256.png"),
        (512, "icon_256x256@2x.png"),
        (512, "icon_512x512.png"),
        (1024, "icon_512x512@2x.png"),
    ]
    
    # Open source image
    try:
        img = Image.open(source_png)
    except Exception as e:
        print(f"Error opening image: {e}")
        return False
    
    # Generate icons
    for size, filename in sizes:
        try:
            resized = img.resize((size, size), Image.Resampling.LANCZOS)
            path = os.path.join(iconset_dir, filename)
            resized.save(path, "PNG")
            print(f"  Created: {path}")
        except Exception as e:
            print(f"Error creating {filename}: {e}")
    
    # Create .icns (macOS)
    if os.name == 'posix':
        try:
            subprocess.run(['iconutil', '-c', 'icns', iconset_dir], check=True)
            print("✅ Created: xrd_icon.icns")
        except:
            print("Could not create .icns file")
    
    # Create .ico (Windows)
    try:
        img.save('xrd_icon.ico', format='ICO', 
                sizes=[(16,16), (32,32), (48,48), (64,64), (128,128), (256,256)])
        print("✅ Created: xrd_icon.ico")
    except:
        print("Could not create .ico file")
    
    return True

if __name__ == '__main__':
    import sys
    source = sys.argv[1] if len(sys.argv) > 1 else "xrd_icon.png"
    create_icons(source)