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


PUBLIC_FIELDS = {
    'confirmed': ('已确认的情况', '请业务或客服确认具体发生了什么、影响了谁。'),
    'action': ('正在采取的行动', '请处理人确认已经开始的动作和用户求助渠道。'),
    'update': ('下次更新安排', '请负责人确认何时、在哪里同步进展。'),
}


def crisis_brief(background, statements):
    lines = ['内部核实清单', background, '']
    for key, (label, question) in PUBLIC_FIELDS.items():
        lines.append(f'{label}｜{statements[key] or question}')
    lines.extend(['', '回应渠道怎么选？',
                  '只有当事人求助时，先直接联系解决。多人公开追问同一问题时，在原帖集中说明进展。',
                  '若影响涉及更多用户，再评估是否同步到官方渠道。', ''])
    if statements['confirmed'] and statements['action']:
        lines.extend(['公众回应草稿（待审核）',
                      ''.join(sentence for sentence in statements.values() if sentence)])
    else:
        lines.append('请先补充可公开的已确认情况和处理行动，再生成回应草稿。')
    return '\n'.join(lines)


def consult(data):
    task = data['task']
    guide, fields = ROUTES[task]
    facts = data['facts'].strip()
    if not facts or len(facts) > 4000:
        raise ValueError()
    if task == '危机初判':
        statements = {}
        for key in PUBLIC_FIELDS:
            value = data.get(key, '')
            if not isinstance(value, str) or len(value) > 500:
                raise ValueError()
            statements[key] = value.strip()
        brief = crisis_brief(facts, statements)
        if data.get('ai') is not True:
            return brief
        facts = json.dumps({'内部背景与问题': facts, '可公开信息': {
            PUBLIC_FIELDS[key][0]: value for key, value in statements.items()
        }}, ensure_ascii=False)
    if data.get('ai') is True:
        model = os.environ.get('PR_LOCAL_MODEL')
        if not model:
            raise ValueError('请先配置本机模型。')
        method = (ROOT.parent / guide).read_text(encoding='utf-8')
        if task == '危机初判':
            method += ('\n本次只做内部研判。先判断当前适合私下处理、原帖回复还是官方公告并解释原因。'
                       '给出三项优先核实的问题、建议责任人和媒体可能追问。'
                       '公众回应由应用单独整理，省略声明和对外文案。')
        payload = {'model': model, 'stream': False, 'messages': [
            {'role': 'system', 'content': '用中文提供可执行的品牌公关建议。按所给方法论组织回答。区分用户陈述、建议和待核实信息，勿虚构报道。\n' + method},
            {'role': 'user', 'content': task + '\n' + facts}]}
        req = Request('http://127.0.0.1:11434/api/chat', json.dumps(payload).encode(),
                      {'Content-Type': 'application/json'})
        with urlopen(req, timeout=120) as response:
            answer = json.load(response)['message']['content']
            if not isinstance(answer, str) or not answer.strip():
                raise OSError('Empty model response')
            if task == '危机初判':
                return brief + '\n\nAI 内部研判（供讨论）\n' + answer
            return answer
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
