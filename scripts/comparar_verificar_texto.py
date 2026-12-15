"""Diferencial offline, em processos isolados, do corpus fixo da issue 76."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from contextlib import contextmanager
import shutil
import uuid


@contextmanager
def home_temporario(parent):
    path = parent / ('home-' + uuid.uuid4().hex)
    path.mkdir()
    try:
        yield str(path)
    finally:
        shutil.rmtree(path)


def corpus():
    path = Path(__file__).resolve().parents[1] / 'tests/corpus_verificar_texto.py'
    spec = importlib.util.spec_from_file_location('corpus76', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def worker(arvore, saida, limite):
    sys.path.insert(0, str(arvore.resolve()))
    import socket
    from freoa_verifica.service import Verifica
    import freoa_verifica.service as service
    if not Path(service.__file__).resolve().is_relative_to(arvore.resolve()):
        raise RuntimeError('serviço importado fora da árvore solicitada')
    def negar(*a, **kw):
        raise AssertionError('rede proibida no diferencial')
    socket.socket.connect = negar
    socket.socket.connect_ex = negar
    socket.create_connection = negar
    socket.getaddrinfo = negar
    mod = corpus()
    textos = mod.gerar()
    if limite:
        textos = textos[:limite]
    with saida.open('w', encoding='utf-8', newline='\n') as stream:
        for cenario in ('A', 'B', 'C'):
            with home_temporario(saida.parent) as home:
                os.environ.update(FV_OFFLINE='1', FV_HOME=home)
                with Verifica(home=home) as svc:
                    if cenario != 'A':
                        mod.semear(svc)
                    ids = {r[0]: r[1] for r in svc.conn.execute('select id,sha256 from capture')}
                    ids.update({r[0]: ':'.join(map(str, r[1:])) for r in svc.conn.execute('select id,authority,kind,number,year from work')})
                    def normalizar(obj):
                        if isinstance(obj, dict):
                            return {k: normalizar(v) for k, v in obj.items()
                                    if k not in {'run_id', 'created_at', 'checked_at', 'criado_em'}}
                        if isinstance(obj, list):
                            return [normalizar(v) for v in obj]
                        return ids.get(obj, obj) if isinstance(obj, str) else obj
                    for i, texto in enumerate(textos):
                        out = svc.verificar_texto(texto, data='2026-12-01' if cenario == 'C' else None)
                        stream.write(json.dumps({'cenario': cenario, 'indice': i, 'texto': texto,
                                                 'resultado': normalizar(out)}, ensure_ascii=False, sort_keys=True) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--cabeca', type=Path)
    parser.add_argument('--saida', type=Path, required=True)
    parser.add_argument('--worker', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--limite', type=int, default=0, help='Somente controle do script; 0 executa corpus integral')
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.saida, args.limite)
        return 0
    if args.base is None or args.cabeca is None:
        parser.error('--base e --cabeca são obrigatórios')
    args.saida.mkdir(parents=True, exist_ok=True)
    for nome, arvore in (('base', args.base), ('cabeca', args.cabeca)):
        subprocess.run([sys.executable, '-X', 'utf8', str(Path(__file__).resolve()), '--worker', str(arvore.resolve()),  # noqa: S603 -- interpretador atual, argv sem shell
                        '--saida', str((args.saida / (nome + '.jsonl')).resolve()), '--limite', str(args.limite)],
                       cwd=arvore, check=True, env={**os.environ, 'FV_OFFLINE': '1'})
    from itertools import zip_longest
    divergencias = []
    with (args.saida / 'base.jsonl').open(encoding='utf-8') as a, (args.saida / 'cabeca.jsonl').open(encoding='utf-8') as b:
        for i, (antes, depois) in enumerate(zip_longest(a, b)):
            if antes != depois:
                divergencias.append({'linha': i + 1, 'base': json.loads(antes) if antes else None,
                                     'cabeca': json.loads(depois) if depois else None})
    resultado = {'hash_corpus': corpus().hash_corpus(), 'textos_por_cenario': args.limite or len(corpus().gerar()),
                 'divergencias': divergencias}
    (args.saida / 'resultado.json').write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: len(v) if k == 'divergencias' else v for k, v in resultado.items()}))
    return int(bool(divergencias))


if __name__ == '__main__':
    raise SystemExit(main())
