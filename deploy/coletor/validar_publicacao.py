"""Gate offline: reutiliza extrator, instalador e bateria S4 do produto."""
import json
import ipaddress
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

from comum import sha256


def validar(entrada, trabalho):
    from freoa_verifica import bateria, snapshot
    from freoa_verifica.service import Verifica

    entrada, trabalho = Path(entrada), Path(trabalho)
    arquivo = entrada / 'snapshot.tar.gz'
    digest = sha256(arquivo)
    if (entrada / 'snapshot.tar.gz.sha256').read_text(encoding='utf-8').strip() != f'{digest}  snapshot.tar.gz':
        raise ValueError('digest_externo_divergente')
    m = json.loads((entrada / 'manifesto-execucao.json').read_text(encoding='utf-8'))
    if m.get('formato') != 'fvcoletor-execucao-1' or m.get('concluida') is not True or m.get('snapshot_sha256') != digest:
        raise ValueError('manifesto_execucao_invalido')
    for campo in ('hostname', 'provedor', 'pacote_versao'):
        if not isinstance(m.get(campo), str) or not m[campo]:
            raise ValueError('identidade_ausente')
    ip = ipaddress.ip_address(m.get('ip_saida', ''))
    if not ip.is_global or ip.is_multicast:
        raise ValueError('ip_saida_invalido')
    for value in (m.get('machine_id_sha256'), m.get('chromium', {}).get('sha256')):
        if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
            raise ValueError('identidade_digest_invalido')
    if not m.get('chromium', {}).get('versao'):
        raise ValueError('chromium_versao_ausente')
    inicio, fim = (datetime.fromisoformat(m[k]) for k in ('inicio_utc', 'fim_utc'))
    if inicio.utcoffset() != timedelta(0) or fim.utcoffset() != timedelta(0) or fim < inicio:
        raise ValueError('periodo_invalido')
    comandos = m.get('comandos')
    if not isinstance(comandos, list) or len(comandos) != 3:
        raise ValueError('comandos_ausentes')
    for cmd, prefix in zip(comandos, (['acervo', 'manter'], ['acervo', 'conferir'], ['snapshot', 'export']), strict=True):
        if cmd.get('codigo_saida') != 0 or cmd.get('status') != 'ok' or cmd.get('argv', [])[1:3] != prefix:
            raise ValueError('coleta_incompleta')
    if m.get('bateria_sha256') != sha256(entrada / 'bateria.json'):
        raise ValueError('bateria_digest_divergente')
    trabalho.mkdir(parents=True, exist_ok=False)
    extraido = trabalho / 'extraido'
    extraido.mkdir()
    snapshot._extract_archive(arquivo, extraido)
    sm = json.loads((extraido / 'MANIFEST.json').read_text(encoding='utf-8'))
    if sm.get('formato') != 'freoa-verifica-snapshot-1':
        raise ValueError('formato_invalido')
    if sm.get('versao_pacote') != m['pacote_versao']:
        raise ValueError('versao_coleta_divergente')
    if not isinstance(sm.get('capturas'), int) or sm['capturas'] < 1 or not (sm.get('obras') or sm.get('decisoes')):
        raise ValueError('snapshot_vazio')
    if (extraido / 'MANIFEST.sha256').read_text(encoding='utf-8').strip() != sha256(extraido / 'MANIFEST.json'):
        raise ValueError('manifesto_digest_divergente')
    erro = snapshot._verify_sums(extraido, sm)
    if erro:
        raise ValueError(erro)
    before = bateria.executar(extraido, manifesto=entrada / 'bateria.json', estrito=True, pos_instalacao=True)
    if before['status'] != 'ok':
        raise ValueError('S4_antes_instalacao: ' + json.dumps(before))
    home = trabalho / 'home'
    with Verifica(home) as svc:
        result = snapshot.install_snapshot(svc, arquivo, aceitar_nao_vinculado=True)
        if result['status'] != 'ok':
            raise ValueError('instalacao_recusada: ' + json.dumps(result))
    after = bateria.executar(home, manifesto=entrada / 'bateria.json', estrito=True, pos_instalacao=True)
    if after['status'] != 'ok':
        raise ValueError('S4_pos_instalacao: ' + json.dumps(after))
    (entrada / 'reverificacao.json').write_text(json.dumps({'snapshot_sha256': digest,
        'instalacao': result, 'antes': before, 'depois': after}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return digest


if __name__ == '__main__':
    print(validar(sys.argv[1], sys.argv[2]))
