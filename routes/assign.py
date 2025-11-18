# routes/assign.py
from flask import Blueprint, render_template, request, jsonify
from utils.database import read_unassigned_numbers, read_assigned_numbers, write_unassigned_numbers, write_assigned_numbers, process_local_number, get_range_summary
from datetime import datetime
import os
from flask import current_app

assign_bp = Blueprint('assign', __name__)

@assign_bp.route('/assign', methods=['GET', 'POST'])
def assign_numbers():
    if request.method == 'POST':
        client = request.form.get('client', '').strip()
        range_name = request.form.get('range', '').strip()
        count = request.form.get('count', '').strip()
        
        if not client or not range_name or not count:
            return jsonify({'success': False, 'message': 'Please fill all fields'})
        
        try:
            count = int(count)
            if count <= 0:
                return jsonify({'success': False, 'message': 'Count must be positive'})
        except ValueError:
            return jsonify({'success': False, 'message': 'Invalid count value'})
        
        unassigned_numbers = read_unassigned_numbers()
        
        # Find matching available numbers
        matches = []
        for item in unassigned_numbers:
            if item['Project'].lower() == range_name.lower():
                matches.append(item)
        
        if not matches:
            return jsonify({
                'success': False, 
                'message': f'No available numbers found for range "{range_name}"'
            })
        
        # Check if we have enough numbers
        available_count = len(matches)
        actual_count = min(count, available_count)
        
        # If not enough numbers, we'll assign what's available
        partial_assignment = actual_count < count
        
        today_str = datetime.now().strftime('%Y-%m-%d')
        assigned_numbers_list = []
        
        # Process only the available numbers (up to requested count)
        for i in range(actual_count):
            match = matches[i]
            raw_num = match['Number']
            local_num = process_local_number(raw_num, match['Project'])
            assigned_numbers_list.append({
                'Client': client,
                'Project': match['Project'],
                'Number': raw_num,
                'LocalNumber': local_num,
                'DateAdded': today_str,
                'Range': match['Project']
            })
        
        # Remove from unassigned and add to assigned
        updated_unassigned = [item for item in unassigned_numbers if item not in matches[:actual_count]]
        
        existing_assigned = read_assigned_numbers()
        updated_assigned = existing_assigned + assigned_numbers_list
        
        write_unassigned_numbers(updated_unassigned)
        write_assigned_numbers(updated_assigned)
        
        local_numbers_only = [item['LocalNumber'] for item in assigned_numbers_list]
        export_filename = f"{client}_{range_name}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.txt"
        export_path = os.path.join(current_app.config['EXPORT_FOLDER'], export_filename)
        
        with open(export_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(local_numbers_only))
        
        response_data = {
            'success': True,
            'message': f'Assigned {actual_count} numbers to {client}',
            'assigned_count': actual_count,
            'local_numbers': local_numbers_only,
            'export_file': export_filename,
            'client': client,
            'range': range_name
        }
        
        # Add partial assignment info if applicable
        if partial_assignment:
            response_data['partial_assignment'] = True
            response_data['requested_count'] = count
            response_data['available_count'] = available_count
            response_data['message'] = f'Assigned {actual_count} numbers to {client} (only {available_count} available out of requested {count})'
        else:
            response_data['partial_assignment'] = False
        
        return jsonify(response_data)
    
    unassigned_numbers = read_unassigned_numbers()
    ranges = list(set([item['Project'] for item in unassigned_numbers]))
    
    # Get range summary for available counts
    range_summary = get_range_summary()
    
    return render_template('assign.html', ranges=ranges, range_summary=range_summary)

@assign_bp.route('/manual-entry', methods=['POST'])
def manual_entry():
    project = request.form.get('project', '').strip()
    numbers_text = request.form.get('numbers', '').strip()
    
    if not project or not numbers_text:
        return jsonify({'success': False, 'message': 'Please provide both project and numbers'})
    
    numbers = [num.strip() for num in numbers_text.replace(',', '\n').split('\n') if num.strip()]
    
    if not numbers:
        return jsonify({'success': False, 'message': 'No valid numbers found'})
    
    from utils.database import read_unassigned_numbers, write_unassigned_numbers, clean_phone_number, detect_range_from_number, read_assigned_numbers
    
    existing_numbers = read_unassigned_numbers()
    
    added_count = 0
    today_str = datetime.now().strftime('%Y-%m-%d')
    
    for number in numbers:
        clean_number = clean_phone_number(number)
        if not clean_number:
            continue
            
        unassigned_exists = any(item['Number'] == clean_number for item in existing_numbers)
        assigned_exists = any(item['Number'] == clean_number for item in read_assigned_numbers())
        
        if not unassigned_exists and not assigned_exists:
            final_project = project
            if project.lower() in ['auto', 'detect', '']:
                final_project = detect_range_from_number(clean_number)
            
            existing_numbers.append({
                'Project': final_project,
                'Number': clean_number,
                'DateAdded': today_str
            })
            added_count += 1
    
    write_unassigned_numbers(existing_numbers)
    
    return jsonify({
        'success': True,
        'message': f'Added {added_count} numbers to database',
        'added_count': added_count
    })

@assign_bp.route('/api/range-availability')
def range_availability():
    """API endpoint to get available counts for each range"""
    range_summary = get_range_summary()
    
    # Format the data for the frontend
    availability_data = {}
    for range_name, info in range_summary.items():
        availability_data[range_name] = {
            'available': info['available'],
            'total': info['total'],
            'assigned': info['assigned']
        }
    
    return jsonify(availability_data)