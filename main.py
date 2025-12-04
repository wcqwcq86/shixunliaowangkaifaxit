from flask import Flask, render_template, redirect, url_for, request, flash, jsonify, session, send_file
from werkzeug.utils import secure_filename
import sqlite3
import os
import datetime
import sys
import json
import hashlib
import tempfile
import shutil

# 添加项目路径
sys.path.append('c:/Users/lenovo/Documents/trae_projects/shixun2')

# 导入爬虫模块
import dify_baidu_spider
import yaan_spider

# 导入数据分析和PDF生成模块
from data_analyzer import DataAnalyzer
from pdf_reporter import PDFReporter

# 设置上传文件夹
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# 设置图表和静态资源文件夹
CHARTS_FOLDER = os.path.join('static', 'charts')
if not os.path.exists(CHARTS_FOLDER):
    os.makedirs(CHARTS_FOLDER)

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

# 简单的登录状态管理
def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# 数据库配置
DATABASE = 'data.db'

# 初始化数据库
def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # 创建用户表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 创建搜索结果表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS search_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            keyword TEXT NOT NULL,
            title TEXT NOT NULL,
            link TEXT NOT NULL,
            abstract TEXT,
            cover_url TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 创建AI报告表（预留）
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ai_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            report_title TEXT NOT NULL,
            report_content TEXT NOT NULL,
            source_data_ids TEXT NOT NULL,  -- 逗号分隔的search_results ID
            report_type TEXT NOT NULL,      -- 报告类型
            status TEXT DEFAULT 'pending',  -- pending, generating, completed, failed
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    # 创建深度抓取结果表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS depth_crawl_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            search_result_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            image_count INTEGER DEFAULT 0,
            images TEXT,                    -- 逗号分隔的图片URL
            status TEXT DEFAULT 'completed', -- pending, completed, failed
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (search_result_id) REFERENCES search_results(id)
        )
    ''')
    
    # 检查是否有默认管理员账户
    cursor.execute('SELECT * FROM users WHERE username = ?', ('admin',))
    admin = cursor.fetchone()
    if not admin:
        # 创建默认管理员账户
        cursor.execute('INSERT INTO users (username, password) VALUES (?, ?)', ('admin', 'admin888'))
    
    conn.commit()
    conn.close()

# 根路由，重定向到登录页面
@app.route('/')
def index():
    return redirect(url_for('login'))

# 登录路由
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, password FROM users WHERE username = ? AND password = ?', (username, password))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            return redirect(url_for('dashboard'))
        else:
            flash('用户名或密码错误')
    return render_template('login.html')

# 登出路由
@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    return redirect(url_for('login'))

# 后台主页
@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

# 搜索API
@app.route('/api/search', methods=['POST'])
@login_required
def api_search():
    try:
        data = request.get_json()
        keyword = data.get('keyword', '').strip()
        
        if not keyword:
            return jsonify({'error': '关键字不能为空'})
        
        # 调用百度爬虫
        baidu_result = dify_baidu_spider.main(keyword)
        baidu_search_results = baidu_result.get('result', {}).get('search_results', [])
        
        # 调用雅安市人民政府网站爬虫
        try:
            import yaan_spider
            yaan_spider_instance = yaan_spider.YaanSpider()
            yaan_html = yaan_spider_instance.search(keyword)
            yaan_results = yaan_spider_instance.extract_results(yaan_html)
        except Exception as e:
            yaan_results = []
            print(f"雅安市人民政府网站爬虫调用失败: {str(e)}")
        
        # 整合结果
        all_results = []
        
        # 添加百度搜索结果，标记来源
        for result in baidu_search_results:
            result['source'] = 'baidu'
            all_results.append(result)
        
        # 添加雅安市人民政府网站搜索结果，标记来源
        for result in yaan_results:
            # 转换格式以匹配百度爬虫的结果格式
            yaan_result = {
                'title': result['title'],
                'link': result['link'],
                'abstract': result['abstract'],
                'cover_url': result['cover_url'],
                'source': 'yaan'
            }
            all_results.append(yaan_result)
        
        # 保存搜索结果到session以便后续保存
        session['search_results'] = all_results
        session['keyword'] = keyword
        
        return jsonify({
            "result": {
                "keyword": keyword,
                "count": len(all_results),
                "search_results": all_results
            }
        })
    except Exception as e:
        return jsonify({'error': f'搜索失败: {str(e)}'})

# 保存结果API
@app.route('/api/save_results', methods=['POST'])
@login_required
def api_save_results():
    try:
        data = request.get_json()
        selected_indices = data.get('selected_indices', [])
        
        # 从session获取搜索结果
        search_results = session.get('search_results', [])
        keyword = session.get('keyword', '')
        
        if not search_results:
            return jsonify({'success': False, 'error': '没有可保存的搜索结果'})
        
        # 连接数据库
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # 保存选中的结果
        saved_count = 0
        for index in selected_indices:
            if 0 <= index < len(search_results):
                result = search_results[index]
                cursor.execute('''
                    INSERT INTO search_results (keyword, title, link, abstract, cover_url)
                    VALUES (?, ?, ?, ?, ?)
                ''', (keyword, result['title'], result['link'], result['abstract'], result['cover_url']))
                saved_count += 1
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': f'成功保存 {saved_count} 条结果'})
    except Exception as e:
        return jsonify({'success': False, 'error': f'保存失败: {str(e)}'})

# 数据仓库页面
@app.route('/data_warehouse')
@login_required
def data_warehouse():
    try:
        # 获取筛选参数
        keyword = request.args.get('keyword', '').strip()
        date_filter = request.args.get('date_filter', '')
        page = int(request.args.get('page', 1))
        per_page = 10
        
        # 构建查询
        query = 'SELECT id, keyword, title, link, abstract, cover_url, created_at FROM search_results WHERE 1=1'
        params = []
        
        if keyword:
            query += ' AND (title LIKE ? OR abstract LIKE ? OR keyword LIKE ?)'
            params.extend([f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'])
        
        if date_filter:
            today = datetime.datetime.now().date()
            if date_filter == 'today':
                query += ' AND DATE(created_at) = ?'
                params.append(today.strftime('%Y-%m-%d'))
            elif date_filter == 'yesterday':
                yesterday = today - datetime.timedelta(days=1)
                query += ' AND DATE(created_at) = ?'
                params.append(yesterday.strftime('%Y-%m-%d'))
            elif date_filter == 'week':
                week_ago = today - datetime.timedelta(days=7)
                query += ' AND DATE(created_at) >= ?'
                params.append(week_ago.strftime('%Y-%m-%d'))
            elif date_filter == 'month':
                month_ago = today - datetime.timedelta(days=30)
                query += ' AND DATE(created_at) >= ?'
                params.append(month_ago.strftime('%Y-%m-%d'))
            elif date_filter == 'specific':
                specific_date = request.args.get('specific_date', '')
                if specific_date:
                    query += ' AND DATE(created_at) = ?'
                    params.append(specific_date)
        
        # 排序
        query += ' ORDER BY created_at DESC'
        
        # 连接数据库
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # 获取总记录数
        count_query = query.replace('SELECT id, keyword, title, link, abstract, cover_url, created_at', 'SELECT COUNT(*)')
        cursor.execute(count_query, params)
        total_results = cursor.fetchone()[0]
        
        # 分页
        offset = (page - 1) * per_page
        query += ' LIMIT ? OFFSET ?'
        params.extend([per_page, offset])
        
        # 执行查询
        cursor.execute(query, params)
        results = cursor.fetchall()
        
        # 格式化结果
        formatted_results = []
        for row in results:
            formatted_results.append({
                'id': row[0],
                'keyword': row[1],
                'title': row[2],
                'link': row[3],
                'abstract': row[4],
                'cover_url': row[5],
                'created_at': row[6]
            })
        
        conn.close()
        
        # 计算总页数
        total_pages = (total_results + per_page - 1) // per_page
        
        return render_template('data_warehouse.html', 
                               results=formatted_results, 
                               total_results=total_results, 
                               page=page, 
                               total_pages=total_pages)
    except Exception as e:
        flash(f'加载数据失败: {str(e)}')
        return render_template('data_warehouse.html', results=[], total_results=0, page=1, total_pages=1)

# PDF生成功能将在后续开发中实现

# ========== AI报告生成功能预留接口 ==========

# 创建AI报告
@app.route('/api/ai/reports', methods=['POST'])
@login_required
def api_create_ai_report():
    try:
        data = request.get_json()
        selected_ids = data.get('selected_ids', [])
        report_title = data.get('report_title', 'AI分析报告')
        report_type = data.get('report_type', 'general')
        
        if not selected_ids:
            return jsonify({'success': False, 'error': '请选择要分析的数据'})
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # 插入AI报告记录（预留）
        cursor.execute('''
            INSERT INTO ai_reports (user_id, report_title, report_content, source_data_ids, report_type, status)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], report_title, 'AI报告内容将在后续开发中生成', ','.join(map(str, selected_ids)), report_type, 'pending'))
        
        report_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        # 这里将在后续开发中集成AI大模型
        # 目前返回预留响应
        return jsonify({
            'success': True,
            'report_id': report_id,
            'message': 'AI报告创建成功，AI分析功能将在后续开发中实现'
        })
    except Exception as e:
        return jsonify({'error': f'创建AI报告失败: {str(e)}'})

# 获取AI报告列表
@app.route('/api/ai/reports', methods=['GET'])
@login_required
def api_get_ai_reports():
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # 获取当前用户的所有AI报告
        cursor.execute('''
            SELECT id, report_title, report_type, status, created_at FROM ai_reports
            WHERE user_id = ? ORDER BY created_at DESC
        ''', (current_user.id,))
        
        reports = cursor.fetchall()
        conn.close()
        
        # 格式化响应
        formatted_reports = []
        for report in reports:
            formatted_reports.append({
                'id': report[0],
                'report_title': report[1],
                'report_type': report[2],
                'status': report[3],
                'created_at': report[4]
            })
        
        return jsonify({
            'success': True,
            'reports': formatted_reports
        })
    except Exception as e:
        return jsonify({'error': f'获取AI报告列表失败: {str(e)}'})

# 获取AI报告详情
@app.route('/api/ai/reports/<int:report_id>', methods=['GET'])
@login_required
def api_get_ai_report(report_id):
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # 获取报告详情
        cursor.execute('''
            SELECT id, report_title, report_content, source_data_ids, report_type, status, created_at
            FROM ai_reports WHERE id = ? AND user_id = ?
        ''', (report_id, current_user.id))
        
        report = cursor.fetchone()
        conn.close()
        
        if not report:
            return jsonify({'success': False, 'error': '报告不存在或无权限访问'})
        
        return jsonify({
            'success': True,
            'report': {
                'id': report[0],
                'report_title': report[1],
                'report_content': report[2],
                'source_data_ids': report[3].split(','),
                'report_type': report[4],
                'status': report[5],
                'created_at': report[6]
            }
        })
    except Exception as e:
        return jsonify({'error': f'获取AI报告详情失败: {str(e)}'})

# 删除AI报告
@app.route('/api/ai/reports/<int:report_id>', methods=['DELETE'])
@login_required
def api_delete_ai_report(report_id):
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # 检查报告是否存在并属于当前用户
        cursor.execute('SELECT id FROM ai_reports WHERE id = ? AND user_id = ?', (report_id, current_user.id))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'error': '报告不存在或无权限访问'})
        
        # 删除报告
        cursor.execute('DELETE FROM ai_reports WHERE id = ?', (report_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'AI报告删除成功'})
    except Exception as e:
        return jsonify({'error': f'删除AI报告失败: {str(e)}'})

# 二次深度抓取API接口
@app.route('/api/depth_crawl', methods=['POST'])
def depth_crawl_api():
    try:
        # 检查登录状态
        if 'user_id' not in session:
            return jsonify({'success': False, 'error': '请先登录'})
        
        # 获取请求参数
        data = request.get_json()
        if not data or 'selected_ids' not in data:
            return jsonify({'success': False, 'error': '参数错误'})
        
        selected_ids = data['selected_ids']
        if not isinstance(selected_ids, list) or len(selected_ids) == 0:
            return jsonify({'success': False, 'error': '请选择要抓取的链接'})
        
        # 连接数据库
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # 获取选中的搜索结果
        cursor.execute('''
            SELECT id, link FROM search_results WHERE id IN (%s)
        ''' % ','.join('?' for _ in selected_ids), selected_ids)
        results_to_crawl = cursor.fetchall()
        
        if len(results_to_crawl) == 0:
            conn.close()
            return jsonify({'success': False, 'error': '未找到要抓取的链接'})
        
        crawled_count = 0
        
        # 逐个进行深度抓取
        for search_result in results_to_crawl:
            result_id, link = search_result
            
            try:
                # 检查是否已经抓取过
                cursor.execute('''
                    SELECT id FROM depth_crawl_results WHERE search_result_id = ?
                ''', (result_id,))
                existing = cursor.fetchone()
                
                if existing:
                    continue  # 跳过已经抓取过的链接
                
                # 调用深度抓取函数
                crawl_result = dify_baidu_spider.depth_crawl(link)
                
                if 'error' in crawl_result:
                    continue  # 抓取失败，跳过
                
                # 保存抓取结果
                result_data = crawl_result['result']
                
                cursor.execute('''
                    INSERT INTO depth_crawl_results 
                    (search_result_id, title, content, image_count, images)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    result_id,
                    result_data['title'],
                    result_data['content'],
                    result_data['image_count'],
                    ','.join(result_data['images']) if result_data['images'] else ''
                ))
                
                crawled_count += 1
                
            except Exception as e:
                # 单个链接抓取失败，继续处理其他链接
                continue
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'crawled_count': crawled_count})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# 数据分析API接口
@app.route('/api/analyze_data', methods=['GET'])
def api_analyze_data():
    try:
        # 检查登录状态
        if 'user_id' not in session:
            return jsonify({'success': False, 'error': '请先登录'})
        
        # 创建数据分析实例
        analyzer = DataAnalyzer()
        
        # 运行综合分析
        results = analyzer.run_comprehensive_analysis()
        
        # 获取数据统计摘要
        summary = analyzer.get_summary_statistics()
        
        return jsonify({
            'success': True,
            'results': results,
            'summary': summary
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# 生成PDF报告API接口
@app.route('/api/generate_report', methods=['GET'])
def api_generate_report():
    try:
        # 检查登录状态
        if 'user_id' not in session:
            return jsonify({'success': False, 'error': '请先登录'})
        
        # 创建数据分析实例
        analyzer = DataAnalyzer()
        
        # 运行综合分析
        analyzer.run_comprehensive_analysis()
        
        # 获取数据统计摘要
        analyzer.get_summary_statistics()
        
        # 创建临时文件用于生成PDF
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp_file:
            pdf_path = tmp_file.name
        
        # 生成PDF报告
        reporter = PDFReporter(analyzer.analysis_results, pdf_path)
        reporter.create_document()
        
        # 返回PDF文件供下载
        return send_file(
            pdf_path,
            as_attachment=True,
            download_name=f'analysis_report_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf',
            mimetype='application/pdf'
        )
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

if __name__ == '__main__':
    # 初始化数据库
    init_db()
    # 运行应用
    app.run(debug=True, host='0.0.0.0', port=5000)