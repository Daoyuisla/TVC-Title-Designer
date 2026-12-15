"""TVC 2.0.0. Render only from an original cover and an independent ink mask."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageColor

def require(ok, msg):
    if not ok:
        raise SystemExit(msg)

def rgb(path):
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")

def master(a):
    with Image.open(a.master) as im:
        raw = ImageOps.exif_transpose(im).convert("RGBA")
    dark = a.ink == "dark"
    flat = Image.new("RGBA", raw.size, "white" if dark else "black")
    gray = Image.alpha_composite(flat, raw).convert("L")
    if dark:
        gray = ImageOps.invert(gray)
    gray = gray.point(lambda v: max(0,min(255,round((v-6)*255/245))))
    bounds = gray.point(lambda v: 255 if v>32 else 0).getbbox()
    require(bounds, "Empty lettering")
    x,y,r,b = bounds
    require(min(x,y,gray.width-r,gray.height-b)>0, "Ink touches edge: inspect source")
    require(max(r-x,b-y)>=2048, "Visible ink span below 2048 px")
    print("Visible bounds", bounds)
    return gray.crop(bounds), bounds

def render(a):
    ink, bounds = master(a)
    if a.check_only:
        return
    require(a.output and a.output.suffix.lower()==".png","Specify a PNG output")
    require(0<a.width<=.94,"Width must be positive and <=0.94")
    require(.85<=a.width<=.94 or a.exception,"Nonstandard width requires --exception with reason")
    photo = rgb(a.cover)
    W,H = photo.size
    w,h = ink.size
    # Preserve aspect ratio and enough room for full-size ink below.
    bw = max(W, int(np.ceil(w/.94)))
    bh = round(H*bw/W)
    photo = photo.resize((bw,bh),Image.Resampling.LANCZOS)
    s = min(bw*a.width/w,bh*.94/h)
    tw,th = round(w*s),round(h*s)
    require(min(tw,th)>0,"Invalid aspect ratio")
    left,top = (bw-tw)//2,(bh-th)//2
    require(min(left/bw,top/bh)>=.03-1/min(bw,bh),"Unsafe margin")
    require(tw/bw>=.85-.5/bw or a.exception,"Height limits width. Recompose or document exception.")
    main_ratio = None
    if a.headline:
        x,y,r,b = a.headline
        X,Y,R,B = bounds
        require(X<=x<r<=R and Y<=y<b<=B,"Headline box must be inside visible bounds")
        sub = ink.crop((x-X,y-Y,r-X,b-Y)).point(lambda v:255 if v>32 else 0).getbbox()
        require(sub,"Empty headline region")
        main_ratio = (sub[2]-sub[0])*tw/w/bw
        require(main_ratio>=.85-.5/bw or a.exception,"Main title too narrow. Adjust lettering.")
    else:
        print("REVIEW: main title width not separately measured. Check visually.")
    m = ink.resize((tw,th), Image.Resampling.LANCZOS)
    if a.protect:
        with Image.open(a.protect) as src:
            mask = ImageOps.exif_transpose(src).convert("L")
        require(mask.size==(W,H),"Protection mask must match original cover size")
        mask = mask.resize((bw,bh)).crop((left,top,left+tw,top+th))
        m = Image.fromarray(np.rint(np.asarray(m,dtype=float)*(1-np.asarray(mask)/255)).astype("uint8"))
    visible = m.point(lambda v:255 if v>32 else 0).getbbox()
    require(visible,"No ink visible")
    x,y,r,b = visible
    cx,cy = (left+(x+r)/2)/bw,(top+(y+b)/2)/bh
    require(abs(cx-.5)<=.01 and abs(cy-.5)<=.01,"Visible title off center")
    require((r-x)/bw>=.85-.001 or a.exception,"Visible title too narrow")
    colors = [ImageColor.getrgb("#"+c.lstrip("#")) for c in a.colors]
    strip = Image.new("RGB",(len(colors),1))
    strip.putdata(colors)
    photo.paste(strip.resize((tw,th),Image.Resampling.BILINEAR),(left,top),m)
    lower = max(round(.42*bw),round(1.30*h))
    bg,fg = ("white","black") if a.reverse else ("black","white")
    board = Image.new("RGB",(bw,bh+lower),bg)
    board.paste(photo)
    pos = ((bw-w)//2,bh+(lower-h)//2)
    board.paste(Image.new("RGB",ink.size,fg),pos,ink)
    restored = board.crop((*pos,pos[0]+w,pos[1]+h)).convert("L")
    require(np.array_equal(ImageOps.invert(restored) if a.reverse else restored,ink),"Lower master mismatch")
    if a.verify:
        with Image.open(a.output) as actual:
            require(actual.format=="PNG" and actual.mode=="RGB" and actual.size==board.size and np.array_equal(actual,board),"Board differs from expected render")
    else:
        files = [f.resolve() for f in (a.output,a.preview,a.report) if f]
        require(len(set(files))==len(files) and not any(f.exists() for f in files),"Use distinct new filenames")
        require(not a.preview or a.preview.suffix.lower()==".png","Preview must be PNG")
        require(not a.report or a.report.suffix.lower()==".json","Report must be JSON")
        board.save(a.output)
    info = dict(version="2.0.0",board=board.size,cover_height=bh,ink=ink.size,
                width=(r-x)/bw,center=[cx,cy],headline_width_before_mask=main_ratio,
                exception=a.exception,colors=a.colors,target_width=a.width,reverse=a.reverse,
                ink_mode=a.ink,headline_box=a.headline,protected=bool(a.protect))
    print(json.dumps(info,ensure_ascii=True))
    if not a.verify:
        if a.report:
            a.report.write_text(json.dumps(info,indent=2),encoding="utf-8")
        if a.preview:
            board.thumbnail((720,1200),Image.Resampling.LANCZOS)
            board.save(a.preview)

def main(verify=False):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cover",type=Path)
    p.add_argument("master",type=Path)
    p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--colors",nargs="+",default=["FFF5D9"])
    p.add_argument("--width",type=float,default=.88)
    p.add_argument("--ink",choices=["light","dark"],default="light")
    p.add_argument("--reverse",action="store_true")
    p.add_argument("--headline",type=int,nargs=4,metavar=("X","Y","R","B"))
    p.add_argument("--protect",type=Path)
    p.add_argument("--exception",help="Reason for unusual layout")
    p.set_defaults(verify=verify,check_only=False,preview=None,report=None)
    if not verify:
        p.add_argument("--preview",type=Path)
        p.add_argument("--report",type=Path)
        p.add_argument("--check-only",action="store_true")
    render(p.parse_args())

if __name__=="__main__":
    main()


