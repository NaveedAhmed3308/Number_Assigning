# routes/delete.py
from flask import Blueprint, render_template, request, jsonify, send_file
import pandas as pd
import os
import csv
from datetime import datetime
from utils.database import read_assigned_numbers, write_assigned_numbers, read_unassigned_numbers, write_unassigned_numbers, allowed_file, clean_phone_number
from flask import current_app

delete_bp = Blueprint('delete', __name__)

def get_deletion_log_file():
    return os.path.join(current_app.config['UPLOAD_FOLDER'], 'deletion_log.csv')

def ensure_deletion_log_file():
    file_path = get_deletion_log_file()
    if not os.path.exists(file_path):
        with open(file_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Number', 'DeletedFrom', 'DeletedAt'])
    return file_path

def log_deletion(number, client_name):
    file_path = ensure_deletion_log_file()
    try:
        with open(file_path, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                number,
                client_name,
                datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            ])
        return True
    except Exception as e:
        print(f"Error logging deletion: {e}")
        return False

@delete_bp.route('/delete-numbers', methods=['GET', 'POST'])
def delete_numbers():
    if request.method == 'POST':
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': 'No file selected'})
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'message': 'No file selected'})
        
        if file and allowed_file(file.filename):
            try:
                file_extension = file.filename.lower().split('.')[-1]
                
                if file_extension in ['xlsx', 'xls']:
                    df = pd.read_excel(file)
                elif file_extension == 'csv':
                    df = pd.read_csv(file)
                else:
                    content = file.read().decode('utf-8')
                    numbers = [line.strip() for line in content.split('\n') if line.strip()]
                    df = pd.DataFrame({'Number': numbers})
                
                column_mapping = {}
                for col in df.columns:
                    col_lower = str(col).lower()
                    if 'number' in col_lower or 'phone' in col_lower or 'num' in col_lower:
                        column_mapping['Number'] = col
                
                if 'Number' not in column_mapping and len(df.columns) > 0:
                    column_mapping['Number'] = df.columns[0]
                
                if 'Number' not in column_mapping:
                    return jsonify({
                        'success': False, 
                        'message': f'Could not find Number column. Available columns: {df.columns.tolist()}'
                    })
                
                numbers_to_delete = []
                for index, row in df.iterrows():
                    try:
                        if isinstance(column_mapping['Number'], str) and column_mapping['Number'] in df.columns:
                            number_value = row[column_mapping['Number']]
                        else:
                            number_value = column_mapping['Number']
                        
                        if pd.isna(number_value) or str(number_value).strip() == '':
                            continue
                            
                        clean_number = clean_phone_number(number_value)
                        if clean_number:
                            numbers_to_delete.append(clean_number)
                            
                    except Exception as e:
                        continue
                
                if not numbers_to_delete:
                    return jsonify({'success': False, 'message': 'No valid numbers found in the file'})
                
                deletion_results = []
                total_deleted = 0
                
                assigned_numbers = read_assigned_numbers()
                updated_assigned = []
                
                for item in assigned_numbers:
                    if item['Number'] in numbers_to_delete:
                        log_deletion(item['Number'], item['Client'])
                        deletion_results.append({
                            'client': item['Client'],
                            'number': item['Number']
                        })
                        total_deleted += 1
                    else:
                        updated_assigned.append(item)
                
                unassigned_numbers = read_unassigned_numbers()
                updated_unassigned = [item for item in unassigned_numbers if item['Number'] not in numbers_to_delete]
                unassigned_deleted = len(unassigned_numbers) - len(updated_unassigned)
                
                write_assigned_numbers(updated_assigned)
                write_unassigned_numbers(updated_unassigned)
                
                deletion_report_filename = f"deletion_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                deletion_report_path = os.path.join(current_app.config['EXPORT_FOLDER'], deletion_report_filename)
                
                deletion_log = []
                with open(get_deletion_log_file(), 'r', newline='', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        if row['Number'] in numbers_to_delete:
                            deletion_log.append(row)
                
                with open(deletion_report_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(['Number', 'DeletedFrom', 'DeletedAt'])
                    for log_entry in deletion_log:
                        writer.writerow([log_entry['Number'], log_entry['DeletedFrom'], log_entry['DeletedAt']])
                
                return jsonify({
                    'success': True,
                    'message': f'Successfully processed deletion. Removed {total_deleted} numbers from clients and {unassigned_deleted} from unassigned.',
                    'details': {
                        'total_numbers_processed': len(numbers_to_delete),
                        'deleted_from_clients': total_deleted,
                        'deleted_from_unassigned': unassigned_deleted,
                        'clients_affected': len(deletion_results),
                        'deletion_report': deletion_report_filename
                    },
                    'clients_affected': deletion_results
                })
                
            except Exception as e:
                return jsonify({
                    'success': False, 
                    'message': f'Error processing file: {str(e)}'
                })
        
        return jsonify({'success': False, 'message': 'Please upload a CSV or Excel file'})
    
    return render_template('delete_numbers.html')

@delete_bp.route('/api/delete-single-number', methods=['POST'])
def delete_single_number():
    try:
        number = request.json.get('number', '').strip()
        
        if not number:
            return jsonify({'success': False, 'message': 'Number is required'})
        
        clean_number = clean_phone_number(number)
        if not clean_number:
            return jsonify({'success': False, 'message': 'Invalid number format'})
        
        deletion_results = []
        total_deleted = 0
        
        assigned_numbers = read_assigned_numbers()
        updated_assigned = []
        
        for item in assigned_numbers:
            if item['Number'] == clean_number:
                log_deletion(item['Number'], item['Client'])
                deletion_results.append({
                    'client': item['Client'],
                    'number': item['Number']
                })
                total_deleted += 1
            else:
                updated_assigned.append(item)
        
        unassigned_numbers = read_unassigned_numbers()
        updated_unassigned = [item for item in unassigned_numbers if item['Number'] != clean_number]
        unassigned_deleted = len(unassigned_numbers) - len(updated_unassigned)
        
        write_assigned_numbers(updated_assigned)
        write_unassigned_numbers(updated_unassigned)
        
        return jsonify({
            'success': True,
            'message': f'Number {clean_number} deleted successfully',
            'deleted_from_clients': total_deleted,
            'deleted_from_unassigned': unassigned_deleted,
            'clients_affected': deletion_results
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error deleting number: {str(e)}'})

@delete_bp.route('/download-deletion-report/<filename>')
def download_deletion_report(filename):
    try:
        file_path = os.path.join(current_app.config['EXPORT_FOLDER'], filename)
        return send_file(file_path, as_attachment=True, download_name=filename)
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error downloading report: {str(e)}'})