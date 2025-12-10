from flask import Flask, render_template, request, send_file, url_for, jsonify
import os
import base64
from io import BytesIO
from PIL import Image, ImageOps
from badge import new_sheet, add_member_to_sheet, colors, ROWS, COLS, update_color, get_colors, redraw_badge_on_sheet, bw, bh
import json

# Store badge data for editing
badge_data = []

app = Flask(__name__)

current_sheet = None
current_position = 0 # This will now be the row number (0-4)

def get_preview_image():
    if current_sheet:
        img_io = BytesIO()
        current_sheet.save(img_io, 'PNG')
        img_io.seek(0)
        return base64.b64encode(img_io.getvalue()).decode()
    return None

@app.route('/')
def index():
    # Reset state on page load for a clean start
    global current_sheet, current_position, badge_data
    current_sheet = None
    current_position = 0
    badge_data = []
    
    return render_template('index.html', 
                         position=current_position,
                         max_positions=ROWS,
                         membership_types=list(colors.keys()),
                         preview=None,
                         badge_data=json.dumps(badge_data),
                         cols=COLS,
                         rows=ROWS,
                         colors=get_colors())


@app.route('/colors', methods=['POST'])
def update_colors_route():
    global current_sheet
    color_data = request.get_json()
    for m_type, color in color_data.items():
        update_color(m_type, color)

    # Rebuild sheet from badge_data if it exists
    if badge_data:
        current_sheet = new_sheet()
        for i, badge in enumerate(badge_data):
            add_member_to_sheet(badge['first_name'], badge['last_name'], badge['membership_type'], badge['id'], badge['type'], badge['expiry'], badge['term'], current_sheet, i)

    preview = get_preview_image()
    return jsonify({'success': True, 'preview': preview})


@app.route('/sheet', methods=['POST'])
def sheet_handler():
    """Single route handler for all sheet actions."""
    global current_sheet, current_position, badge_data

    data = None
    if request.is_json:
        data = request.get_json()
    else:
        data = request.form.to_dict()

    action = data.get('action')

    if action == 'add':
        if current_sheet is None:
            current_sheet = new_sheet()
            current_position = 0
        
        if current_position >= ROWS:
            return jsonify({'success': False, 'error': 'Sheet is full. Please save the current sheet to start a new one.'})

        first_name = data.get('first_name', '').strip()
        last_name = data.get('last_name', '').strip()
        membership_type = data.get('membership_type', '')
        id_val = data.get('id', '')
        type_val = data.get('type', '')
        expiry = data.get('expiry', '')
        term = data.get('term', '')

        badge_data.append({
            'first_name': first_name,
            'last_name': last_name,
            'membership_type': membership_type,
            'id': id_val,
            'type': type_val,
            'expiry': expiry,
            'term': term,
            'position': current_position
        })

        add_member_to_sheet(first_name, last_name, membership_type, id_val, type_val, expiry, term, current_sheet, current_position)
        current_position += 1

        preview = get_preview_image()
        return jsonify({'success': True, 'badge_data': badge_data, 'position': current_position, 'preview': preview})

    if action == 'save':
        if not current_sheet or not badge_data:
            # Using render_template to show message on the same page
            return render_template('index.html', 
                         message="No badges to save!",
                         position=current_position,
                         max_positions=ROWS,
                         membership_types=list(colors.keys()),
                         preview=get_preview_image(),
                         badge_data=json.dumps(badge_data),
                         cols=COLS,
                         rows=ROWS,
                         colors=get_colors())

        # Create the PDF in memory
        DPI = 300
        PAGE_W_IN, PAGE_H_IN = 8.5, 11
        page_w_px, page_h_px = int(PAGE_W_IN * DPI), int(PAGE_H_IN * DPI)

        sheet_to_print = current_sheet.copy()
        sheet_w_px, sheet_h_px = sheet_to_print.size
        
        scale_ratio = 1.0
        if sheet_w_px > page_w_px: scale_ratio = min(scale_ratio, page_w_px / sheet_w_px)
        if sheet_h_px > page_h_px: scale_ratio = min(scale_ratio, page_h_px / sheet_h_px)

        if scale_ratio < 1.0:
            new_size = (int(sheet_w_px * scale_ratio), int(sheet_h_px * scale_ratio))
            sheet_to_print = sheet_to_print.resize(new_size, Image.Resampling.LANCZOS)
            sheet_w_px, sheet_h_px = sheet_to_print.size

        pdf_page = Image.new("RGB", (page_w_px, page_h_px), (255, 255, 255))
        paste_x, paste_y = (page_w_px - sheet_w_px) // 2, (page_h_px - sheet_h_px) // 2
        pdf_page.paste(sheet_to_print, (paste_x, paste_y))
        
        pdf_buffer = BytesIO()
        pdf_page.save(pdf_buffer, "PDF", resolution=DPI)
        pdf_buffer.seek(0)
        
        # Reset state AFTER generating PDF
        current_sheet = None
        current_position = 0
        badge_data = []

        pdf_download_name = f'sheet_{len(os.listdir(".")) + 1:03}.pdf'
        return send_file(pdf_buffer, mimetype='application/pdf', as_attachment=True, download_name=pdf_download_name)

    if action == 'delete':
        position = int(data.get('position'))
        if not (0 <= position < len(badge_data)):
            return jsonify({'success': False, 'error': 'Invalid position'})

        badge_data.pop(position)
        current_sheet = new_sheet()
        for i, badge in enumerate(badge_data):
            add_member_to_sheet(badge['first_name'], badge['last_name'], badge['membership_type'], badge['id'], badge['type'], badge['expiry'], badge['term'], current_sheet, i)
            badge['position'] = i
        current_position = len(badge_data)

        preview = get_preview_image()
        return jsonify({'success': True, 'preview': preview, 'badge_data': badge_data, 'position': current_position})

    if action == 'get':
        position = int(data.get('position'))
        if 0 <= position < len(badge_data):
            return jsonify({'success': True, 'badge': badge_data[position]})
        return jsonify({'success': False, 'error': 'Invalid position'})

    if action == 'update':
        position = int(data.get('position'))
        if not (0 <= position < len(badge_data)):
            return jsonify({'success': False, 'error': 'Invalid position'})
        
        badge_data[position].update({
            'first_name': data.get('first_name', '').strip(),
            'last_name': data.get('last_name', '').strip(),
            'membership_type': data.get('membership_type', ''),
            'id': data.get('id', ''),
            'type': data.get('type', ''),
            'expiry': data.get('expiry', ''),
            'term': data.get('term', '')
        })
        if current_sheet:
            redraw_badge_on_sheet(data.get('first_name'), data.get('last_name'), data.get('membership_type'), data.get('id'), data.get('type'), data.get('expiry'), data.get('term'), current_sheet, position)
        
        preview = get_preview_image()
        return jsonify({'success': True, 'preview': preview, 'badge_data': badge_data, 'position': current_position})

    if action == 'clear':
        current_sheet = None
        current_position = 0
        badge_data = []
        return jsonify({'success': True, 'preview': None, 'badge_data': [], 'position': 0})
    
    if action == 'bulk_preview':
        bulk_text = data.get('bulk_text', '').strip()
        if not bulk_text:
            return jsonify({'success': False, 'error': 'No input provided'})

        lines = [line.strip() for line in bulk_text.split('\n') if line.strip()]
        badges_to_add = []
        errors = []
        
        # Use a local value for position to not affect the main one
        temp_position = current_position 
        remaining_space = ROWS - temp_position
        
        for i, line in enumerate(lines, 1):
            if len(badges_to_add) >= remaining_space:
                errors.append(f"Sheet is full. Only {remaining_space} more badges can be added from this bulk import.")
                break

            parts = [p.strip() for p in line.split(',')]
            if len(parts) < 2:
                errors.append(f"Line {i}: Incomplete data")
                continue
            
            badges_to_add.append({
                'first_name': parts[0], 
                'last_name': parts[1], 
                'membership_type': parts[2] if len(parts) > 2 and parts[2] else 'member',
                'id': parts[3] if len(parts) > 3 else '', 
                'type': parts[4] if len(parts) > 4 else '', 
                'expiry': parts[5] if len(parts) > 5 else '', 
                'term': parts[6] if len(parts) > 6 else ''
            })

        if not badges_to_add and not errors:
            errors.append("No valid member data found to preview.")

        temp_sheet = new_sheet()
        if current_sheet: temp_sheet.paste(current_sheet)

        for i, badge in enumerate(badges_to_add):
            add_member_to_sheet(badge['first_name'], badge['last_name'], badge['membership_type'], badge.get('id', ''), badge.get('type', ''), badge.get('expiry', ''), badge.get('term', ''), temp_sheet, temp_position + i)
        
        temp_io = BytesIO()
        temp_sheet.save(temp_io, 'PNG')
        temp_io.seek(0)
        preview_b64 = base64.b64encode(temp_io.getvalue()).decode()

        return jsonify({'success': True, 'preview': preview_b64, 'badges_to_add': badges_to_add, 'count': len(badges_to_add), 'errors': errors})

    if action == 'bulk_add':
        badges_to_add = data.get('badges_to_add', [])
        if not badges_to_add:
            return jsonify({'success': False, 'error': 'No badges provided'})

        if current_sheet is None:
            current_sheet = new_sheet()
            current_position = 0
            
        added_count = 0
        for badge in badges_to_add:
            if current_position >= ROWS: break

            badge['position'] = current_position
            badge_data.append(badge)
            add_member_to_sheet(badge['first_name'], badge['last_name'], badge['membership_type'], badge.get('id', ''), badge.get('type', ''), badge.get('expiry', ''), badge.get('term', ''), current_sheet, current_position)
            current_position += 1
            added_count += 1
        
        preview = get_preview_image()
        return jsonify({'success': True, 'preview': preview, 'badge_data': badge_data, 'position': current_position, 'message': f'Successfully added {added_count} badge(s).'})

    return jsonify({'success': False, 'error': 'Unknown action'})

if __name__ == '__main__':
    app.run(debug=True)
