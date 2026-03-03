"""
资金提取申请系统 - Python 版本
使用 Flask + SQLite
"""

import os
import sqlite3
import uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for
from flask_cors import CORS
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors

app = Flask(__name__)
CORS(app)

# Database setup
DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'applications.db')

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Applications table
    c.execute('''CREATE TABLE IF NOT EXISTS applications (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        employee_id TEXT NOT NULL,
        department TEXT NOT NULL,
        position TEXT,
        contact TEXT NOT NULL,
        amount REAL NOT NULL,
        withdrawal_type TEXT NOT NULL,
        reason TEXT NOT NULL,
        bank_name TEXT NOT NULL,
        account_number TEXT NOT NULL,
        account_holder TEXT,
        remarks TEXT,
        status TEXT DEFAULT 'pending',
        submitted_at TEXT NOT NULL,
        processed_at TEXT,
        processor TEXT
    )''')
    
    # Admin table
    c.execute('''CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        created_at TEXT NOT NULL
    ''')
    
    # Create default admin
    c.execute('SELECT COUNT(*) FROM admins')
    if c.fetchone()[0] == 0:
        c.execute('INSERT INTO admins (username, password, created_at) VALUES (?, ?, ?)',
                 ('admin', 'admin123', datetime.now().isoformat()))
    
    conn.commit()
    conn.close()

init_db()

# Routes

@app.route('/')
def index():
    return INDEX_TEMPLATE

@app.route('/admin')
def admin():
    return ADMIN_TEMPLATE

# 前台表单模板
INDEX_TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>资金提取申请表</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.0/font/bootstrap-icons.css">
    <style>
        body {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px 0;
        }
        .form-container {
            background: white;
            border-radius: 16px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            padding: 40px;
            max-width: 800px;
            margin: 0 auto;
        }
        .form-header {
            text-align: center;
            margin-bottom: 40px;
            padding-bottom: 20px;
            border-bottom: 2px solid #f0f0f0;
        }
        .form-header h1 {
            color: #333;
            font-size: 28px;
            font-weight: 700;
        }
        .section-title {
            color: #667eea;
            font-size: 18px;
            font-weight: 600;
            margin: 30px 0 20px 0;
            padding-left: 15px;
            border-left: 4px solid #667eea;
        }
        .form-control:focus, .form-select:focus {
            border-color: #667eea;
            box-shadow: 0 0 0 0.2rem rgba(102, 126, 234, 0.25);
        }
        .btn-submit {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border: none;
            padding: 15px 50px;
            font-size: 18px;
            font-weight: 600;
            border-radius: 30px;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        .btn-submit:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 30px rgba(102, 126, 234, 0.4);
        }
        .alert {
            border-radius: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="form-container">
            <div class="form-header">
                <h1><i class="bi bi-cash-stack"></i> 资金提取申请表</h1>
                <p class="text-muted mt-2">请填写以下信息提交提取申请</p>
            </div>

            <div id="alertContainer"></div>

            <form id="applicationForm">
                <!-- 申请人信息 -->
                <div class="section-title">申请人信息</div>
                <div class="row">
                    <div class="col-md-6 mb-3">
                        <label class="form-label">姓名 <span class="text-danger">*</span></label>
                        <input type="text" class="form-control" name="name" required>
                    </div>
                    <div class="col-md-6 mb-3">
                        <label class="form-label">员工编号 <span class="text-danger">*</span></label>
                        <input type="text" class="form-control" name="employeeId" required>
                    </div>
                </div>
                <div class="row">
                    <div class="col-md-6 mb-3">
                        <label class="form-label">部门 <span class="text-danger">*</span></label>
                        <input type="text" class="form-control" name="department" required>
                    </div>
                    <div class="col-md-6 mb-3">
                        <label class="form-label">职位</label>
                        <input type="text" class="form-control" name="position">
                    </div>
                </div>
                <div class="mb-3">
                    <label class="form-label">联系方式 <span class="text-danger">*</span></label>
                    <input type="tel" class="form-control" name="contact" required>
                </div>

                <!-- 提取信息 -->
                <div class="section-title">提取信息</div>
                <div class="row">
                    <div class="col-md-6 mb-3">
                        <label class="form-label">提取金额 (¥) <span class="text-danger">*</span></label>
                        <input type="number" class="form-control" name="amount" min="0" step="0.01" required>
                    </div>
                    <div class="col-md-6 mb-3">
                        <label class="form-label">提取类型 <span class="text-danger">*</span></label>
                        <select class="form-select" name="withdrawalType" required>
                            <option value="">请选择...</option>
                            <option value="个人提取">个人提取</option>
                            <option value="备用金提取">备用金提取</option>
                            <option value="报销提取">报销提取</option>
                            <option value="其他">其他</option>
                        </select>
                    </div>
                </div>
                <div class="mb-3">
                    <label class="form-label">提取原因 <span class="text-danger">*</span></label>
                    <textarea class="form-control" name="reason" rows="3" required></textarea>
                </div>

                <!-- 账户信息 -->
                <div class="section-title">账户信息</div>
                <div class="row">
                    <div class="col-md-6 mb-3">
                        <label class="form-label">银行名称 <span class="text-danger">*</span></label>
                        <input type="text" class="form-control" name="bankName" required>
                    </div>
                    <div class="col-md-6 mb-3">
                        <label class="form-label">账户号码 <span class="text-danger">*</span></label>
                        <input type="text" class="form-control" name="accountNumber" required>
                    </div>
                </div>
                <div class="mb-3">
                    <label class="form-label">账户持有人</label>
                    <input type="text" class="form-control" name="accountHolder">
                </div>

                <!-- 备注 -->
                <div class="section-title">备注</div>
                <div class="mb-4">
                    <label class="form-label">其他说明</label>
                    <textarea class="form-control" name="remarks" rows="2"></textarea>
                </div>

                <div class="text-center">
                    <button type="submit" class="btn btn-primary btn-submit">
                        <i class="bi bi-check-circle"></i> 提交申请
                    </button>
                </div>
            </form>
        </div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        document.getElementById('applicationForm').addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const formData = new FormData(this);
            const data = Object.fromEntries(formData.entries());
            
            // 添加提交时间
            data.submittedAt = new Date().toISOString();
            data.status = 'pending';

            try {
                const response = await fetch('/api/applications', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(data)
                });

                if (response.ok) {
                    const result = await response.json();
                    showAlert('申请提交成功！申请编号: ' + result.id, 'success');
                    this.reset();
                    
                    // 3秒后下载PDF
                    setTimeout(() => {
                        window.open('/api/applications/' + result.id + '/pdf', '_blank');
                    }, 1500);
                } else {
                    throw new Error('提交失败');
                }
            } catch (error) {
                showAlert('提交失败，请稍后重试', 'danger');
            }
        });

        function showAlert(message, type) {
            const alertHtml = `
                <div class="alert alert-${type} alert-dismissible fade show" role="alert">
                    <i class="bi bi-${type === 'success' ? 'check-circle' : 'exclamation-circle'}"></i> 
                    ${message}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>
            `;
            document.getElementById('alertContainer').innerHTML = alertHtml;
        }
    </script>
</body>
</html>'''

# 管理后台模板
ADMIN_TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>管理后台 - 资金提取申请</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.0/font/bootstrap-icons.css">
    <style>
        body { background: #f5f7fa; min-height: 100vh; }
        .sidebar { background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%); min-height: 100vh; padding: 20px; color: white; }
        .sidebar .brand { font-size: 24px; font-weight: 700; padding: 20px 0; border-bottom: 1px solid rgba(255,255,255,0.1); margin-bottom: 30px; }
        .sidebar .nav-item { padding: 12px 15px; border-radius: 8px; margin-bottom: 5px; cursor: pointer; transition: all 0.2s; }
        .sidebar .nav-item:hover, .sidebar .nav-item.active { background: rgba(255,255,255,0.1); }
        .main-content { padding: 30px; }
        .stat-card { background: white; border-radius: 12px; padding: 25px; box-shadow: 0 2px 10px rgba(0,0,0,0.05); margin-bottom: 20px; }
        .stat-card .number { font-size: 36px; font-weight: 700; color: #667eea; }
        .stat-card .label { color: #666; font-size: 14px; }
        .data-table { background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 2px 10px rgba(0,0,0,0.05); }
        .data-table th { background: #f8f9fa; font-weight: 600; border: none; }
        .status-badge { padding: 5px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; }
        .status-pending { background: #fff3cd; color: #856404; }
        .status-approved { background: #d4edda; color: #155724; }
        .status-rejected { background: #f8d7da; color: #721c24; }
        .login-container { max-width: 400px; margin: 100px auto; }
        .login-card { background: white; border-radius: 16px; padding: 40px; box-shadow: 0 10px 40px rgba(0,0,0,0.1); }
    </style>
</head>
<body>
    <!-- Login -->
    <div id="loginModal" class="modal d-block" style="background: #f5f7fa;">
        <div class="login-container">
            <div class="login-card">
                <h3 class="text-center mb-4"><i class="bi bi-shield-lock"></i> 管理后台</h3>
                <form id="loginForm">
                    <div class="mb-3">
                        <label class="form-label">用户名</label>
                        <input type="text" class="form-control" id="username" required>
                    </div>
                    <div class="mb-3">
                        <label class="form-label">密码</label>
                        <input type="password" class="form-control" id="password" required>
                    </div>
                    <div class="alert alert-danger d-none" id="loginError"></div>
                    <button type="submit" class="btn btn-primary w-100">登录</button>
                </form>
                <p class="text-center text-muted mt-3 mb-0">默认: admin / admin123</p>
            </div>
        </div>
    </div>

    <!-- Main -->
    <div id="mainApp" class="d-none">
        <div class="container-fluid">
            <div class="row">
                <div class="col-md-2 sidebar">
                    <div class="brand"><i class="bi bi-cash-stack"></i> 资金管理</div>
                    <div class="nav-item active"><i class="bi bi-list"></i> 申请列表</div>
                    <div class="nav-item mt-5" onclick="logout()"><i class="bi bi-box-arrow-right"></i> 退出登录</div>
                </div>
                <div class="col-md-10 main-content">
                    <div class="row">
                        <div class="col-md-3"><div class="stat-card"><div class="number" id="totalCount">0</div><div class="label">总申请数</div></div></div>
                        <div class="col-md-3"><div class="stat-card"><div class="number" id="pendingCount">0</div><div class="label">待审批</div></div></div>
                        <div class="col-md-3"><div class="stat-card"><div class="number" id="approvedCount">0</div><div class="label">已批准</div></div></div>
                        <div class="col-md-3"><div class="stat-card"><div class="number" id="totalAmount">¥0</div><div class="label">总金额</div></div></div>
                    </div>
                    <div class="data-table">
                        <div class="p-3 border-bottom"><h5 class="mb-0"><i class="bi bi-table"></i> 申请列表</h5></div>
                        <table class="table table-hover mb-0">
                            <thead>
                                <tr><th>编号</th><th>申请人</th><th>部门</th><th>金额</th><th>类型</th><th>状态</th><th>提交时间</th><th>操作</th></tr>
                            </thead>
                            <tbody id="applicationsTable"></tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Modal -->
    <div class="modal fade" id="detailModal" tabindex="-1">
        <div class="modal-dialog modal-lg">
            <div class="modal-content">
                <div class="modal-header"><h5 class="modal-title">申请详情</h5><button type="button" class="btn-close" data-bs-dismiss="modal"></button></div>
                <div class="modal-body" id="detailContent"></div>
                <div class="modal-footer">
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">关闭</button>
                    <button type="button" class="btn btn-danger" onclick="updateStatus('rejected')">拒绝</button>
                    <button type="button" class="btn btn-success" onclick="updateStatus('approved')">批准</button>
                </div>
            </div>
        </div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        let token = localStorage.getItem('adminToken') || '';
        let currentAppId = '';
        let detailModal = null;

        if (token) showMainApp();

        document.getElementById('loginForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            const username = document.getElementById('username').value;
            const password = document.getElementById('password').value;
            try {
                const response = await fetch('/api/admin/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }) });
                const result = await response.json();
                if (result.success) { token = result.token; localStorage.setItem('adminToken', token); showMainApp(); }
                else { document.getElementById('loginError').textContent = result.error; document.getElementById('loginError').classList.remove('d-none'); }
            } catch (error) { document.getElementById('loginError').textContent = '登录失败'; document.getElementById('loginError').classList.remove('d-none'); }
        });

        function showMainApp() {
            document.getElementById('loginModal').classList.add('d-none');
            document.getElementById('mainApp').classList.remove('d-none');
            detailModal = new bootstrap.Modal(document.getElementById('detailModal'));
            loadApplications();
        }

        function logout() { localStorage.removeItem('adminToken'); location.reload(); }

        async function loadApplications() {
            const response = await fetch('/api/admin/applications', { headers: { 'Authorization': 'Bearer ' + token } });
            const apps = await response.json();
            document.getElementById('totalCount').textContent = apps.length;
            document.getElementById('pendingCount').textContent = apps.filter(a => a.status === 'pending').length;
            document.getElementById('approvedCount').textContent = apps.filter(a => a.status === 'approved').length;
            document.getElementById('totalAmount').textContent = '¥' + apps.reduce((sum, a) => sum + (a.amount || 0), 0).toLocaleString();
            document.getElementById('applicationsTable').innerHTML = apps.map(app => `
                <tr>
                    <td><strong>${app.id}</strong></td>
                    <td>${app.name}</td>
                    <td>${app.department}</td>
                    <td>¥${Number(app.amount).toLocaleString()}</td>
                    <td>${app.withdrawal_type}</td>
                    <td><span class="status-badge status-${app.status}">${app.status === 'pending' ? '待审批' : app.status === 'approved' ? '已批准' : '已拒绝'}</span></td>
                    <td>${new Date(app.submitted_at).toLocaleString('zh-CN')}</td>
                    <td><button class="btn btn-primary btn-sm" onclick="viewDetail('${app.id}')"><i class="bi bi-eye"></i></button> <button class="btn btn-danger btn-sm" onclick="deleteApp('${app.id}')"><i class="bi bi-trash"></i></button></td>
                </tr>`).join('');
        }

        async function viewDetail(id) {
            currentAppId = id;
            const response = await fetch('/api/admin/applications/' + id, { headers: { 'Authorization': 'Bearer ' + token } });
            const app = await response.json();
            document.getElementById('detailContent').innerHTML = `
                <div class="row">
                    <div class="col-md-6"><p><strong>申请编号:</strong> ${app.id}</p><p><strong>姓 名:</strong> ${app.name}</p><p><strong>员工编号:</strong> ${app.employee_id}</p><p><strong>部 门:</strong> ${app.department}</p><p><strong>联系方式:</strong> ${app.contact}</p></div>
                    <div class="col-md-6"><p><strong>提取金额:</strong> ¥${Number(app.amount).toLocaleString()}</p><p><strong>提取类型:</strong> ${app.withdrawal_type}</p><p><strong>银行名称:</strong> ${app.bank_name}</p><p><strong>账户号码:</strong> ${app.account_number}</p><p><strong>状 态:</strong> ${app.status === 'pending' ? '待审批' : app.status === 'approved' ? '已批准' : '已拒绝'}</p></div>
                </div>
                <div class="mt-3"><strong>提取原因:</strong><p class="mt-2">${app.reason}</p></div>
                ${app.remarks ? '<div><strong>备注:</strong><p>' + app.remarks + '</p></div>' : ''}`;
            detailModal.show();
        }

        async function updateStatus(status) {
            await fetch('/api/admin/applications/' + currentAppId, { method: 'PATCH', headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token }, body: JSON.stringify({ status }) });
            detailModal.hide();
            loadApplications();
        }

        async function deleteApp(id) {
            if (!confirm('确定删除?')) return;
            await fetch('/api/admin/applications/' + id, { method: 'DELETE', headers: { 'Authorization': 'Bearer ' + token } });
            loadApplications();
        }
    </script>
</body>
</html>'''

# API Routes

@app.route('/api/applications', methods=['POST'])
def submit_application():
    try:
        data = request.json
        app_id = str(uuid.uuid4())[:8].upper()
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''INSERT INTO applications (
            id, name, employee_id, department, position, contact,
            amount, withdrawal_type, reason, bank_name, account_number,
            account_holder, remarks, status, submitted_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (app_id, data['name'], data['employeeId'], data['department'],
             data.get('position', ''), data['contact'], float(data['amount']),
             data['withdrawalType'], data['reason'], data['bankName'],
             data['accountNumber'], data.get('accountHolder', ''),
             data.get('remarks', ''), 'pending', datetime.now().isoformat())
        )
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'id': app_id})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/admin/applications', methods=['GET'])
def get_applications():
    auth = request.headers.get('Authorization', '').replace('Bearer ', '')
    if not auth:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute('SELECT * FROM applications ORDER BY submitted_at DESC')
    apps = [dict(row) for row in c.fetchall()]
    conn.close()
    return jsonify(apps)

@app.route('/api/admin/applications/<app_id>', methods=['GET'])
def get_application(app_id):
    auth = request.headers.get('Authorization', '').replace('Bearer ', '')
    if not auth:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute('SELECT * FROM applications WHERE id = ?', (app_id,))
    app = c.fetchone()
    conn.close()
    
    if app:
        return jsonify(dict(app))
    return jsonify({'error': 'Not found'}), 404

@app.route('/api/admin/applications/<app_id>', methods=['PATCH'])
def update_application(app_id):
    auth = request.headers.get('Authorization', '').replace('Bearer ', '')
    if not auth:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('UPDATE applications SET status = ?, processed_at = ?, processor = ? WHERE id = ?',
              (data['status'], datetime.now().isoformat(), 'admin', app_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/applications/<app_id>', methods=['DELETE'])
def delete_application(app_id):
    auth = request.headers.get('Authorization', '').replace('Bearer ', '')
    if not auth:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('DELETE FROM applications WHERE id = ?', (app_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM admins WHERE username = ? AND password = ?',
              (data['username'], data['password']))
    admin = c.fetchone()
    conn.close()
    
    if admin:
        import base64
        token = base64.b64encode(data['username'].encode()).decode()
        return jsonify({'success': True, 'token': token})
    return jsonify({'success': False, 'error': 'Invalid credentials'}), 401

@app.route('/api/applications/<app_id>/pdf')
def generate_pdf(app_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute('SELECT * FROM applications WHERE id = ?', (app_id,))
    app = c.fetchone()
    conn.close()
    
    if not app:
        return 'Not found', 404
    
    # Generate PDF
    pdf_path = os.path.join(os.path.dirname(__file__), 'data', f'application_{app_id}.pdf')
    doc = SimpleDocTemplate(pdf_path, pagesize=A4, leftMargin=20*mm, rightMargin=20*mm)
    styles = getSampleStyleSheet()
    elements = []
    
    # Title
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=20, alignment=1)
    elements.append(Paragraph('资金提取申请表', title_style))
    elements.append(Paragraph(f'申请编号: {app["id"]}', styles['Normal']))
    elements.append(Spacer(1, 10*mm))
    
    # Function to add field
    def add_field(label, value):
        if value:
            elements.append(Paragraph(f'<b>{label}</b> {value}', styles['Normal']))
    
    # Section 1: Applicant Info
    elements.append(Paragraph('一、申请人信息', styles['Heading2']))
    add_field('姓    名: ', app['name'])
    add_field('员工编号: ', app['employee_id'])
    add_field('部    门: ', app['department'])
    add_field('职    位: ', app['position'])
    add_field('联系方式: ', app['contact'])
    elements.append(Spacer(1, 5*mm))
    
    # Section 2: Withdrawal Info
    elements.append(Paragraph('二、提取信息', styles['Heading2']))
    add_field('提取金额: ', f'¥ {app["amount"]:,.2f}')
    add_field('提取类型: ', app['withdrawal_type'])
    add_field('提取原因: ', app['reason'])
    elements.append(Spacer(1, 5*mm))
    
    # Section 3: Account Info
    elements.append(Paragraph('三、账户信息', styles['Heading2']))
    add_field('银行名称: ', app['bank_name'])
    add_field('账户号码: ', app['account_number'])
    add_field('账户持有人: ', app['account_holder'])
    elements.append(Spacer(1, 5*mm))
    
    # Section 4: Remarks
    if app['remarks']:
        elements.append(Paragraph('四、备注', styles['Heading2']))
        add_field('', app['remarks'])
        elements.append(Spacer(1, 5*mm))
    
    # Status
    status_text = {'pending': '待审批', 'approved': '已批准', 'rejected': '已拒绝'}
    elements.append(Paragraph(f'<b>状    态:</b> {status_text.get(app["status"], app["status"])}', styles['Normal']))
    elements.append(Paragraph(f'提交时间: {app["submitted_at"]}', styles['Normal']))
    
    doc.build(elements)
    
    return send_file(pdf_path, as_attachment=True, download_name=f'申请单_{app_id}.pdf')

if __name__ == '__main__':
    print("=" * 50)
    print("资金提取申请系统")
    print("=" * 50)
    print("前台表单: http://localhost:3000")
    print("管理后台: http://localhost:3000/admin")
    print("默认账号: admin / admin123")
    print("=" * 50)
    app.run(host='0.0.0.0', port=3000, debug=True)
