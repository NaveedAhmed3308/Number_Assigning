# utils/database.py
import json
import os
import csv
from datetime import datetime
import re

# File paths
DATA_FOLDER = 'data'
UNASSIGNED_FILE = os.path.join(DATA_FOLDER, 'unassigned_numbers.json')
ASSIGNED_FILE = os.path.join(DATA_FOLDER, 'assigned_numbers.json')
CLIENTS_FILE = os.path.join(DATA_FOLDER, 'clients.json')

def ensure_data_folder():
    """Ensure data folder exists"""
    if not os.path.exists(DATA_FOLDER):
        os.makedirs(DATA_FOLDER)

def ensure_data_files():
    """Ensure all data files exist and are initialized properly"""
    ensure_data_folder()
    
    # Initialize unassigned numbers file if it doesn't exist
    if not os.path.exists(UNASSIGNED_FILE):
        write_unassigned_numbers([])
    
    # Initialize assigned numbers file if it doesn't exist
    if not os.path.exists(ASSIGNED_FILE):
        write_assigned_numbers([])
    
    # Initialize clients file if it doesn't exist
    if not os.path.exists(CLIENTS_FILE):
        with open(CLIENTS_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f, indent=2, ensure_ascii=False)

def read_unassigned_numbers():
    """Read unassigned numbers from JSON file"""
    ensure_data_folder()
    if os.path.exists(UNASSIGNED_FILE):
        try:
            with open(UNASSIGNED_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return []
    return []

def write_unassigned_numbers(data):
    """Write unassigned numbers to JSON file"""
    ensure_data_folder()
    with open(UNASSIGNED_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def read_assigned_numbers():
    """Read assigned numbers from JSON file"""
    ensure_data_folder()
    if os.path.exists(ASSIGNED_FILE):
        try:
            with open(ASSIGNED_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return []
    return []

def write_assigned_numbers(data):
    """Write assigned numbers to JSON file"""
    ensure_data_folder()
    with open(ASSIGNED_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def get_clients_list():
    """Get list of all clients with their number counts"""
    assigned_numbers = read_assigned_numbers()
    clients = {}
    
    for item in assigned_numbers:
        client_name = item['Client']
        if client_name not in clients:
            clients[client_name] = {'name': client_name, 'count': 0}
        clients[client_name]['count'] += 1
    
    return list(clients.values())

def get_client_numbers(client_name):
    """Get all numbers assigned to a specific client"""
    assigned_numbers = read_assigned_numbers()
    return [item for item in assigned_numbers if item['Client'] == client_name]

def get_range_summary():
    """Get summary of numbers by range"""
    unassigned_numbers = read_unassigned_numbers()
    assigned_numbers = read_assigned_numbers()
    all_numbers = unassigned_numbers + assigned_numbers
    
    range_summary = {}
    
    # Count totals
    for item in all_numbers:
        range_name = item['Project']
        if range_name not in range_summary:
            range_summary[range_name] = {'total': 0, 'assigned': 0, 'available': 0}
        range_summary[range_name]['total'] += 1
    
    # Count assigned
    for item in assigned_numbers:
        range_name = item['Project']
        range_summary[range_name]['assigned'] += 1
    
    # Calculate available
    for range_name in range_summary:
        range_summary[range_name]['available'] = (
            range_summary[range_name]['total'] - range_summary[range_name]['assigned']
        )
    
    return range_summary

def clean_phone_number(number):
    """
    Clean phone number by removing non-digit characters
    """
    if not number:
        return ""
    
    if isinstance(number, (int, float)):
        number = str(int(number))
    
    # Remove all non-digit characters
    cleaned = re.sub(r'\D', '', str(number))
    
    # Remove leading zeros if present
    cleaned = cleaned.lstrip('0')
    
    return cleaned

def detect_range_from_number(number):
    """
    Detect the range/project based on number prefixes for categorization
    Used during upload and assignment
    """
    if not number:
        return "unknown"
    
    # Convert to string and clean
    num_str = str(number).strip()
    
    # Range detection rules for upload/assignment
    if num_str.startswith('9230') or num_str.startswith('92301') or num_str.startswith('92302'):
        return "jazz_add"
    elif num_str.startswith('8801') or num_str.startswith('8802') or num_str.startswith('8803') or \
         num_str.startswith('8804') or num_str.startswith('8805') or num_str.startswith('8806') or \
         num_str.startswith('8807') or num_str.startswith('8808') or num_str.startswith('8809') or \
         num_str.startswith('88010') or num_str.startswith('88011') or num_str.startswith('88012') or \
         num_str.startswith('88013') or num_str.startswith('88014') or num_str.startswith('88015') or \
         num_str.startswith('88016') or num_str.startswith('88017') or num_str.startswith('88018'):
        return "robi_add"
    elif num_str.startswith('88019'):
        return "banglalink_add"
    elif num_str.startswith('9233'):
        return "ufone_add"
    elif num_str.startswith('9234'):
        return "telenor_comm"
    elif num_str.startswith('62'):
        return "xl_axiata_add"
    elif num_str.startswith('504'):
        return "tigo_add"
    elif num_str.startswith('63'):
        return "globe_add"
    elif num_str.startswith('996'):
        return "nurs_virt"
    else:
        return "unknown"

def process_local_number(number, project):
    """
    Process local number for display in summary - remove country/area code
    Used for display formatting in summary and reports
    """
    if not number:
        return ""
    
    # Convert to string and clean
    num_str = str(number).strip()
    
    # Remove common country/area codes
    country_codes = ['504', '880', '62', '63', '92', '996', '1']
    
    for code in country_codes:
        if num_str.startswith(code):
            # Simply remove the country code and return the rest
            return num_str[len(code):]
    
    # If no country code matches, return the original number
    return num_str

def allowed_file(filename):
    """Check if file extension is allowed"""
    allowed_extensions = {'csv', 'xlsx', 'xls', 'txt'}
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

def export_numbers_to_file(numbers, filename):
    """Export numbers to a text file"""
    ensure_data_folder()
    file_path = os.path.join(DATA_FOLDER, filename)
    
    with open(file_path, 'w', encoding='utf-8') as f:
        for number in numbers:
            f.write(f"{number}\n")
    
    return file_path

def import_numbers_from_file(file_path):
    """Import numbers from a text file"""
    numbers = []
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            number = line.strip()
            if number:
                numbers.append(number)
    
    return numbers

def get_client_summary():
    """Get summary of all clients and their numbers"""
    assigned_numbers = read_assigned_numbers()
    clients_summary = {}
    
    for item in assigned_numbers:
        client_name = item['Client']
        if client_name not in clients_summary:
            clients_summary[client_name] = {
                'total_numbers': 0,
                'ranges': {},
                'numbers': []
            }
        
        clients_summary[client_name]['total_numbers'] += 1
        clients_summary[client_name]['numbers'].append(item)
        
        # Count by range
        range_name = item['Project']
        if range_name not in clients_summary[client_name]['ranges']:
            clients_summary[client_name]['ranges'][range_name] = 0
        clients_summary[client_name]['ranges'][range_name] += 1
    
    return clients_summary

def get_available_numbers_by_range(range_name):
    """Get available numbers for a specific range"""
    unassigned_numbers = read_unassigned_numbers()
    return [item for item in unassigned_numbers if item['Project'] == range_name]

def assign_numbers_to_client(client_name, range_name, count):
    """Assign numbers from a range to a client"""
    unassigned_numbers = read_unassigned_numbers()
    assigned_numbers = read_assigned_numbers()
    
    # Find available numbers in the specified range
    available_numbers = [item for item in unassigned_numbers if item['Project'] == range_name]
    
    if len(available_numbers) < count:
        return False, f"Only {len(available_numbers)} numbers available in {range_name}"
    
    # Take the first 'count' numbers
    numbers_to_assign = available_numbers[:count]
    
    # Process assignment
    today_str = datetime.now().strftime('%Y-%m-%d')
    assigned_list = []
    
    for number_item in numbers_to_assign:
        raw_num = number_item['Number']
        local_num = process_local_number(raw_num, range_name)
        
        assigned_list.append({
            'Client': client_name,
            'Project': range_name,
            'Number': raw_num,
            'LocalNumber': local_num,
            'DateAdded': today_str,
            'Range': range_name
        })
    
    # Update databases
    updated_unassigned = [item for item in unassigned_numbers if item not in numbers_to_assign]
    updated_assigned = assigned_numbers + assigned_list
    
    write_unassigned_numbers(updated_unassigned)
    write_assigned_numbers(updated_assigned)
    
    return True, assigned_list

def remove_number_assignment(client_name, number):
    """Remove a number assignment from a client"""
    assigned_numbers = read_assigned_numbers()
    unassigned_numbers = read_unassigned_numbers()
    
    # Find the number to remove
    number_to_remove = None
    updated_assigned = []
    
    for item in assigned_numbers:
        if item['Client'] == client_name and item['Number'] == number:
            number_to_remove = item
        else:
            updated_assigned.append(item)
    
    if not number_to_remove:
        return False, "Number not found for this client"
    
    # Add back to unassigned
    unassigned_numbers.append({
        'Project': number_to_remove['Project'],
        'Number': number_to_remove['Number'],
        'DateAdded': datetime.now().strftime('%Y-%m-%d')
    })
    
    write_unassigned_numbers(unassigned_numbers)
    write_assigned_numbers(updated_assigned)
    
    return True, "Number removed successfully"

def get_system_stats():
    """Get overall system statistics"""
    unassigned_numbers = read_unassigned_numbers()
    assigned_numbers = read_assigned_numbers()
    clients = get_clients_list()
    range_summary = get_range_summary()
    
    return {
        'total_numbers': len(unassigned_numbers) + len(assigned_numbers),
        'unassigned_count': len(unassigned_numbers),
        'assigned_count': len(assigned_numbers),
        'clients_count': len(clients),
        'ranges_count': len(range_summary),
        'range_summary': range_summary,
        'clients': clients
    }