"""Private single-user PR workspace. Python standard library only."""
import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
ROUTES = {
    '传播方案': ('commands/pr-plan.md', ['传播目标', '业务举措', '传播动作']),
    '媒体选题': ('commands/news-score.md', ['媒体为什么现在关注', '已有证据', '采访对象与补证动作']),
    '危机初判': ('commands/crisis-response.md', ['已知影响', '待核实事实', '责任人与下一次更新时间']),
}


def consult(data):
    task = data['task']
    guide, fields = ROUTES[task]
    facts = data['facts'].strip()
    if not facts or len(facts) > 4000:
        raise ValueError()
    if data.get('ai') is True:
        model = os.environ.get('PR_LOCAL_MODEL')
        if not model:
            raise ValueError('请先配置本机模型。')
        method = (ROOT.parent / guide).read_text(encoding='utf-8')
        payload = {'model': model, 'stream': False, 'messages': [
            {'role': 'system', 'content': '用中文提供可执行的品牌公关建议。按所给方法论组织回答。区分用户陈述、建议和待核实信息，勿虚构报道。\n' + method},
            {'role': 'user', 'content': task + '\n' + facts}]}
        req = Request('http://127.0.0.1:11434/api/chat', json.dumps(payload).encode(),
                      {'Content-Type': 'application/json'})
        with urlopen(req, timeout=120) as response:
            return json.load(response)['message']['content']
    return '\n'.join([task + '｜工作底稿', '', '你提供的背景', facts, '',
                       *[f'{label}：待填写' for label in fields], '',
                       '对外使用前：补齐出处、数据口径与审核人。'])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body, mime='text/plain'):
        content = body.encode()
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path != '/':
            return self.reply(404, '未找到')
        self.reply(200, (ROOT / 'index.html').read_text(encoding='utf-8'), 'text/html')

    def do_POST(self):
        if self.path != '/consult':
            return self.reply(404, '未找到')
        origin = 'http://127.0.0.1:' + str(self.server.server_port)
        if self.headers.get('Origin') != origin or self.headers.get('Host') != origin[7:]:
            return self.reply(403, '请从本机页面提交。')
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 32000:
                return self.reply(413, '请缩短输入。')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict) or data.get('task') not in ROUTES or not isinstance(data.get('facts'), str):
                raise ValueError()
            result = consult(data)
        except (ValueError, TypeError):
            return self.reply(400, '请检查场景、背景或本机模型配置。')
        except (OSError, KeyError):
            return self.reply(503, '本机模型未返回回答。请确认 Ollama 已启动，模型名正确。')
        self.reply(200, result)


if __name__ == '__main__':
    port = int(os.environ.get('PR_LOCAL_PORT', '8765'))
    with ThreadingHTTPServer(('127.0.0.1', port), Handler) as server:
        print(f'打开 http://127.0.0.1:{server.server_port} 开始使用。按 Ctrl+C 退出。', flush=True)
        server.serve_forever()
