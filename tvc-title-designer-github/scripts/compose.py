"""Compose a centered TVC board from a grayscale master. Requires Pillow and numpy."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageColor

def require(ok, msg):
    if not ok:
        raise SystemExit(msg)

def render(a):
    mask = Image.open(a.master).convert('RGBA')
    base = Image.new('RGBA', mask.size, 'white' if a.ink == 'dark' else 'black')
    gray = Image.alpha_composite(base, mask).convert('L')
    if a.ink == 'dark':
        gray = ImageOps.invert(gray)
    gray = gray.point(lambda x: max(0, min(255, round((x-6)*255/245))))
    box = gray.point(lambda x: 255 if x > 32 else 0).getbbox()
    require(box, 'Empty lettering')
    x,y,r,b = box
    require(min(x,y,gray.width-r,gray.height-b)>0, 'Ink touches source edge. Inspect clipping.')
    print('Native visible bounds:', r-x,b-y)
    require(max(r-x,b-y)>=2048, 'Native ink span below 2048 px')
    if a.check_only:
        return
    require(a.output, 'Supply output PNG')
    for p in [a.output,a.preview]:
        if p:
            require(p.suffix.lower()=='.png' and not p.exists(), 'Choose a new PNG path: '+str(p))
    require(not a.preview or a.preview.resolve()!=a.output.resolve(), 'Use separate preview')
    require(0<a.width<=.90, 'Width fraction must be in (0, .90]')
    ink = gray.crop(gray.getbbox())
    photo = ImageOps.exif_transpose(Image.open(a.cover)).convert('RGB')
    W,H = photo.size
    w,h = ink.size
    scale = max(1, 2560/W, w/(.88*W))
    W,H = round(W*scale),round(H*scale)
    photo = photo.resize((W,H), Image.Resampling.LANCZOS)
    s = min(W*a.width/w,H*.89/h)
    tw,th = round(w*s),round(h*s)
    left,top = (W-tw)//2,(H-th)//2
    require(left>=.049*W and top>=.049*H, 'Unsafe placement')
    m = ink.resize((tw,th),Image.Resampling.LANCZOS)
    palette = [ImageColor.getrgb('#'+c.lstrip('#')) for c in a.colors]
    strip = Image.new('RGB',(len(palette),1))
    strip.putdata(palette)
    color = strip.resize((tw,th),Image.Resampling.BILINEAR)
    photo.paste(color,(left,top),m)
    lower = max(round(.42*W),round(1.30*h))
    bg,fg = ('white','black') if a.reverse else ('black','white')
    board = Image.new('RGB',(W,H+lower),bg)
    board.paste(photo)
    pos = ((W-w)//2,H+(lower-h)//2)
    board.paste(Image.new('RGB',ink.size,fg),pos,ink)
    lower_ink = board.crop((*pos,pos[0]+w,pos[1]+h)).convert('L')
    if a.reverse:
        lower_ink = ImageOps.invert(lower_ink)
    require(np.array_equal(lower_ink,ink),'Lower master mismatch')
    board.save(a.output)
    print('Board:',board.size,'cover height:',H,'title:',tw,th,'center:',left+tw/2,top+th/2)
    if a.preview:
        board.thumbnail((720,1200),Image.Resampling.LANCZOS)
        board.save(a.preview)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cover',type=Path)
    p.add_argument('master',type=Path)
    p.add_argument('output',type=Path,nargs='?')
    p.add_argument('--preview',type=Path)
    p.add_argument('--colors',nargs='+',default=['FFF5D9'])
    p.add_argument('--width',type=float,default=.68)
    p.add_argument('--ink',choices=['light','dark'],default='light')
    p.add_argument('--reverse',action='store_true')
    p.add_argument('--check-only',action='store_true')
    render(p.parse_args())
