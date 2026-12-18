"""Isolate Windows Shell calls. Only the parent can authorize one invocation."""
import multiprocessing
import threading
import time
from contextlib import contextmanager

TIMEOUT = 8.0
LOOKUP_TIMEOUT = 4.0
COOLDOWN = 1.5
_guard = threading.Lock()
_busy = set()
_recent = {}
_context = multiprocessing.get_context('spawn')


def resolve(appid, fallback):
    """Return a callable, without opening anything during discovery."""
    if fallback:
        import win32com.client
        folder = win32com.client.Dispatch('Shell.Application').NameSpace('shell:AppsFolder')
        item = folder.ParseName(appid)
        if not item or item.Path.casefold() != appid.casefold():
            raise LookupError
        return item.InvokeVerb

    from win32com.shell import shell, shellcon
    pidl, _ = shell.SHParseDisplayName('shell:AppsFolder\\' + appid, 0)
    actual = shell.SHGetNameFromIDList(pidl, shellcon.SIGDN_PARENTRELATIVEPARSING)
    if actual.casefold() != appid.casefold():
        raise LookupError
    flags = (shellcon.SEE_MASK_INVOKEIDLIST | shellcon.SEE_MASK_FLAG_NO_UI |
             shellcon.SEE_MASK_FLAG_DDEWAIT)
    return lambda: shell.ShellExecuteEx(lpIDList=pidl, fMask=flags, nShow=1)


def worker(pipe, appid, fallback):
    import pythoncom
    with pipe:
        try:
            launch = resolve(appid, fallback)
            pipe.send('ready')
            if pipe.poll(TIMEOUT) and pipe.recv() == 'go':
                launch()
                pipe.send('ok')
        except (EOFError, OSError, LookupError, pythoncom.com_error, AttributeError, ValueError):
            return


@contextmanager
def helper(target, appid, fallback):
    # Windows spawn runs the actual interpreter, not the venv redirector.
    # Only this helper may be terminated, never the application it launches.
    parent, child = _context.Pipe()
    with parent, child:
        process = _context.Process(target=target, args=(child, appid, fallback), daemon=True)
        process.start()
        child.close()
        try:
            yield parent
        finally:
            if process.is_alive():
                process.terminate()
            process.join(1)
            if process.is_alive():
                process.kill()
                process.join(1)
            if not process.is_alive():
                process.close()


def receive(pipe, until):
    remaining = until - time.monotonic()
    if remaining > 0 and pipe.poll(remaining):
        return pipe.recv()
    return None


def launch(name, appid):
    """appid comes exclusively from the PC's allowlist, never from an HTTP argument."""
    key = appid.casefold()
    with _guard:
        if key in _busy or time.monotonic() < _recent.get(key, 0):
            raise ValueError('Для этого приложения запуск уже запрошен.')
        if len(_busy) >= 4:
            raise ValueError('Завершите один из текущих запусков.')
        _busy.add(key)

    submitted = False
    try:
        start = time.monotonic()
        deadline = start + TIMEOUT
        for fallback in (False, True):
            if time.monotonic() >= deadline:
                break
            try:
                with helper(worker, appid, fallback) as pipe:
                    until = deadline if fallback else min(start + LOOKUP_TIMEOUT, deadline)
                    if receive(pipe, until) != 'ready' or time.monotonic() >= deadline:
                        continue
                    # Never retry once Windows may have received the launch request.
                    submitted = True
                    pipe.send('go')
                    if receive(pipe, deadline) == 'ok':
                        return 'Открываю ' + name
            except (EOFError, OSError):
                pass
            if submitted:
                raise ValueError('Windows не подтвердила запуск. Проверьте, открылось ли приложение.')
        raise ValueError('Windows не нашла приложение или не ответила. Повторите запуск или выберите «EXE на ПК».')
    finally:
        with _guard:
            if submitted:
                _recent[key] = time.monotonic() + COOLDOWN
            _busy.discard(key)
