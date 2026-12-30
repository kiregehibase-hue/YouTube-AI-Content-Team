from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math

# Scene 8 visual asset generator. Requires Pillow only.
ROOT = Path(__file__).resolve().parent.parent if False else Path.cwd()
OUT = ROOT / 'assets' / 'scene_08_shots'
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1920, 1080
NAVY = (7, 18, 34)
PANEL = (13, 34, 56)
PANEL2 = (17, 46, 72)
CYAN = (66, 216, 232)
CYAN2 = (28, 151, 180)
BLUE = (73, 132, 235)
PURPLE = (149, 111, 235)
PINK = (241, 113, 166)
GOLD = (245, 190, 94)
WHITE = (235, 245, 250)
MUTED = (155, 180, 198)
GREEN = (102, 211, 167)


def load_font(size, bold=False):
    candidates = []
    if bold:
        candidates += [r'C:\Windows\Fonts\segoeuib.ttf', r'C:\Windows\Fonts\arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
    else:
        candidates += [r'C:\Windows\Fonts\segoeui.ttf', r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()

FONT_HUGE = load_font(76, True)
FONT_TITLE = load_font(54, True)
FONT_MED = load_font(34, True)
FONT_BODY = load_font(27, False)
FONT_SMALL = load_font(21, True)


def rounded(draw, box, radius=28, fill=PANEL, outline=None, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def text_center(draw, xy, text, font, fill=WHITE):
    draw.text(xy, text, font=font, fill=fill, anchor='mm')


def glow(im, xy, radius=220, color=CYAN, alpha=42):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = xy
    d.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(*color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=radius*0.55))
    im.alpha_composite(layer)


def base(index, eyebrow, title, accent=CYAN):
    im = Image.new('RGBA', (W, H), (*NAVY, 255))
    # subtle gradient
    px = im.load()
    for y in range(H):
        t = y / max(1, H-1)
        c = tuple(int(NAVY[k]*(1-t) + (12, 35, 58)[k]*t) for k in range(3))
        for x in range(W):
            px[x, y] = (*c, 255)
    glow(im, (1580, 210), 260, accent, 34)
    glow(im, (250, 880), 220, BLUE, 24)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((92, 72, 345, 122), radius=18, fill=(*accent, 34), outline=(*accent, 150), width=2)
    d.text((218, 97), f'SCENE 08  /  SHOT {index:02d}', font=FONT_SMALL, fill=accent, anchor='mm')
    d.text((92, 155), eyebrow.upper(), font=FONT_SMALL, fill=accent)
    d.text((92, 198), title, font=FONT_TITLE, fill=WHITE)
    d.line((92, 286, 1828, 286), fill=(43, 80, 108), width=2)
    # small timeline motif
    for i in range(14):
        x = 92 + i*18
        d.ellipse((x, 1010, x+6, 1016), fill=accent if i == index % 14 else (65, 94, 116))
    d.text((1828, 1008), 'HOW AI IS CHANGING EVERYDAY LIFE', font=FONT_SMALL, fill=MUTED, anchor='ra')
    return im


def person(d, x, y, scale=1.0, skin=(211, 157, 120), shirt=CYAN2, hair=(42, 32, 38), female=False):
    # x,y are body center and floor coordinate
    head_r = int(55*scale)
    cy = int(y-300*scale)
    d.ellipse((x-head_r, cy-head_r, x+head_r, cy+head_r), fill=skin, outline=(245, 215, 194), width=max(2, int(3*scale)))
    if female:
        d.pieslice((x-head_r-8, cy-head_r-18, x+head_r+8, cy+head_r+90), 180, 360, fill=hair)
        d.rounded_rectangle((x-head_r-9, cy-3, x-head_r+18, cy+105), radius=14, fill=hair)
        d.rounded_rectangle((x+head_r-18, cy-3, x+head_r+9, cy+105), radius=14, fill=hair)
    else:
        d.pieslice((x-head_r-2, cy-head_r-12, x+head_r+2, cy+head_r+25), 180, 360, fill=hair)
    # neck, torso, arms
    d.rounded_rectangle((x-24*scale, cy+head_r-2, x+24*scale, cy+head_r+65*scale), radius=12, fill=skin)
    body_top = cy+head_r+32*scale
    d.rounded_rectangle((x-105*scale, body_top, x+105*scale, y), radius=42, fill=shirt, outline=(105, 177, 197), width=max(2, int(3*scale)))
    d.line((x-70*scale, body_top+45*scale, x-125*scale, body_top+150*scale), fill=skin, width=max(12, int(30*scale)))
    d.line((x+70*scale, body_top+45*scale, x+125*scale, body_top+150*scale), fill=skin, width=max(12, int(30*scale)))
    # face features
    d.ellipse((x-22*scale, cy-4*scale, x-12*scale, cy+7*scale), fill=(38, 43, 48))
    d.ellipse((x+12*scale, cy-4*scale, x+22*scale, cy+7*scale), fill=(38, 43, 48))
    d.arc((x-20*scale, cy+12*scale, x+20*scale, cy+38*scale), 10, 170, fill=(120, 65, 61), width=max(2, int(3*scale)))


def chip(d, box, label, color=CYAN):
    rounded(d, box, 18, fill=(15, 52, 75), outline=(*color, 150), width=2)
    d.text(((box[0]+box[2])//2, (box[1]+box[3])//2), label, font=FONT_SMALL, fill=color, anchor='mm')


def create_shot_01():
    im = base(1, 'Human imagination', 'Before the machine, there was an idea', PURPLE)
    d = ImageDraw.Draw(im)
    rounded(d, (190, 360, 1730, 890), 36, PANEL, (49, 91, 121), 3)
    # desk and lamp
    d.rounded_rectangle((320, 760, 1510, 798), radius=18, fill=(87, 117, 139))
    d.polygon([(470,760),(570,470),(630,470),(700,760)], fill=(53, 78, 102))
    d.ellipse((520, 405, 690, 500), fill=(*GOLD, 220), outline=GOLD, width=4)
    person(d, 1060, 760, 1.0, shirt=(67, 105, 151), female=True)
    # sketch pad
    rounded(d, (1260, 485, 1510, 710), 18, fill=(226, 232, 226), outline=(180, 201, 208), width=3)
    d.line((1300,550,1450,520), fill=(40, 78, 105), width=6)
    d.arc((1305,560,1450,680), 190, 340, fill=(35, 112, 135), width=7)
    d.ellipse((1350,600,1400,650), outline=(35,112,135), width=5)
    chip(d, (350, 835, 650, 875), 'IMAGINATION', PURPLE)
    return im


def create_shot_02():
    im = base(2, 'Generative capabilities', 'One tool. Many creative mediums.', CYAN)
    d = ImageDraw.Draw(im)
    items = [('IMAGE', '▧', PURPLE), ('STORY', 'Aa', GOLD), ('MUSIC', '♫', PINK), ('VIDEO', '▶', CYAN)]
    x0 = 150
    for i, (label, symbol, col) in enumerate(items):
        x = x0 + i*430
        rounded(d, (x, 380, x+360, 820), 34, PANEL, (*col, 150), 3)
        rounded(d, (x+65, 455, x+295, 685), 28, (20, 55, 81), (*col, 120), 2)
        text_center(d, (x+180, 565), symbol, FONT_HUGE, col)
        text_center(d, (x+180, 755), label, FONT_MED, WHITE)
    return im


def create_shot_03():
    im = base(3, 'Everyday creators', 'Creative work is becoming more accessible', BLUE)
    d = ImageDraw.Draw(im)
    cols = [(145, 375, 670, 865), (755, 375, 1280, 865), (1365, 375, 1790, 865)]
    labels = [('SMALL BUSINESS', 'A logo for a new brand', CYAN), ('STUDENT', 'A starting point for an essay', PURPLE), ('FILMMAKER', 'A scene before the shoot', GOLD)]
    for i, (box, (tag, desc, col)) in enumerate(zip(cols, labels)):
        rounded(d, box, 30, PANEL, (*col, 150), 3)
        cx = (box[0]+box[2])//2
        person(d, cx, 705, 0.62, shirt=(47, 110+i*18, 145), female=(i != 2))
        chip(d, (box[0]+32, box[1]+28, box[2]-32, box[1]+78), tag, col)
        text_center(d, (cx, 805), desc, FONT_SMALL, WHITE)
    return im


def create_shot_04():
    im = base(4, 'Human experience', 'Machines can imitate patterns, not lived moments', PINK)
    d = ImageDraw.Draw(im)
    # three cinematic experience panels
    panels = [(140,380,660,850),(700,380,1220,850),(1260,380,1780,850)]
    # rain on a window
    b=panels[0]; rounded(d,b,28,(13,39,61),(63,128,159),3)
    for i in range(9):
        x=b[0]+55+i*52
        d.line((x,b[1]+35,x-25,b[3]-35),fill=(63,154,190),width=5)
        d.ellipse((x-7,b[1]+150+(i%3)*40,x+7,b[1]+164+(i%3)*40),fill=CYAN)
    d.text((b[0]+30,b[3]-65),'A RAINY EVENING',font=FONT_SMALL,fill=WHITE)
    # music and emotion
    b=panels[1]; rounded(d,b,28,(20,37,66),(110,95,175),3)
    text_center(d,(960,570),'♫',load_font(150,True),PINK)
    d.arc((835,445,1085,695),200,520,fill=PURPLE,width=12)
    d.text((b[0]+30,b[3]-65),'A SONG THAT MOVES YOU',font=FONT_SMALL,fill=WHITE)
    # memory heart
    b=panels[2]; rounded(d,b,28,(42,31,56),(164,100,151),3)
    d.polygon([(1520,570),(1460,505),(1400,510),(1365,565),(1370,625),(1520,755),(1670,625),(1675,565),(1640,510),(1580,505)],fill=PINK)
    d.text((b[0]+30,b[3]-65),'A PERSONAL MEMORY',font=FONT_SMALL,fill=WHITE)
    return im


def create_shot_05():
    im = base(5, 'Pattern recognition', 'AI finds connections in existing work', CYAN)
    d = ImageDraw.Draw(im)
    # neural pattern nodes
    nodes = [(360,520),(600,420),(620,690),(900,520),(1160,410),(1160,700),(1510,520)]
    edges=[(0,1),(0,2),(1,3),(2,3),(3,4),(3,5),(4,6),(5,6),(1,2),(4,5)]
    for a,b in edges:
        d.line((*nodes[a],*nodes[b]), fill=(42,132,162), width=8)
    for i,(x,y) in enumerate(nodes):
        col=[CYAN,BLUE,PURPLE,GOLD,PINK,GREEN,CYAN][i]
        d.ellipse((x-48,y-48,x+48,y+48),fill=(17,58,83),outline=col,width=7)
        d.ellipse((x-12,y-12,x+12,y+12),fill=col)
    chip(d,(610,835,1305,890),'RECOGNIZE  →  RECOMBINE  →  GENERATE',CYAN)
    return im


def create_shot_06():
    im = base(6, 'Maya’s first draft', 'Polished words can still feel generic', GOLD)
    d = ImageDraw.Draw(im)
    rounded(d,(150,360,780,900),32,PANEL,(65,115,142),3)
    person(d,465,770,0.83,shirt=(52,111,154),female=True)
    chip(d,(250,825,680,872),'MAYA  /  MARKETING',CYAN)
    rounded(d,(900,380,1740,870),30,(14,38,61),(116,146,163),3)
    d.text((970,430),'AI CAMPAIGN SUGGESTIONS',font=FONT_SMALL,fill=CYAN)
    slogans=['MAKE EVERY DAY BRIGHTER','YOUR FUTURE STARTS HERE','A BETTER WAY TO CONNECT']
    for i,s in enumerate(slogans):
        yy=500+i*105
        rounded(d,(970,yy,1670,yy+75),18,(21,55,78),(59,97,120),2)
        d.text((1010,yy+38),s,font=FONT_MED,fill=(190,208,218),anchor='lm')
    d.text((970,815),'POLISHED  •  ON-BRAND  •  GENERIC',font=FONT_SMALL,fill=GOLD)
    return im


def create_shot_07():
    im = base(7, 'Human perspective', 'Maya adds the story only she knows', GREEN)
    d = ImageDraw.Draw(im)
    rounded(d,(150,365,1770,875),32,PANEL,(61,118,132),3)
    # customer story card
    rounded(d,(260,455,890,785),24,(235,241,235),(180,204,198),3)
    d.ellipse((320,505,430,615),fill=(213,165,128))
    d.arc((310,490,440,630),180,360,fill=(66,53,48),width=17)
    d.text((475,520),'A REAL CUSTOMER',font=FONT_MED,fill=(18,55,71))
    d.text((475,575),'A specific moment.',font=FONT_BODY,fill=(45,75,88))
    d.text((475,620),'A human reason to care.',font=FONT_BODY,fill=(45,75,88))
    # arrows and revised copy
    d.line((950,615,1120,615),fill=GREEN,width=12)
    d.polygon([(1120,615),(1075,583),(1075,647)],fill=GREEN)
    rounded(d,(1180,455,1650,785),24,(17,61,75),(74,190,164),3)
    d.text((1240,515),'REWRITTEN',font=FONT_SMALL,fill=GREEN)
    d.text((1240,585),'Specific.',font=FONT_TITLE,fill=WHITE)
    d.text((1240,660),'Meaningful.',font=FONT_TITLE,fill=WHITE)
    return im


def create_shot_08():
    im = base(8, 'Human + AI', 'Let AI handle the busywork. Keep the meaning human.', CYAN)
    d = ImageDraw.Draw(im)
    # left AI workflow
    rounded(d,(145,380,820,850),32,PANEL,(54,157,185),3)
    chip(d,(205,420,760,475),'AI ASSISTS WITH',CYAN)
    tasks=['FORMATTING','ROUGH DRAFTS','BACKGROUND GENERATION']
    for i,t in enumerate(tasks):
        yy=530+i*90
        rounded(d,(225,yy,740,yy+62),16,(19,55,78),(48,109,133),2)
        d.ellipse((250,yy+18,276,yy+44),fill=CYAN)
        d.text((300,yy+31),t,font=FONT_SMALL,fill=WHITE,anchor='lm')
    # plus
    text_center(d,(960,610),'+',FONT_HUGE,GOLD)
    # human direction
    rounded(d,(1100,380,1775,850),32,PANEL,(89,148,126),3)
    chip(d,(1160,420,1715,475),'PEOPLE BRING',GREEN)
    for i,t in enumerate(['MEANING','EMOTION','INTENT']):
        yy=530+i*90
        rounded(d,(1180,yy,1695,yy+62),16,(24,59,64),(70,142,119),2)
        d.ellipse((1205,yy+18,1231,yy+44),fill=GREEN)
        d.text((1255,yy+31),t,font=FONT_SMALL,fill=WHITE,anchor='lm')
    return im


def create_shot_09():
    im = base(9, 'Creative provocation', 'Unexpected constraints can unlock new ideas', PURPLE)
    d = ImageDraw.Draw(im)
    rounded(d,(150,370,750,865),32,PANEL,(113,91,171),3)
    person(d,450,780,0.8,shirt=(90,76,144),female=False)
    chip(d,(235,810,665,855),'ARTIST EXPERIMENTS',PURPLE)
    # strange constraints cards
    labels=['USE ONLY 3 SHAPES','REVERSE THE PALETTE','START WITH A RANDOM SOUND']
    for i,label in enumerate(labels):
        yy=395+i*145
        rounded(d,(900,yy,1670,yy+105),22,(19,39,66),(113,91,171),3)
        d.text((980,yy+52),label,font=FONT_MED,fill=WHITE,anchor='lm')
    # colorful unexpected composition
    d.ellipse((1430,790,1570,930),fill=PURPLE)
    d.polygon([(1530,725),(1660,790),(1580,900)],fill=GOLD)
    d.rounded_rectangle((1320,820,1455,900),radius=18,fill=CYAN)
    return im


def create_shot_10():
    im = base(10, 'The boundary is shifting', 'AI is moving from logistics into expression', BLUE)
    d = ImageDraw.Draw(im)
    cards=[(170,410,760,790),(790,410,1370,790),(1400,410,1750,790)]
    labs=['DATA','IDEAS','EXPRESSION']
    cols=[CYAN,BLUE,PINK]
    for i,(b,label,col) in enumerate(zip(cards,labs,cols)):
        rounded(d,b,30,PANEL,(*col,160),3)
        cx=(b[0]+b[2])//2; cy=(b[1]+b[3])//2
        if i==0:
            for j in range(4):
                d.rounded_rectangle((cx-120+j*55,cy-85,cx-85+j*55,cy+85),radius=9,fill=col)
        elif i==1:
            d.ellipse((cx-90,cy-90,cx+90,cy+90),outline=col,width=12)
            d.line((cx-65,cy,cx+65,cy),fill=col,width=9)
            d.line((cx,cy-65,cx,cy+65),fill=col,width=9)
        else:
            d.polygon([(cx,cy-110),(cx+105,cy),(cx,cy+110),(cx-105,cy)],fill=col)
        text_center(d,(cx,b[3]-58),label,FONT_MED,WHITE)
    d.line((760,600,790,600),fill=GOLD,width=9)
    d.line((1370,600,1400,600),fill=GOLD,width=9)
    return im


def create_shot_11():
    im = base(11, 'Side-by-side demonstration', 'Same prompt. Two different kinds of result.', GOLD)
    d = ImageDraw.Draw(im)
    # equal frames
    rounded(d,(145,365,925,875),30,PANEL,(87,125,150),3)
    rounded(d,(995,365,1775,875),30,PANEL,(87,125,150),3)
    chip(d,(205,400,865,455),'AI-GENERATED IMAGE',CYAN)
    chip(d,(1055,400,1715,455),'HUMAN-PAINTED ARTWORK',GOLD)
    # AI side: precise symmetric geometric landscape
    x0,y0=535,650
    d.rectangle((220,500,850,790),fill=(21,61,91))
    d.ellipse((465,515,595,645),fill=GOLD)
    d.polygon([(220,760),(390,590),(535,740),(680,575),(850,760)],fill=(44,133,157))
    d.polygon([(220,790),(420,680),(580,790)],fill=(55,96,147))
    d.polygon([(500,790),(690,670),(850,790)],fill=(72,112,154))
    # human side: loose brush-like strokes
    d.rectangle((1070,500,1700,790),fill=(40,49,69))
    d.ellipse((1400,520,1530,650),fill=(232,165,103))
    for i,col in enumerate([(206,108,128),(92,166,152),(217,180,101),(106,131,196),(172,115,190)]):
        y=590+i*38
        d.line((1095,y,1280+(i%2)*90,y-65,1470,y+35,1675,y-25),fill=col,width=24,joint='curve')
    return im


def create_shot_12():
    im = base(12, 'The takeaway', 'TOOL, NOT REPLACEMENT', CYAN)
    d = ImageDraw.Draw(im)
    # balanced human / AI symbols around a bold center title
    rounded(d,(210,395,1710,850),42,(10,30,50),(57,130,153),3)
    # AI spark / chip icon
    rounded(d,(340,520,590,735),35,(20,57,82),(63,194,216),4)
    for xx in range(365,566,50):
        d.line((xx,490,xx,520),fill=CYAN,width=5)
        d.line((xx,735,xx,765),fill=CYAN,width=5)
    for yy in range(555,715,50):
        d.line((310,yy,340,yy),fill=CYAN,width=5)
        d.line((590,yy,620,yy),fill=CYAN,width=5)
    text_center(d,(465,625),'AI',FONT_TITLE,CYAN)
    # human creative icon
    d.ellipse((1330,500,1510,680),fill=(211,157,120),outline=(246,212,188),width=4)
    d.pieslice((1322,480,1518,650),180,360,fill=(44,34,40))
    d.rounded_rectangle((1285,680,1555,795),radius=48,fill=(56,119,153),outline=(93,172,195),width=3)
    text_center(d,(960,590),'TOOL, NOT',FONT_TITLE,WHITE)
    text_center(d,(960,685),'REPLACEMENT',FONT_HUGE,CYAN)
    d.text((960,785),'TECHNOLOGY CAN ASSIST. HUMAN PERSPECTIVE GIVES IT MEANING.',font=FONT_SMALL,fill=MUTED,anchor='mm')
    return im


BUILDERS = [create_shot_01, create_shot_02, create_shot_03, create_shot_04,
            create_shot_05, create_shot_06, create_shot_07, create_shot_08,
            create_shot_09, create_shot_10, create_shot_11, create_shot_12]
NAMES = [
    'shot_01_human_creativity.png', 'shot_02_generative_capabilities.png',
    'shot_03_everyday_creators.png', 'shot_04_human_experience.png',
    'shot_05_pattern_recognition.png', 'shot_06_maya_first_draft.png',
    'shot_07_maya_customer_story.png', 'shot_08_human_ai_collaboration.png',
    'shot_09_creative_provocation.png', 'shot_10_expression_boundary.png',
    'shot_11_ai_vs_human_art.png', 'shot_12_tool_not_replacement.png'
]


def main():
    created=[]
    for builder, name in zip(BUILDERS, NAMES):
        im = builder().convert('RGB')
        path = OUT / name
        im.save(path, format='PNG', optimize=True)
        created.append(path)
        print(f'CREATED {path} | {im.width}x{im.height}')
    print(f'\nSUCCESS: {len(created)} Scene 8 visual assets saved to {OUT}')
    print('Original V1 and existing scene files were not modified.')

if __name__ == '__main__':
    main()
