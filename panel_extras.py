"""Authenticated panel add-ons: bounded drafts, build status and local OBS marks."""
import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path

DRAFT_TOOL = 'draft_panel_routine'
DRAFT_INTENT = re.compile(r'^(?:пожалуйста,?\s+)?(?:создай|сделай|собери|подготовь)\s+(?:мне\s+)?(?:кнопку|сценарий)\b', re.I)
PRESETS = (5, 15, 25, 45, 60)
LIMITS = {'study': (None,), 'volume': tuple(range(101)), 'timer': PRESETS}
TRACKED = ('server.py','assistant_ai.py','ai_tools.py','panel_extras.py','control.py','deck.py',
           'enhance.py','ui.js','studio.js','ai.js','index.html','ui.css','ai.css','skins.css','ai_provider.py','ai_profiles.py')


def draft_schema():
    return {'type':'function','function':{'name':DRAFT_TOOL,
        'description':'Создать только редактируемый черновик кнопки. Не сохранять и не запускать действия. study = открыть раздел Учёба (value null); volume = Windows 0–100%; timer = минуты из 5/15/25/45/60.',
        'parameters':{'type':'object','required':['name','steps'],'additionalProperties':False,
            'properties':{'name':{'type':'string','minLength':1,'maxLength':32},
                'steps':{'type':'array','minItems':1,'maxItems':3,'items':{'type':'object',
                    'required':['kind','value'],'additionalProperties':False,
                    'properties':{'kind':{'type':'string','enum':list(LIMITS)},
                                  'value':{'type':['integer','null']}}}}}}}}


def validate_draft(data):
    if type(data) is not dict or set(data) != {'name','steps'} or type(data['name']) is not str:
        raise ValueError('Некорректный черновик')
    name = data['name'].strip()
    items = data['steps']
    if not 1 <= len(name) <= 32 or any(ord(c) < 32 for c in name) or type(items) is not list or not 1 <= len(items) <= 3:
        raise ValueError('Некорректный черновик')
    steps = []
    for row in items:
        if type(row) is not dict or set(row) != {'kind','value'} or type(row['kind']) is not str:
            raise ValueError('Недопустимый шаг')
        kind, value = row['kind'], row['value']
        if kind not in LIMITS or (kind == 'study' and value is not None) or (kind != 'study' and type(value) is not int):
            raise ValueError('Недопустимый шаг')
        if value not in LIMITS[kind] or any(step['kind'] == kind for step in steps):
            raise ValueError('Недопустимый или повторяющийся шаг')
        steps.append(dict(kind=kind,value=value))
    return dict(name=name,steps=steps)


class BuildStatus:
    def __init__(self, root):
        self.root = Path(root)
        self.started = int(time.time())
        self.baseline = self.scan()
        self.latest = self.baseline
        self.checked = time.monotonic()
        self.lock = threading.Lock()

    def scan(self):
        state = []
        for name in TRACKED:
            try:
                stat = (self.root/name).stat()
                state.append((name, stat.st_size, stat.st_mtime_ns))
            except OSError:
                state.append((name, None, None))
        return state

    @staticmethod
    def version(state):
        return hashlib.sha256(repr(state).encode()).hexdigest()[:8]

    def public(self):
        with self.lock:
            now = time.monotonic()
            if now - self.checked >= 3:
                self.latest, self.checked = self.scan(), now
            return dict(running=self.version(self.baseline), onDisk=self.version(self.latest),
                        started=self.started, restartNeeded=self.latest != self.baseline)


class ObsMarks:
    def __init__(self, path, recording_offset):
        self.path = Path(path)
        self.recording_offset = recording_offset
        self.lock = threading.Lock()

    def _load(self):
        try:
            result = json.loads(self.path.read_text('utf-8'))
            if type(result) is not list:
                raise ValueError('Файл меток повреждён')
            return result
        except FileNotFoundError:
            return []
        except (json.JSONDecodeError, UnicodeError) as exc:
            raise ValueError('Файл меток повреждён') from exc

    def list(self):
        with self.lock:
            return self._load()[-100:]

    def add(self):
        with self.lock:
            offset = self.recording_offset()
            if type(offset) not in (int, float) or not 0 <= offset <= 604800000:
                raise ValueError('OBS не вернул время записи')
            mark = dict(seconds=int(offset)//1000, created=int(time.time()))
            rows = self._load()
            # Keep a bounded local history. No media files or secret settings are modified.
            temp = self.path.with_suffix('.new')
            try:
                temp.write_text(json.dumps((rows+[mark])[-100:]),encoding='utf-8')
                os.replace(temp,self.path)
            finally:
                temp.unlink(missing_ok=True)
            return mark
