import csv
from PIL import Image, ImageDraw, ImageFont
import os

ROWS = 4
COLS = 2
FIRST_HEIGHT = 335
LAST_HEIGHT = 435
OUTLINE_WIDTH = 18

try:
    badge_front = Image.open('single-badge-front.png')
except FileNotFoundError:
    badge_front = Image.new("RGB", (1200, 750), (200, 200, 200))
    ImageDraw.Draw(badge_front).text((10,10), "single-badge-front.png not found", fill=(0,0,0))

bw, bh = badge_front.size
sheet_w, sheet_h = bw * COLS, bh * ROWS

try:
    badge_back = Image.open('single-badge-back.png')
except FileNotFoundError:
    badge_back = Image.new("RGB", (1200, 750), (200, 200, 200))
    ImageDraw.Draw(badge_back).text((10,10), "single-badge-back.png not found", fill=(0,0,0))

# Fonts
try:
    first_font = ImageFont.truetype("C:/Windows/Fonts/Calibri.ttf", size=110)
    last_font = ImageFont.truetype("C:/Windows/Fonts/Calibri.ttf", size=60)
    name_font_bold = ImageFont.truetype("C:/Windows/Fonts/Calibrib.ttf", size=60)
    info_font = ImageFont.truetype("C:/Windows/Fonts/Calibri.ttf", size=50)
except IOError:
    # Fallback to default font if specific fonts are not found
    first_font = ImageFont.load_default()
    last_font = ImageFont.load_default()
    name_font_bold = ImageFont.load_default()
    info_font = ImageFont.load_default()


colors = {
    "member": (88, 155, 0),
    "volunteer": (226, 170, 0),
    "volunteer-member": (208, 14, 27),
    "nonmember": (0, 185, 238)
}

def _rgb_to_hex(rgb):
    return '#{:02x}{:02x}{:02x}'.format(*rgb)

def get_colors():
    return {name: _rgb_to_hex(rgb) for name, rgb in colors.items()}

def update_color(membership_type, hex_color):
    hex_color = hex_color.lstrip('#')
    rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    if membership_type in colors:
        colors[membership_type] = rgb
        return True
    return False

def new_sheet():
    s = Image.new("RGB", (sheet_w, sheet_h), (255, 255, 255))
    return s

def redraw_badge_on_sheet(first_name, last_name, membership_type, id, type, expiry, term, sheet, row):
    """Erases a single row (front and back) and redraws it with new data."""
    
    # Erase the area by drawing a white rectangle
    draw = ImageDraw.Draw(sheet)
    y1 = row * bh
    y2 = y1 + bh
    draw.rectangle([(0, y1), (sheet_w, y2)], fill=(255, 255, 255))

    # Redraw the member on the row
    add_member_to_sheet(first_name, last_name, membership_type, id, type, expiry, term, sheet, row)


def generate_sheets(members_csv='members.csv', out_dir='.', out_prefix='sheet_', show_last=False):
    """
    Generate badge sheets from a CSV file of members. Each member gets a front and a back.
    """
    try:
        with open(members_csv, newline='', encoding='utf-8') as members:
            reader = csv.DictReader(members)
            member_list = list(reader)
    except FileNotFoundError:
        print(f"Error: {members_csv} not found.")
        return []

    i = 0
    sheet = None
    out_files = []
    num_members = len(member_list)

    for i, member in enumerate(member_list):
        member_on_sheet = i % ROWS
        if member_on_sheet == 0:
            if sheet is not None:
                sheet_num = (i // ROWS)
                fname = os.path.join(out_dir, f"{out_prefix}{sheet_num:03}.png")
                sheet.save(fname)
                out_files.append(fname)
            sheet = new_sheet()
        
        add_member_to_sheet(
            member.get("first_name", ""),
            member.get("last_name", ""),
            member.get("membership_type", "member"),
            member.get("id", ""),
            member.get("type", ""),
            member.get("expiry", ""),
            member.get("term", ""),
            sheet,
            member_on_sheet
        )

    if sheet is not None:
        sheet_num = (num_members - 1) // ROWS + 1
        fname = os.path.join(out_dir, f"{out_prefix}{sheet_num:03}.png")
        sheet.save(fname)
        out_files.append(fname)
        if show_last:
            sheet.show()

    return out_files

def add_member_to_sheet(first_name, last_name, membership_type, id, type, expiry, term, sheet, row):
    """
    Adds a member's front and back badge to a sheet on a specific row.
    """
    # Paste badge templates first
    sheet.paste(badge_front, (0, row * bh))
    sheet.paste(badge_back, (bw, row * bh))

    draw = ImageDraw.Draw(sheet)
    outline_color = colors.get(membership_type, colors["member"])
    
    # --- FRONT (Column 0) ---
    c_front = 0
    r_offset = row * bh
    cx_front = c_front * bw + (bw / 2)
    first_name_cap = first_name.strip().lower().title()
    last_name_cap = last_name.strip().lower().title()
    
    draw.text((cx_front, FIRST_HEIGHT + r_offset), first_name_cap, fill=(0, 0, 0), font=first_font, anchor="mt")
    draw.text((cx_front, LAST_HEIGHT + r_offset), last_name_cap, fill=(0, 0, 0), font=last_font, anchor="mt")
    
    draw.rectangle(
        [(c_front * bw, r_offset), ((c_front + 1) * bw - 1, r_offset + bh - 1)],
        fill=None,
        outline=outline_color,
        width=OUTLINE_WIDTH,
    )

    # --- BACK (Column 1) ---
    c_back = 1
    x_back_start = c_back * bw
    y_back_start = r_offset
    cx_back = x_back_start + (bw / 2)
    type = type.strip().lower().title()

    # Border for the back
    draw.rectangle(
        [(x_back_start, y_back_start), (x_back_start + bw - 1, y_back_start + bh - 1)],
        fill=None,
        outline=outline_color,
        width=OUTLINE_WIDTH,
    )

    offset_top = 50

    # Name at top center
    first_name = f"{first_name_cap}"
    draw.text((cx_back, y_back_start + offset_top), first_name, fill=(0, 0, 0), font=name_font_bold, anchor="mt")
    last_name = f"{last_name_cap}"
    draw.text((cx_back, y_back_start + offset_top + 60), last_name, fill=(0, 0, 0), font=name_font_bold, anchor="mt")

    # Member Info
    info_y_start = y_back_start + offset_top
    # Top left: Member ID and Type
    draw.text((x_back_start + 50, info_y_start), f"{id}", fill=(0, 0, 0), font=info_font, anchor="lt")
    draw.text((x_back_start + 50, info_y_start + 60), f"{type}", fill=(0, 0, 0), font=info_font, anchor="lt")

    # Top right: Term and Expiry
    draw.text((x_back_start + bw - 50, info_y_start), f"{term}", fill=(0, 0, 0), font=info_font, anchor="rt")
    draw.text((x_back_start + bw - 50, info_y_start + 60), f"{expiry}", fill=(0, 0, 0), font=info_font, anchor="rt")
