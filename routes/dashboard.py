# routes/dashboard.py
from flask import Blueprint, render_template
from utils.database import read_unassigned_numbers, read_assigned_numbers, get_range_summary, get_clients_list

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
def index():
    unassigned_numbers = read_unassigned_numbers()
    assigned_numbers = read_assigned_numbers()
    range_summary = get_range_summary()
    clients = get_clients_list()
    
    total_numbers = len(unassigned_numbers) + len(assigned_numbers)
    available_count = len(unassigned_numbers)
    assigned_count = len(assigned_numbers)
    
    # Create dashboard stats
    dashboard_stats = {
        'total_numbers': total_numbers,
        'available_count': available_count,
        'assigned_count': assigned_count,
        'active_clients': len(clients)
    }
    
    return render_template('index.html', 
                         main_count=total_numbers,
                         range_summary=range_summary,
                         clients=clients,
                         dashboard_stats=dashboard_stats)