"""0161: capturas reais; sintéticos locais testam os limites, sem rede."""
import copy
import hashlib
import json
import os
from html import escape
from pathlib import Path
from types import SimpleNamespace

import pytest

from freoa_verifica.aliases import WorkKey
from freoa_verifica.identity import IdentityMismatch, declared_identity, validate_identity
from freoa_verifica.parsers.planalto import parse_planalto
from freoa_verifica.service import Verifica
from freoa_verifica import carga
from freoa_verifica.vigencia_planalto import Indicio, extrair_revogacao
from tests.test_importacao_navegador_0098 import importar

CAB = 'Presidência da República Casa Civil Secretaria Especial para Assuntos Jurídicos'
CASOS = [('14711', 2023, '2023-10-30'), ('14801', 2024, '2024-01-09')]


@pytest.fixture(params=CASOS, ids=['14711', '14801'])
def real(request):
    numero, ano, data = request.param
    nome = f'planalto_lei_{numero}_{ano}_0098'
    # Permite o RED anterior à admissão offline, sem copiar/editar a captura.
    externo = os.environ.get('FV_0161_CAPTURAS')
    pasta = Path(externo) if externo else Path(__file__).parent / 'fixtures' / 'planalto'
    sufixo = '.recibo.json' if externo else '.captura.json'
    meta = json.loads((pasta / (nome + sufixo)).read_text('utf-8'))
    if not externo:
        meta = meta['importacao_offline']['recibo_original']
    corpo = (pasta / (nome + '.html')).read_bytes()
    assert hashlib.sha256(corpo).hexdigest() == meta['sha256']
    return WorkKey('federal', 'lei', numero, ano), data, meta, corpo


def test_identidade_real(real):
    key, data, meta, corpo = real
    doc = parse_planalto(corpo, base_url=meta['url'])
    assert declared_identity(doc) == (key, data), repr(doc.title)
    assert validate_identity(key, doc, data) == key


def test_outra_lei(real):
    key, _, _, corpo = real
    with pytest.raises(IdentityMismatch):
        validate_identity(WorkKey('federal', 'lei', '99999', key.year), parse_planalto(corpo))


@pytest.mark.parametrize('linhas', [
    [CAB, 'Vide Lei nº 14.711, de 30 de outubro de 2023'],
    [CAB, 'Esta página trata da Lei nº 14.711, de 30 de outubro de 2023'],
    [CAB, 'LEI Nº 14.711'],
    [CAB, 'LEI Nº 14.711, DE 30', 'DE OUTUBRO DE 2023'],
    [CAB.replace('Especial', 'Geral'), 'LEI Nº 14.711, DE 30 DE OUTUBRO DE 2023'],
    [CAB + ' Extra', 'LEI Nº 14.711, DE 30 DE OUTUBRO DE 2023'],
    [CAB + ' ' + CAB, 'LEI Nº 14.711, DE 30 DE OUTUBRO DE 2023'],
])
def test_recusa_sinteticos(linhas):
    body = '<html><body>' + ''.join(f'<p>{escape(t)}</p>' for t in linhas)
    doc = parse_planalto(body + '<p>Art. 1º Texto.</p></body></html>')
    assert declared_identity(doc) == (None, None)
    assert validate_identity(WorkKey('federal', 'lei', '14711', 2023), doc) is None


def test_importacao(real, tmp_path):
    _, _, meta, corpo = real
    assert importar(tmp_path, meta, corpo).sha256 == meta['sha256']


@pytest.mark.parametrize('caso', ['terceira_url', 'url_final', 'corpo'])
def test_importacao_recusa(real, tmp_path, caso):
    _, _, original, corpo = real
    meta = copy.deepcopy(original)
    motivo = 'recibo_corpo_divergente'
    if caso == 'terceira_url':
        meta['url'] = meta['url'].replace('.htm', '0.htm')
        motivo = 'url_fora_da_lista_0148'
    elif caso == 'url_final':
        meta['url_final'] += '?divergente'
    else:
        corpo += b'x'
    with pytest.raises(ValueError, match=motivo):
        importar(tmp_path, meta, corpo)


def test_vigencia_real(real):
    key, _, meta, corpo = real
    res = extrair_revogacao(corpo, capture_id='real', url=meta['url'], ano_captura=2026)
    if key.number == '14711':
        assert res is None  # "Vigência" não declara revogação nem vigência atual.
    else:
        assert isinstance(res, Indicio)
        assert res.trecho == 'Vigência encerrada'  # nota remete à MP, não prova revogação da lei.


def test_captura_e_conferencia(real, tmp_path, monkeypatch):
    from freoa_verifica.transport import Response
    from freoa_verifica import politica_captura

    key, data, meta, corpo = real
    monkeypatch.setenv('FV_HOME', str(tmp_path))
    monkeypatch.setenv('FV_OFFLINE', '0')
    monkeypatch.delenv('FV_READ_ONLY', raising=False)
    monkeypatch.setattr(politica_captura, 'exigir_planalto_0098', lambda _: None)
    resp = Response(meta['url'], meta['url_final'], 200, meta['cabecalhos'], corpo,
                    meta['sha256'], meta['capturado_em'], [], 'text/html', content_type='text/html',
                    navegador_automatizado=meta['navegador_automatizado'], padrao_da_fonte='planalto')
    fake = SimpleNamespace(resolve=lambda _: SimpleNamespace(title='captura real'),
                           fetch=lambda _: resp,
                           parse=lambda r: parse_planalto(r.body, base_url=r.url))
    with Verifica(tmp_path) as svc:
        monkeypatch.setattr(svc, '_get', lambda _: fake)
        svc.conn.execute('INSERT INTO indice_federal(urn, especie, numero, ano, data, prioridade) VALUES (?,?,?,?,?,0)',
                         (f'urn:lex:br:federal:lei:{data};{key.number}', 'lei', key.number, key.year, data))
        svc.conn.commit()
        rw = svc._capture_work(key, data, fonte='planalto', rota_0098=True)
        item = next(i for i in carga._itens(svc.conn) if i.numero == key.number)
        assert carga._conferir(svc.conn, svc.home, item, rw.capture_id) is None
        carga._marcar(svc.conn, item, rw.capture_id)
        assert svc.conn.execute('SELECT capture_id FROM indice_federal WHERE numero=?',
                                (key.number,)).fetchone()[0] == rw.capture_id
        assert svc.conn.execute('SELECT count(*) FROM carga_retencao').fetchone()[0] == 0


@pytest.mark.parametrize('cabecalhos', [[CAB], ['Presidência da República', 'Casa Civil',
                                               'Secretaria Especial para Assuntos Jurídicos']])
def test_vigencia_literal_atestado(cabecalhos):
    from tests.test_vigencia_planalto import pagina, extrair
    from freoa_verifica.vigencia_planalto import Evidencia

    antes = ''.join(f'<p>{c}</p>' for c in cabecalhos)
    assert isinstance(extrair(pagina(antes=antes)), Evidencia)


@pytest.mark.parametrize('cabecalho', [CAB + ' Extra', CAB.replace('Especial', 'Geral'), CAB + ' ' + CAB])
def test_vigencia_cabecalho_desconhecido(cabecalho):
    from tests.test_vigencia_planalto import pagina, extrair

    assert isinstance(extrair(pagina(antes=f'<p>{cabecalho}</p>')), Indicio)


def test_modelo_rc3_compativel(tmp_path):
    from tests.test_identidade_modelo_persistido import _persistir, _citacao

    with Verifica(tmp_path) as svc:
        _persistir(svc, 'planalto', '1.2.14')
    with Verifica(tmp_path) as svc:
        result = svc.verificar_citacao(_citacao('planalto'), trecho='A regra permanece.')
        assert result['identity']['status'] == 'verified'
