# routes/reports.py
from flask import Blueprint, render_template, request, jsonify, send_file
import pandas as pd
import os
from datetime import datetime
from utils.database import read_assigned_numbers, allowed_file, clean_phone_number
from flask import current_app

reports_bp = Blueprint('reports', __name__)

@reports_bp.route('/reports')
def reports():
    """Display the reports page"""
    return render_template('reports.html')

@reports_bp.route('/upload-report-data', methods=['POST'])
def upload_report_data():
    """Upload transaction data for report generation"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file selected'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'})
    
    if file and allowed_file(file.filename):
        try:
            # Read the uploaded file
            if file.filename.lower().endswith(('.xlsx', '.xls')):
                df = pd.read_excel(file)
            elif file.filename.lower().endswith('.csv'):
                df = pd.read_csv(file)
            else:
                return jsonify({'success': False, 'message': 'Unsupported file format'})
            
            print(f"Uploaded file columns: {df.columns.tolist()}")
            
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
            
            # Validate required columns
            if 'Number' not in column_mapping:
                return jsonify({
                    'success': False, 
                    'message': f'Number column not found. Available columns: {df.columns.tolist()}'
                })
            if 'Amount' not in column_mapping:
                return jsonify({
                    'success': False, 
                    'message': f'Amount column not found. Available columns: {df.columns.tolist()}'
                })
            if 'Date' not in column_mapping:
                return jsonify({
                    'success': False, 
                    'message': f'Date column not found. Available columns: {df.columns.tolist()}'
                })
            
            # Clean and validate data
            valid_transactions = 0
            skipped_count = 0
            
            for index, row in df.iterrows():
                try:
                    number = clean_phone_number(row[column_mapping['Number']])
                    amount = row[column_mapping['Amount']]
                    date = row[column_mapping['Date']]
                    
                    if pd.isna(number) or pd.isna(amount) or pd.isna(date):
                        skipped_count += 1
                        continue
                    
                    # Try to convert amount to numeric
                    try:
                        amount = float(amount)
                    except (ValueError, TypeError):
                        skipped_count += 1
                        continue
                    
                    valid_transactions += 1
                    
                except Exception as e:
                    skipped_count += 1
                    continue
            
            # Save the uploaded file for report generation
            filename = f"transaction_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            df.to_csv(file_path, index=False)
            
            return jsonify({
                'success': True,
                'message': 'File uploaded successfully',
                'filename': filename,
                'transactions_count': valid_transactions,
                'skipped_count': skipped_count,
                'column_mapping': column_mapping
            })
            
        except Exception as e:
            import traceback
            error_details = traceback.format_exc()
            print(f"Error processing file: {error_details}")
            return jsonify({
                'success': False, 
                'message': f'Error processing file: {str(e)}. Please check the file format.'
            })
    
    return jsonify({'success': False, 'message': 'Please upload a CSV or Excel file'})

@reports_bp.route('/generate-report', methods=['POST'])
def generate_report():
    """Generate client report from uploaded transaction data"""
    try:
        filename = request.json.get('filename', '')
        file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        
        if not os.path.exists(file_path):
            return jsonify({'success': False, 'message': 'Transaction file not found'})
        
        # Read transaction data
        df = pd.read_csv(file_path)
        print(f"Generating report from file: {filename}")
        print(f"Data shape: {df.shape}")
        
        # Auto-detect columns (same as upload)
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
        
        print(f"Detected columns: {column_mapping}")
        
        # Get client assignments
        assigned_numbers = read_assigned_numbers()
        client_mapping = {item['Number']: item['Client'] for item in assigned_numbers}
        print(f"Client mapping count: {len(client_mapping)}")
        
        # Process transactions
        transactions = []
        matched_transactions = 0
        unmatched_transactions = 0
        
        for index, row in df.iterrows():
            try:
                number = clean_phone_number(row[column_mapping['Number']])
                amount = float(row[column_mapping['Amount']])
                
                # Handle date parsing
                date_str = str(row[column_mapping['Date']])
                try:
                    date = pd.to_datetime(date_str).date()
                except:
                    # Try different date formats
                    try:
                        date = pd.to_datetime(date_str, format='%Y-%m-%d').date()
                    except:
                        try:
                            date = pd.to_datetime(date_str, format='%m/%d/%Y').date()
                        except:
                            print(f"Could not parse date: {date_str}")
                            continue
                
                if pd.isna(number) or pd.isna(amount) or pd.isna(date):
                    continue
                
                client = client_mapping.get(number, 'Numbers WithoutClient')
                
                app_value = ''
                if 'App' in column_mapping:
                    app_value = str(row[column_mapping['App']]) if not pd.isna(row[column_mapping['App']]) else ''
                
                transactions.append({
                    'Client': client,
                    'Number': number,
                    'Amount': amount,
                    'Date': date,
                    'App': app_value
                })
                
                if client != 'Numbers WithoutClient':
                    matched_transactions += 1
                else:
                    unmatched_transactions += 1
                    
            except Exception as e:
                print(f"Error processing transaction row {index}: {e}")
                continue
        
        print(f"Total valid transactions: {len(transactions)}")
        
        if not transactions:
            return jsonify({'success': False, 'message': 'No valid transactions found after processing'})
        
        # Create DataFrame from transactions
        df_transactions = pd.DataFrame(transactions)
        
        # Create pivot table - client vs date with amount totals
        try:
            pivot_table = pd.pivot_table(
                df_transactions,
                values='Amount',
                index='Client',
                columns='Date',
                aggfunc='sum',
                fill_value=0,
                margins=True,
                margins_name='Total'
            )
            
            # Ensure pivot table is created properly
            if pivot_table.empty:
                return jsonify({'success': False, 'message': 'Could not generate pivot table from data'})
                
        except Exception as e:
            print(f"Error creating pivot table: {e}")
            return jsonify({'success': False, 'message': f'Error creating report: {str(e)}'})
        
        # Generate report file
        report_filename = f"client_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        report_path = os.path.join(current_app.config['EXPORT_FOLDER'], report_filename)
        
        # Save the pivot table to CSV
        pivot_table.to_csv(report_path)
        print(f"Report saved to: {report_path}")
        
        # Prepare data for frontend display
        headers = ['Client'] + [str(col) for col in pivot_table.columns]
        rows = []
        
        # Add data rows
        for index, row_data in pivot_table.iterrows():
            row_values = [index] + [round(float(val), 2) for val in row_data.values]
            rows.append(row_values)
        
        # Add an empty row for spacing
        rows.append([])
        
        # Add summary information
        summary_info = [
            f"Report generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Total transactions processed: {len(transactions)}",
            f"Matched with clients: {matched_transactions}",
            f"Unmatched numbers: {unmatched_transactions}",
            f"Total clients in report: {len(pivot_table.index) - 1}",
            f"Date range in report: {len(pivot_table.columns) - 1} days"
        ]
        
        return jsonify({
            'success': True,
            'message': 'Report generated successfully',
            'data': {
                'total_clients': len(pivot_table.index) - 1,
                'total_dates': len(pivot_table.columns) - 1,
                'total_transactions': len(transactions),
                'matched_transactions': matched_transactions,
                'unmatched_transactions': unmatched_transactions,
                'headers': headers,
                'rows': rows,
                'summary_info': summary_info,
                'report_file': report_filename
            }
        })
        
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"Error generating report: {error_details}")
        return jsonify({'success': False, 'message': f'Error generating report: {str(e)}'})

@reports_bp.route('/download-report/<filename>')
def download_report(filename):
    """Download generated report file"""
    try:
        file_path = os.path.join(current_app.config['EXPORT_FOLDER'], filename)
        if not os.path.exists(file_path):
            return jsonify({'success': False, 'message': 'Report file not found'})
        
        return send_file(file_path, as_attachment=True, download_name=filename)
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error downloading report: {str(e)}'})

@reports_bp.route('/api/debug-clients')
def debug_clients():
    """Debug endpoint to check client data"""
    assigned_numbers = read_assigned_numbers()
    
    clients = {}
    for item in assigned_numbers:
        client = item['Client']
        if client not in clients:
            clients[client] = {'count': 0, 'numbers': []}
        clients[client]['count'] += 1
        clients[client]['numbers'].append(item['Number'])
    
    return jsonify({
        'total_clients': len(clients),
        'total_numbers': len(assigned_numbers),
        'clients': clients
    })

@reports_bp.route('/api/sample-transaction-data')
def sample_transaction_data():
    """Generate sample transaction data for testing"""
    sample_data = """Number,App,Amount,Date
50495035775,unknown,1,2025-11-08
50492299699,facebook,1,2025-11-07
50497506831,microsoft,1,2025-11-09
50496506610,sleeper,2,2025-11-02
50493808850,twitch,21,2025-11-01
50497419136,microsoft,1,2025-11-09
50497015857,microsoft,1,2025-11-10
50497939595,microsoft,1,2025-11-10
50497013213,microsoft,1,2025-11-04
50497047151,sinch,2,2025-11-03
50492690503,tiktok,2,2025-11-06
50492147352,tiktok,1,2025-11-06
50497649159,microsoft,1,2025-11-10
50497804403,microsoft,1,2025-11-06
50497657706,microsoft,1,2025-11-06
923261535875,apple,3,2025-11-06
639152974329,tiktok,1,2025-11-11
50492243489,goat,1,2025-11-10
50497547441,microsoft,1,2025-11-04
50493767473,healthsafe,5,2025-11-02
50497073049,google,1,2025-11-08
50497277855,netflix,2,2025-11-06
50497752696,sinch,1,2025-11-03
50496083344,unknown,1,2025-11-08
50497836314,microsoft,1,2025-11-10
998884658070,healthsafe,9,2025-11-02
50497869649,microsoft,1,2025-11-10"""
    
    return jsonify({
        'success': True,
        'sample_data': sample_data
    })