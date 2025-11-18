# routes/clients.py
from flask import Blueprint, render_template, request, jsonify, send_file
from utils.database import get_clients_list, get_client_numbers, read_assigned_numbers, write_assigned_numbers, read_unassigned_numbers, write_unassigned_numbers
import csv
import os
import pandas as pd
from datetime import datetime, timedelta
from flask import current_app

clients_bp = Blueprint('clients', __name__)

@clients_bp.route('/clients')
def clients():
    clients_data = {}
    clients_list = get_clients_list()
    
    for client in clients_list:
        client_name = client['name']
        client_numbers = get_client_numbers(client_name)
        clients_data[client_name] = client_numbers
    
    return render_template('clients.html', clients_data=clients_data)

@clients_bp.route('/add-client', methods=['POST'])
def add_client():
    client_name = request.form.get('clientName', '').strip()
    
    if not client_name:
        return jsonify({'success': False, 'message': 'Client name is required'})
    
    existing_clients = get_clients_list()
    if any(client['name'] == client_name for client in existing_clients):
        return jsonify({'success': False, 'message': 'Client already exists'})
    
    return jsonify({'success': True, 'message': f'Client "{client_name}" is ready for number assignments'})

@clients_bp.route('/delete-client', methods=['POST'])
def delete_client():
    client_name = request.json.get('clientName', '').strip()
    
    if not client_name:
        return jsonify({'success': False, 'message': 'Client name is required'})
    
    try:
        assigned_numbers = read_assigned_numbers()
        client_numbers = [item for item in assigned_numbers if item['Client'] == client_name]
        updated_assigned = [item for item in assigned_numbers if item['Client'] != client_name]
        
        if client_numbers:
            unassigned_numbers = read_unassigned_numbers()
            
            for number in client_numbers:
                unassigned_numbers.append({
                    'Project': number['Project'],
                    'Number': number['Number'],
                    'DateAdded': datetime.now().strftime('%Y-%m-%d')
                })
            
            write_unassigned_numbers(unassigned_numbers)
        
        write_assigned_numbers(updated_assigned)
        
        return jsonify({'success': True, 'message': f'Client "{client_name}" deleted successfully'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error deleting client: {str(e)}'})

@clients_bp.route('/remove-number-from-client', methods=['POST'])
def remove_number_from_client():
    client_name = request.json.get('clientName', '').strip()
    number = request.json.get('number', '').strip()
    
    if not client_name or not number:
        return jsonify({'success': False, 'message': 'Client name and number are required'})
    
    try:
        assigned_numbers = read_assigned_numbers()
        
        number_to_remove = None
        updated_assigned = []
        
        for item in assigned_numbers:
            if item['Client'] == client_name and item['Number'] == number:
                number_to_remove = item
            else:
                updated_assigned.append(item)
        
        if not number_to_remove:
            return jsonify({'success': False, 'message': 'Number not found for this client'})
        
        unassigned_numbers = read_unassigned_numbers()
        unassigned_numbers.append({
            'Project': number_to_remove['Project'],
            'Number': number_to_remove['Number'],
            'DateAdded': datetime.now().strftime('%Y-%m-%d')
        })
        
        write_unassigned_numbers(unassigned_numbers)
        write_assigned_numbers(updated_assigned)
        
        return jsonify({'success': True, 'message': f'Number removed from client "{client_name}"'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error removing number: {str(e)}'})

@clients_bp.route('/export-client/<client_name>')
def export_client(client_name):
    try:
        client_numbers = get_client_numbers(client_name)
        
        if not client_numbers:
            return jsonify({'success': False, 'message': 'No numbers found for this client'})
        
        # Create CSV file
        export_filename = f"{client_name}_numbers_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        export_path = os.path.join(current_app.config['EXPORT_FOLDER'], export_filename)
        
        with open(export_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Client', 'Number', 'Local Number', 'Range', 'Date Added'])
            for number in client_numbers:
                writer.writerow([
                    number['Client'],
                    number['Number'],
                    number['LocalNumber'],
                    number['Range'],
                    number['DateAdded']
                ])
        
        return send_file(export_path, as_attachment=True, download_name=export_filename)
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error exporting client data: {str(e)}'})

@clients_bp.route('/api/clients')
def api_clients():
    clients_list = get_clients_list()
    client_names = [client['name'] for client in clients_list]
    return jsonify(client_names)

@clients_bp.route('/client-daily-report/<client_name>')
def client_daily_report(client_name):
    """Generate daily work report for a specific client in grid format"""
    try:
        # Get client numbers
        client_numbers = get_client_numbers(client_name)
        
        if not client_numbers:
            return jsonify({'success': False, 'message': 'No numbers found for this client'})
        
        # Check for transaction data files
        transaction_files = []
        data_dir = current_app.config['UPLOAD_FOLDER']
        
        for file in os.listdir(data_dir):
            if file.startswith('transaction_data_') and file.endswith('.csv'):
                transaction_files.append(file)
        
        # Process all transaction files to find client transactions
        client_transactions = []
        client_numbers_set = {item['Number'] for item in client_numbers}
        
        for transaction_file in transaction_files:
            file_path = os.path.join(data_dir, transaction_file)
            try:
                df = pd.read_csv(file_path)
                
                # Auto-detect columns
                column_mapping = {}
                for col in df.columns:
                    col_lower = str(col).lower()
                    if 'number' in col_lower or 'phone' in col_lower:
                        column_mapping['Number'] = col
                    elif 'amount' in col_lower or 'value' in col_lower or 'price' in col_lower:
                        column_mapping['Amount'] = col
                    elif 'date' in col_lower or 'time' in col_lower:
                        column_mapping['Date'] = col
                    elif 'app' in col_lower or 'application' in col_lower or 'service' in col_lower:
                        column_mapping['App'] = col
                
                if 'Number' not in column_mapping or 'Amount' not in column_mapping or 'Date' not in column_mapping:
                    continue
                
                # Find transactions for this client
                for index, row in df.iterrows():
                    try:
                        from utils.database import clean_phone_number
                        number = clean_phone_number(row[column_mapping['Number']])
                        
                        if number in client_numbers_set:
                            amount = float(row[column_mapping['Amount']])
                            date = pd.to_datetime(row[column_mapping['Date']]).date()
                            
                            app_value = ''
                            if 'App' in column_mapping:
                                app_value = str(row[column_mapping['App']]) if not pd.isna(row[column_mapping['App']]) else ''
                            
                            client_transactions.append({
                                'Client': client_name,
                                'Number': number,
                                'Amount': amount,
                                'Date': date,
                                'App': app_value,
                                'TransactionFile': transaction_file
                            })
                    except Exception as e:
                        continue
                        
            except Exception as e:
                continue
        
        if not client_transactions:
            return jsonify({'success': False, 'message': 'No transaction data found for this client'})
        
        # Create daily transaction counts
        df_transactions = pd.DataFrame(client_transactions)
        
        # Get date range (last 30 days or transaction date range)
        if not df_transactions.empty:
            min_date = df_transactions['Date'].min()
            max_date = df_transactions['Date'].max()
            
            # Create date range from min_date to max_date
            date_range = pd.date_range(start=min_date, end=max_date)
            
            # Count transactions per day
            daily_counts = df_transactions.groupby('Date').size().reindex(date_range, fill_value=0)
            
            # Calculate total
            total_transactions = len(client_transactions)
        else:
            daily_counts = pd.Series()
            total_transactions = 0
        
        # Generate report file
        report_filename = f"{client_name}_daily_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        report_path = os.path.join(current_app.config['EXPORT_FOLDER'], report_filename)
        
        # Write grid format report
        with open(report_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Header
            writer.writerow([f'Daily Work Report - {client_name}'])
            writer.writerow([f'Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'])
            writer.writerow([f'Total transactions: {total_transactions}'])
            if not df_transactions.empty:
                writer.writerow([f'Date range: {min_date} to {max_date}'])
            writer.writerow([])
            
            # Grid Header
            headers = ['Client']
            if not daily_counts.empty:
                for date in daily_counts.index:
                    headers.append(date.strftime('%Y-%m-%d'))
            headers.append('Total')
            
            writer.writerow(headers)
            
            # Data row
            row_data = [client_name]
            if not daily_counts.empty:
                for date in daily_counts.index:
                    row_data.append(daily_counts[date])
            row_data.append(total_transactions)
            
            writer.writerow(row_data)
        
        return send_file(report_path, as_attachment=True, download_name=report_filename)
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error generating daily report: {str(e)}'})


@clients_bp.route('/all-clients-daily-report')
def all_clients_daily_report():
    """Generate daily work report for ALL clients in grid format"""
    try:
        # Get all clients
        clients_list = get_clients_list()
        
        if not clients_list:
            return jsonify({'success': False, 'message': 'No clients found'})
        
        # Check for transaction data files
        transaction_files = []
        data_dir = current_app.config['UPLOAD_FOLDER']
        
        for file in os.listdir(data_dir):
            if file.startswith('transaction_data_') and file.endswith('.csv'):
                transaction_files.append(file)
        
        if not transaction_files:
            return jsonify({'success': False, 'message': 'No transaction data files found'})
        
        # Get all dates from all transaction files to determine date range
        all_dates = set()
        for transaction_file in transaction_files:
            file_path = os.path.join(data_dir, transaction_file)
            try:
                df = pd.read_csv(file_path)
                
                # Auto-detect date column
                date_column = None
                for col in df.columns:
                    if 'date' in str(col).lower() or 'time' in str(col).lower():
                        date_column = col
                        break
                
                if date_column:
                    df[date_column] = pd.to_datetime(df[date_column], errors='coerce')
                    valid_dates = df[date_column].dropna().dt.date
                    all_dates.update(valid_dates)
                    
            except Exception as e:
                continue
        
        if not all_dates:
            return jsonify({'success': False, 'message': 'No valid dates found in transaction files'})
        
        # Create date range
        min_date = min(all_dates)
        max_date = max(all_dates)
        date_range = pd.date_range(start=min_date, end=max_date)
        
        # Process each client
        client_daily_data = {}
        
        for client in clients_list:
            client_name = client['name']
            client_numbers = get_client_numbers(client_name)
            
            if not client_numbers:
                client_daily_data[client_name] = {date: 0 for date in date_range}
                continue
            
            client_numbers_set = {item['Number'] for item in client_numbers}
            client_transactions = []
            
            for transaction_file in transaction_files:
                file_path = os.path.join(data_dir, transaction_file)
                try:
                    df = pd.read_csv(file_path)
                    
                    # Auto-detect columns
                    column_mapping = {}
                    for col in df.columns:
                        col_lower = str(col).lower()
                        if 'number' in col_lower or 'phone' in col_lower:
                            column_mapping['Number'] = col
                        elif 'date' in col_lower or 'time' in col_lower:
                            column_mapping['Date'] = col
                    
                    if 'Number' not in column_mapping or 'Date' not in column_mapping:
                        continue
                    
                    # Find transactions for this client
                    for index, row in df.iterrows():
                        try:
                            from utils.database import clean_phone_number
                            number = clean_phone_number(row[column_mapping['Number']])
                            
                            if number in client_numbers_set:
                                date = pd.to_datetime(row[column_mapping['Date']]).date()
                                client_transactions.append(date)
                        except Exception as e:
                            continue
                            
                except Exception as e:
                    continue
            
            # Count transactions per day
            if client_transactions:
                transaction_series = pd.Series(client_transactions)
                daily_counts = transaction_series.value_counts().reindex(date_range.date, fill_value=0)
            else:
                daily_counts = pd.Series(0, index=date_range.date)
            
            client_daily_data[client_name] = daily_counts
        
        # Generate report file
        report_filename = f"all_clients_daily_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        report_path = os.path.join(current_app.config['EXPORT_FOLDER'], report_filename)
        
        # Write grid format report for all clients
        with open(report_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Header
            writer.writerow(['All Clients Daily Work Report'])
            writer.writerow([f'Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'])
            writer.writerow([f'Date range: {min_date} to {max_date}'])
            writer.writerow([f'Total clients: {len(clients_list)}'])
            writer.writerow([])
            
            # Grid Header
            headers = ['Client']
            for date in date_range:
                headers.append(date.strftime('%Y-%m-%d'))
            headers.append('Total')
            
            writer.writerow(headers)
            
            # Data rows for each client
            for client_name, daily_counts in client_daily_data.items():
                row_data = [client_name]
                total = 0
                
                for date in date_range:
                    count = daily_counts.get(date.date(), 0)
                    row_data.append(count)
                    total += count
                
                row_data.append(total)
                writer.writerow(row_data)
        
        return send_file(report_path, as_attachment=True, download_name=report_filename)
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error generating all clients report: {str(e)}'})


@clients_bp.route('/api/client-transaction-summary/<client_name>')
def client_transaction_summary(client_name):
    """Get transaction summary for a client (for display)"""
    try:
        # Get client numbers
        client_numbers = get_client_numbers(client_name)
        
        if not client_numbers:
            return jsonify({'success': False, 'message': 'No numbers found for this client'})
        
        # Check for transaction data files
        transaction_files = []
        data_dir = current_app.config['UPLOAD_FOLDER']
        
        for file in os.listdir(data_dir):
            if file.startswith('transaction_data_') and file.endswith('.csv'):
                transaction_files.append(file)
        
        # Process transactions
        client_transactions = []
        client_numbers_set = {item['Number'] for item in client_numbers}
        total_amount = 0
        transaction_count = 0
        
        for transaction_file in transaction_files:
            file_path = os.path.join(data_dir, transaction_file)
            try:
                df = pd.read_csv(file_path)
                
                # Auto-detect columns
                column_mapping = {}
                for col in df.columns:
                    col_lower = str(col).lower()
                    if 'number' in col_lower or 'phone' in col_lower:
                        column_mapping['Number'] = col
                    elif 'amount' in col_lower or 'value' in col_lower or 'price' in col_lower:
                        column_mapping['Amount'] = col
                    elif 'date' in col_lower or 'time' in col_lower:
                        column_mapping['Date'] = col
                
                if 'Number' not in column_mapping or 'Amount' not in column_mapping:
                    continue
                
                # Find transactions for this client
                for index, row in df.iterrows():
                    try:
                        from utils.database import clean_phone_number
                        number = clean_phone_number(row[column_mapping['Number']])
                        
                        if number in client_numbers_set:
                            amount = float(row[column_mapping['Amount']])
                            total_amount += amount
                            transaction_count += 1
                            
                            client_transactions.append({
                                'number': number,
                                'amount': amount,
                                'date': str(pd.to_datetime(row[column_mapping['Date']]).date()),
                                'source_file': transaction_file
                            })
                    except Exception as e:
                        continue
                        
            except Exception as e:
                continue
        
        # Get date range
        dates = [t['date'] for t in client_transactions]
        date_range = f"{min(dates) if dates else 'N/A'} to {max(dates) if dates else 'N/A'}"
        
        return jsonify({
            'success': True,
            'client_name': client_name,
            'summary': {
                'total_amount': round(total_amount, 2),
                'transaction_count': transaction_count,
                'unique_numbers': len(set(t['number'] for t in client_transactions)),
                'date_range': date_range,
                'data_files_processed': len(transaction_files)
            },
            'recent_transactions': client_transactions[:10]  # Last 10 transactions
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error getting transaction summary: {str(e)}'})