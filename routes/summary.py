# routes/summary.py
from flask import Blueprint, render_template
from utils.database import read_assigned_numbers

summary_bp = Blueprint('summary', __name__)

@summary_bp.route('/summary')
def summary():
    assigned_numbers = read_assigned_numbers()
    return render_template('summary.html', summary_data=assigned_numbers)