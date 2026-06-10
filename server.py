#!/usr/bin/env python3
"""Prompt 拆分组装工具 - 后端服务

用 Python 标准库实现，零依赖。
管理 sucai/（零件库）和 result/（历史结果）的文件读写。
"""

import http.server
import json
import os
import urllib.parse
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SUCAI_DIR = os.path.join(BASE_DIR, 'sucai')
RESULT_DIR = os.path.join(BASE_DIR, 'result')
INDEX_FILE = os.path.join(BASE_DIR, 'index.html')


def ensure_dirs():
    """确保素材和结果目录存在"""
    os.makedirs(SUCAI_DIR, exist_ok=True)
    os.makedirs(RESULT_DIR, exist_ok=True)


def safe_path(base, rel):
    """安全拼接路径，拒绝 .. 防止目录遍历"""
    rel = rel.replace('\\', '/')
    if '..' in rel.split('/'):
        return None
    full = os.path.normpath(os.path.join(base, rel))
    if not full.startswith(os.path.normpath(base)):
        return None
    return full


def scan_md_files(root):
    """递归扫描目录下所有 .md 文件，返回 {相对路径: 内容}"""
    result = {}
    for dirpath, _, filenames in os.walk(root):
        for f in filenames:
            if f.endswith('.md'):
                full = os.path.join(dirpath, f)
                rel = os.path.relpath(full, root)
                with open(full, 'r', encoding='utf-8') as fh:
                    result[rel] = fh.read()
    return result


def scan_empty_dirs(root):
    """返回 root 下的所有空子目录（相对路径）"""
    dirs = []
    for dirpath, subdirs, filenames in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        if rel != '.' and not subdirs and not filenames:
            dirs.append(rel)
    return dirs


class Handler(http.server.BaseHTTPRequestHandler):
    """HTTP 请求处理器"""

    def log_message(self, format, *args):
        """精简日志"""
        print(f"[{self.command}] {args[0]}")

    def send_json(self, data, status=200):
        """发送 JSON 响应"""
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', len(body))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        """读取请求体并解析 JSON"""
        try:
            length = int(self.headers.get('Content-Length', 0))
        except (ValueError, TypeError):
            return {}
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode('utf-8'))

    def handle_static(self):
        """提供静态文件 index.html"""
        if not os.path.exists(INDEX_FILE):
            self.send_json({'ok': False, 'error': 'index.html not found'}, 500)
            return
        with open(INDEX_FILE, 'r', encoding='utf-8') as f:
            content = f.read()
        body = content.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', len(body))
        self.end_headers()
        self.wfile.write(body)

    # ── GET routes ──────────────────────────────────────────────

    def api_load(self):
        """GET /api/load — 读取 sucai/ 下所有 .md"""
        ensure_dirs()
        data = scan_md_files(SUCAI_DIR)
        self.send_json({'ok': True, 'data': data})

    def api_dirs(self):
        """GET /api/dirs — 返回 sucai/ 空目录"""
        ensure_dirs()
        dirs = scan_empty_dirs(SUCAI_DIR)
        self.send_json({'ok': True, 'data': dirs})

    def api_load_results(self):
        """GET /api/load-results — 读取 result/ 下所有 .md"""
        ensure_dirs()
        data = scan_md_files(RESULT_DIR)
        self.send_json({'ok': True, 'data': data})

    # ── POST routes ─────────────────────────────────────────────

    def api_save(self):
        """POST /api/save — 全量保存素材 {path: content, ...}"""
        ensure_dirs()
        body = self.read_body()
        if not body or 'data' not in body:
            return self.send_json({'ok': False, 'error': 'missing data'}, 400)
        for path, content in body['data'].items():
            full = safe_path(SUCAI_DIR, path)
            if not full:
                return self.send_json({'ok': False, 'error': f'invalid path: {path}'}, 400)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'w', encoding='utf-8') as f:
                f.write(content)
        self.send_json({'ok': True})

    def api_mkdir(self):
        """POST /api/mkdir — 创建分类目录 {dir: name}"""
        ensure_dirs()
        body = self.read_body()
        name = body.get('dir', '')
        if not name:
            return self.send_json({'ok': False, 'error': 'missing dir'}, 400)
        full = safe_path(SUCAI_DIR, name)
        if not full:
            return self.send_json({'ok': False, 'error': f'invalid dir: {name}'}, 400)
        os.makedirs(full, exist_ok=True)
        self.send_json({'ok': True})

    def api_delete_sucai(self):
        """POST /api/delete-sucai — 删除零件 {path: ...}"""
        body = self.read_body()
        path = body.get('path', '')
        if not path:
            return self.send_json({'ok': False, 'error': 'missing path'}, 400)
        full = safe_path(SUCAI_DIR, path)
        if not full or not os.path.exists(full):
            return self.send_json({'ok': False, 'error': f'not found: {path}'}, 404)
        os.remove(full)
        self.send_json({'ok': True})

    def api_save_result(self):
        """POST /api/save-result — 保存单条结果 {name: ..., content: ...}"""
        ensure_dirs()
        body = self.read_body()
        name = body.get('name', '')
        content = body.get('content', '')
        if not name:
            return self.send_json({'ok': False, 'error': 'missing name'}, 400)
        if not name.endswith('.md'):
            name += '.md'
        full = safe_path(RESULT_DIR, name)
        if not full:
            return self.send_json({'ok': False, 'error': f'invalid name: {name}'}, 400)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write(content)
        self.send_json({'ok': True})

    def api_delete_result(self):
        """POST /api/delete-result — 删除结果 {name: ...}"""
        body = self.read_body()
        name = body.get('name', '')
        if not name:
            return self.send_json({'ok': False, 'error': 'missing name'}, 400)
        if not name.endswith('.md'):
            name += '.md'
        full = safe_path(RESULT_DIR, name)
        if not full or not os.path.exists(full):
            return self.send_json({'ok': False, 'error': f'not found: {name}'}, 404)
        os.remove(full)
        self.send_json({'ok': True})

    # ── Router ───────────────────────────────────────────────────

    ROUTES = {
        ('GET', '/api/load'): 'api_load',
        ('GET', '/api/dirs'): 'api_dirs',
        ('GET', '/api/load-results'): 'api_load_results',
        ('POST', '/api/save'): 'api_save',
        ('POST', '/api/mkdir'): 'api_mkdir',
        ('POST', '/api/delete-sucai'): 'api_delete_sucai',
        ('POST', '/api/save-result'): 'api_save_result',
        ('POST', '/api/delete-result'): 'api_delete_result',
    }

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            key = ('GET', path)
            if key in self.ROUTES:
                getattr(self, self.ROUTES[key])()
            elif path == '/' or path == '/index.html':
                self.handle_static()
            else:
                self.send_json({'ok': False, 'error': 'not found'}, 404)
        except Exception as e:
            self.send_json({'ok': False, 'error': str(e)}, 500)

    def do_POST(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            key = ('POST', path)
            if key in self.ROUTES:
                getattr(self, self.ROUTES[key])()
            else:
                self.send_json({'ok': False, 'error': 'not found'}, 404)
        except Exception as e:
            self.send_json({'ok': False, 'error': str(e)}, 500)


def main(port=8012):
    ensure_dirs()
    server = http.server.HTTPServer(('0.0.0.0', port), Handler)
    print(f'Prompt 拆分组装工具 已启动 → http://localhost:{port}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n已停止')
        server.server_close()


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8012
    main(port)