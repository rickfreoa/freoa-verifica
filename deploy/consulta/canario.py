"""Canário real: token só em tmpfs, marca só em RAM. Nunca imprime corpo ou marca."""
import json
import hashlib
import os
import secrets
import subprocess
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit


def varrer(roots, marker):
    """Falha em leitura impossível; não segue symlink para fora do escopo."""
    markers = padroes(marker)
    overlap = max(map(len, markers))
    found = False
    for root in roots:
        for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
            dirs[:] = [d for d in dirs if not Path(directory, d).is_symlink()]
            for name in files:
                p = Path(directory, name)
                if p.is_symlink() or not p.is_file():
                    continue
                with p.open('rb') as f:
                    tail = b''
                    for chunk in iter(lambda: f.read(1024 * 1024), b''):
                        if any(m in tail + chunk for m in markers):
                            found = True
                        tail = chunk[-overlap:]
    return found


def padroes(marker):
    """Marca sintética e SHA256 simples: inclusive consulta curta e argumentos."""
    try:
        text = marker.decode()
    except UnicodeDecodeError:
        args = ()
    else:
        args = ({'q': text, 'fonte': '__somente_local__'},
                {'citacao': text, 'trecho': text}, {'texto': text},
                {'work_id': text, 'caminho': 'art1'})
    values = [marker] + [json.dumps(a, sort_keys=sort, ensure_ascii=False,
                                   separators=separators).encode()
                         for a in args for sort in (False, True)
                         for separators in (None, (',', ':'))]
    return [marker] + [v for value in values for v in
                       (hashlib.sha256(value).digest(), hashlib.sha256(value).hexdigest().encode())]


def enviar(url, token, marker):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' and not (parsed.scheme == 'http' and parsed.hostname == '127.0.0.1'):
        raise ValueError('canario_exige_https')
    def post(payload):
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={  # noqa: S310 — HTTPS ou loopback de teste
            'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json',
            'Accept': 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-11-25'})
        # Sem redirects e sem proxy herdado; TLS é validado pelo sistema.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())  # noqa: S310 — sem proxy/redirect, URL validada
        with opener.open(req, timeout=30) as response:  # noqa: S310 — esquema validado acima
            return json.loads(response.read())
    base = {'jsonrpc': '2.0', 'id': 1}
    init = post({**base, 'method': 'initialize', 'params': {
        'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'canario', 'version': '1'}}})
    if 'result' not in init:
        raise RuntimeError('canario_initialize_falhou')
    good = post({**base, 'id': 2, 'method': 'tools/call', 'params': {
        'name': 'buscar_legislacao', 'arguments': {'q': marker, 'fonte': '__somente_local__'}}})
    bad = post({**base, 'id': 3, 'method': 'tools/call', 'params': {
        'name': 'buscar_legislacao', 'arguments': {'q': {'invalido': marker}}}})
    if 'result' not in good or good['result'].get('isError') or not (
            bad.get('error') or bad.get('result', {}).get('isError')):
        raise RuntimeError('canario_nao_exercitou_consulta_e_erro')
    # Os caminhos que em modo gravável produzem recibos também são exercitados.
    for i, (name, arguments) in enumerate((
            ('verificar_citacao', {'citacao': marker, 'trecho': marker}),
            ('verificar_texto', {'texto': marker}),
            ('obter_dispositivo', {'work_id': marker, 'caminho': 'art1'})), start=4):
        response = post({**base, 'id': i, 'method': 'tools/call', 'params': {
            'name': name, 'arguments': arguments}})
        result = response.get('result', {})
        if not result or result.get('isError'):
            raise RuntimeError('canario_nao_exercitou_recibo')
        # Além da varredura: recusa qualquer recibo emitido na resposta MCP.
        data = result.get('structuredContent')
        if data is None:
            data = json.loads(result['content'][0]['text'])
        if data.get('run_id') is not None or (data.get('registro') or {}).get('gravado'):
            raise RuntimeError('canario_detectou_registro')


def real(url, token_path):
    try:
        _real(url, token_path)
    except BaseException:
        subprocess.run(['/usr/bin/systemctl', 'stop', 'fvconsulta', 'caddy'], check=True)
        raise


def _real(url, token_path):
    # O operador cria o token em /run, nunca em argv/env/disco persistente.
    p = Path(token_path).resolve(strict=True)
    if not p.is_relative_to('/run') or p.stat().st_mode & 0o077:
        raise RuntimeError('token_exige_run_0600')
    check = subprocess.run(['/usr/bin/findmnt', '-n', '-o', 'FSTYPE', '-T', str(p)], capture_output=True, text=True, check=True)  # noqa: S603 — caminho local validado, sem shell
    if check.stdout.strip() != 'tmpfs':
        raise RuntimeError('token_fora_tmpfs')
    marker = 'FVZDR_' + secrets.token_hex(32)
    enviar(url, p.read_text().strip(), marker)
    subprocess.run(['/usr/bin/systemctl', 'stop', 'fvconsulta', 'caddy'], check=True)
    # Enumerar todos os mounts persistentes e RAM temporária do host. Namespace
    # privado do serviço já foi desmontado; /tmp privado estava em tmpfs.
    mounts = json.loads(subprocess.check_output(['/usr/bin/findmnt', '--json', '-l', '-o', 'TARGET,FSTYPE']))['filesystems']
    pseudo = {'proc', 'sysfs', 'devtmpfs', 'devpts', 'cgroup2', 'securityfs', 'pstore',
              'debugfs', 'tracefs', 'configfs', 'fusectl', 'mqueue', 'hugetlbfs', 'autofs', 'binfmt_misc'}
    roots = [m['target'] for m in mounts if m['fstype'] not in pseudo]
    # Scanner não atravessa mounts: cada um é examinado pela lista acima.
    leaked = varrer_mounts(roots, marker.encode())
    journal = subprocess.check_output(['/usr/bin/journalctl', '--no-pager', '-o', 'cat'])
    if leaked or any(m in journal for m in padroes(marker.encode())):
        raise RuntimeError('canario_detectou_persistencia')
    subprocess.run(['/usr/bin/systemctl', 'start', 'fvconsulta', 'caddy'], check=True)
    print('canario ok')


def varrer_mounts(roots, marker):
    # Evita /proc e dispositivos ao atravessar a raiz; só arquivos regulares.
    import stat
    markers = padroes(marker)
    overlap = max(map(len, markers))
    found = False
    mountpoints = set(roots)
    for root in roots:
        for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
            dirs[:] = [d for d in dirs if not Path(directory, d).is_symlink() and
                       not os.path.ismount(Path(directory, d)) and str(Path(directory, d)) not in mountpoints]
            for name in files:
                p = Path(directory, name)
                try:
                    if stat.S_ISREG(p.lstat().st_mode) and not p.is_symlink():
                        with p.open('rb') as f:
                            tail = b''
                            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                                found |= any(m in tail + chunk for m in markers)
                                tail = chunk[-overlap:]
                except FileNotFoundError:
                    # /run pode mudar; disco persistente não é dispensado.
                    if not str(p).startswith(('/run/', '/tmp/')):  # noqa: S108 — varredura tmpfs, sem gravação
                        raise
    return found


if __name__ == '__main__':
    try:
        real(*sys.argv[1:])
    except Exception:  # noqa: BLE001 — erro não pode ecoar corpo/token/marca
        print('canario FALHOU; consulta nao liberada', file=sys.stderr)
        sys.exit(1)
