const express = require('express');
const sqlite3 = require('better-sqlite3');
const cors = require('cors');
const path = require('path');
const fs = require('fs');
const { v4: uuidv4 } = require('uuid');
const PDFDocument = require('pdfkit');

const app = express();
const PORT = process.env.PORT || 3000;

// Middleware
app.use(cors());
app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));

// Database setup
const db = new sqlite3(path.join(__dirname, 'data', 'applications.db'));

// Create tables
db.exec(`
    CREATE TABLE IF NOT EXISTS applications (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        employeeId TEXT NOT NULL,
        department TEXT NOT NULL,
        position TEXT,
        contact TEXT NOT NULL,
        amount REAL NOT NULL,
        withdrawalType TEXT NOT NULL,
        reason TEXT NOT NULL,
        bankName TEXT NOT NULL,
        accountNumber TEXT NOT NULL,
        accountHolder TEXT,
        remarks TEXT,
        status TEXT DEFAULT 'pending',
        submittedAt TEXT NOT NULL,
        processedAt TEXT,
        processor TEXT
    );

    CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        createdAt TEXT NOT NULL
    );
`);

// Create default admin if not exists
const adminExists = db.prepare('SELECT COUNT(*) as count FROM admins').get();
if (adminExists.count === 0) {
    const defaultPassword = 'admin123'; // In production, use bcrypt
    db.prepare('INSERT INTO admins (username, password, createdAt) VALUES (?, ?, ?)').run(
        'admin', 
        defaultPassword, 
        new Date().toISOString()
    );
    console.log('Default admin created: admin / admin123');
}

// API Routes

// Submit application
app.post('/api/applications', (req, res) => {
    try {
        const id = uuidv4().substring(0, 8).toUpperCase();
        const data = { ...req.body, id, submittedAt: new Date().toISOString() };
        
        const stmt = db.prepare(`
            INSERT INTO applications (
                id, name, employeeId, department, position, contact,
                amount, withdrawalType, reason, bankName, accountNumber,
                accountHolder, remarks, status, submittedAt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        `);
        
        stmt.run(
            data.id, data.name, data.employeeId, data.department, data.position || '',
            data.contact, data.amount, data.withdrawalType, data.reason,
            data.bankName, data.accountNumber, data.accountHolder || '',
            data.remarks || '', 'pending', data.submittedAt
        );
        
        res.status(201).json({ success: true, id: data.id });
    } catch (error) {
        console.error('Error submitting application:', error);
        res.status(500).json({ success: false, error: '提交失败' });
    }
});

// Get all applications (admin only)
app.get('/api/admin/applications', authenticateAdmin, (req, res) => {
    try {
        const applications = db.prepare('SELECT * FROM applications ORDER BY submittedAt DESC').all();
        res.json(applications);
    } catch (error) {
        res.status(500).json({ error: '获取数据失败' });
    }
});

// Get single application (admin only)
app.get('/api/admin/applications/:id', authenticateAdmin, (req, res) => {
    try {
        const application = db.prepare('SELECT * FROM applications WHERE id = ?').get(req.params.id);
        if (!application) {
            return res.status(404).json({ error: '申请不存在' });
        }
        res.json(application);
    } catch (error) {
        res.status(500).json({ error: '获取数据失败' });
    }
});

// Update application status (admin only)
app.patch('/api/admin/applications/:id', authenticateAdmin, (req, res) => {
    try {
        const { status, processor } = req.body;
        const processedAt = new Date().toISOString();
        
        db.prepare('UPDATE applications SET status = ?, processedAt = ?, processor = ? WHERE id = ?')
            .run(status, processedAt, processor || 'admin', req.params.id);
        
        res.json({ success: true });
    } catch (error) {
        res.status(500).json({ error: '更新失败' });
    }
});

// Delete application (admin only)
app.delete('/api/admin/applications/:id', authenticateAdmin, (req, res) => {
    try {
        db.prepare('DELETE FROM applications WHERE id = ?').run(req.params.id);
        res.json({ success: true });
    } catch (error) {
        res.status(500).json({ error: '删除失败' });
    }
});

// Generate PDF
app.get('/api/applications/:id/pdf', (req, res) => {
    try {
        const application = db.prepare('SELECT * FROM applications WHERE id = ?').get(req.params.id);
        if (!application) {
            return res.status(404).json({ error: '申请不存在' });
        }

        const doc = new PDFDocument({ size: 'A4', margin: 50 });
        res.setHeader('Content-Type', 'application/pdf');
        res.setHeader('Content-Disposition', `attachment; filename=申请单_${application.id}.pdf`);
        
        doc.pipe(res);

        // Header
        doc.fontSize(20).font('Helvetica-Bold').text('资金提取申请表', { align: 'center' });
        doc.moveDown(0.5);
        doc.fontSize(12).font('Helvetica').text(`申请编号: ${application.id}`, { align: 'center' });
        doc.moveDown(2);

        // Function to add field
        const addField = (label, value, y) => {
            doc.fontSize(11).font('Helvetica-Bold').text(label, 50, y);
            doc.font('Helvetica').text(value || '-', 150, y);
        };

        // Applicant Info
        doc.fontSize(14).font('Helvetica-Bold').text('一、申请人信息', 50, doc.y);
        doc.moveDown(0.5);
        addField('姓    名:', application.name, doc.y);
        doc.moveDown(0.8);
        addField('员工编号:', application.employeeId, doc.y);
        doc.moveDown(0.8);
        addField('部    门:', application.department, doc.y);
        doc.moveDown(0.8);
        addField('职    位:', application.position, doc.y);
        doc.moveDown(0.8);
        addField('联系方式:', application.contact, doc.y);
        doc.moveDown(2);

        // Withdrawal Info
        doc.fontSize(14).font('Helvetica-Bold').text('二、提取信息', 50, doc.y);
        doc.moveDown(0.5);
        addField('提取金额:', `¥ ${application.amount.toLocaleString()}`, doc.y);
        doc.moveDown(0.8);
        addField('提取类型:', application.withdrawalType, doc.y);
        doc.moveDown(0.8);
        doc.fontSize(11).font('Helvetica-Bold').text('提取原因:', 50, doc.y);
        doc.moveDown(0.3);
        doc.font('Helvetica').text(application.reason, 50, doc.y, { width: 495 });
        doc.moveDown(2);

        // Account Info
        doc.fontSize(14).font('Helvetica-Bold').text('三、账户信息', 50, doc.y);
        doc.moveDown(0.5);
        addField('银行名称:', application.bankName, doc.y);
        doc.moveDown(0.8);
        addField('账户号码:', application.accountNumber, doc.y);
        doc.moveDown(0.8);
        addField('账户持有人:', application.accountHolder, doc.y);
        doc.moveDown(2);

        // Remarks
        if (application.remarks) {
            doc.fontSize(14).font('Helvetica-Bold').text('四、备注', 50, doc.y);
            doc.moveDown(0.5);
            doc.font('Helvetica').text(application.remarks, 50, doc.y, { width: 495 });
            doc.moveDown(2);
        }

        // Status & Footer
        doc.moveDown(1);
        doc.fontSize(12).font('Helvetica-Bold').text(`状态: ${application.status === 'pending' ? '待审批' : application.status}`, 50, doc.y);
        doc.moveDown(1);
        doc.fontSize(10).font('Helvetica').text(`提交时间: ${new Date(application.submittedAt).toLocaleString('zh-CN')}`, 50, doc.y);
        
        if (application.processedAt) {
            doc.moveDown(0.5);
            doc.text(`处理时间: ${new Date(application.processedAt).toLocaleString('zh-CN')}`, 50, doc.y);
        }

        // Footer line
        doc.moveDown(2);
        doc.fontSize(9).font('Helvetica').text('─'.repeat(60), { align: 'center' });
        doc.text('本申请表仅用于记录用途', { align: 'center' });

        doc.end();
    } catch (error) {
        console.error('PDF generation error:', error);
        res.status(500).json({ error: '生成PDF失败' });
    }
});

// Admin login
app.post('/api/admin/login', (req, res) => {
    const { username, password } = req.body;
    
    const admin = db.prepare('SELECT * FROM admins WHERE username = ? AND password = ?').get(username, password);
    
    if (admin) {
        // In production, use JWT
        res.json({ success: true, token: Buffer.from(username).toString('base64') });
    } else {
        res.status(401).json({ success: false, error: '用户名或密码错误' });
    }
});

// Auth middleware
function authenticateAdmin(req, res, next) {
    const token = req.headers.authorization?.replace('Bearer ', '');
    if (!token) {
        return res.status(401).json({ error: '未授权' });
    }
    // In production, verify JWT
    next();
}

// Serve admin page
app.get('/admin', (req, res) => {
    res.sendFile(path.join(__dirname, 'public', 'admin.html'));
});

// Start server
app.listen(PORT, () => {
    console.log(`Server running at http://localhost:${PORT}`);
    console.log(`Admin panel: http://localhost:${PORT}/admin`);
});
