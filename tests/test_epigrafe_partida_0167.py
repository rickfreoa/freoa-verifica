"""0167: capturas reais e sequências sintéticas locais para testar os limites."""
from datetime import datetime, timezone
from itertools import permutations

import pytest

from freoa_verifica.aliases import WorkKey
from freoa_verifica.identity import IdentityMismatch, declared_identity, epigrafe_propria, validate_identity
from freoa_verifica.parsers.planalto import PARSER_VERSION, parse_planalto
from freoa_verifica.service import Verifica
from tests.test_capturas_0166 import CASOS, norma, par

PECAS = ['Presidência da República', 'Casa Civil', 'Subchefia para Assuntos Jurídicos']
ATO = 'LEI Nº 12.431, DE 24 DE JUNHO DE 2011'
REAIS = [('12431', 2011, '2011-06-24'), ('12846', 2013, '2013-08-01'),
         ('12973', 2014, '2014-05-13')]


@pytest.mark.parametrize('numero,ano,data', REAIS)
def test_identidade_real(numero, ano, data):
    chave = f'planalto_lei_{numero}_{ano}_0098'
    doc = parse_planalto(par(chave)[1])
    key = WorkKey('federal', 'lei', numero, ano)
    assert norma(doc.title) == CASOS[chave]
    assert declared_identity(doc) == (key, data)
    assert validate_identity(key, doc, data) == key
    for outra in [WorkKey('federal', 'lei', '99999', ano), WorkKey('federal', 'lei', numero, ano + 1)]:
        with pytest.raises(IdentityMismatch):
            validate_identity(outra, doc)


@pytest.mark.parametrize('pecas', [PECAS,
    [PECAS[0], 'Secretaria-Geral', PECAS[2]],
    [PECAS[0], PECAS[1], 'Secretaria Especial para Assuntos Jurídicos'],
    ['PRESIDENCIA DA REPUBLICA', 'Casa Civil', 'Subchefia para Assuntos Juridicos'],
])
@pytest.mark.parametrize('vazios', [[], ['', '  ']])
def test_partido_admitido(pecas, vazios):
    assert epigrafe_propria([*vazios, *pecas, *vazios, ATO], exigir_data=True) == ATO


RECUSAS = [
    [PECAS[0], ATO], [*PECAS[:2], ATO], [PECAS[1], ATO],
    [*PECAS[:2], 'Subchefia para Assuntos', ATO],
    [PECAS[0], '', *PECAS[1:], ATO],
    [*PECAS[:2], ' ', PECAS[2], ATO],
    [PECAS[0], 'Estranho', *PECAS[1:], ATO],
    [*PECAS[:2], 'Estranho', PECAS[2], ATO],
    [*PECAS, 'Texto qualquer'], [*PECAS, 'Altera a Lei nº 12.431, de 24 de junho de 2011'],
    [*PECAS, 'LEI Nº 12.431'],
    [' '.join(PECAS), *PECAS, ATO], [*PECAS, *PECAS, ATO],
    [*PECAS, ' '.join(PECAS), ATO],
    ['COMISSÃO DE VALORES', 'MOBILIÁRIOS', ATO],
    ['COMISSÃO', 'DE VALORES', 'MOBILIÁRIOS', ATO],
    [PECAS[0], PECAS[1], PECAS[2] + ' ' + ATO],
    [' '.join(PECAS[:2]), PECAS[2], ATO],
    [PECAS[0], PECAS[1], 'Subchefia', 'para Assuntos Jurídicos', ATO],
    *[[*p, ATO] for p in permutations(PECAS) if list(p) != PECAS],
    *[[*PECAS[:i], PECAS[i], *PECAS[i:], ATO] for i in range(3)],
]


@pytest.mark.parametrize('linhas', RECUSAS)
def test_recusa(linhas):
    assert epigrafe_propria(linhas, exigir_data=True) == ''


def test_exigir_data_permanece_opcional():
    assert epigrafe_propria([*PECAS, 'LEI Nº 12.431']) == 'LEI Nº 12.431'


def test_versao():
    assert PARSER_VERSION == '1.2.17'


def test_modelo_1215_reaberto_sem_reprocessamento(tmp_path, monkeypatch):
    from tests.test_identidade_modelo_persistido import _persistir, _citacao
    from freoa_verifica.parsers import planalto

    with Verifica(tmp_path) as svc:
        key, _ = _persistir(svc, 'planalto', '1.2.15')

    def proibido(*args, **kwargs):
        pytest.fail('modelo compatível não deve ser reprocessado')

    monkeypatch.setattr(planalto, 'parse_planalto', proibido)
    with Verifica(tmp_path) as svc:
        result = svc.verificar_citacao(_citacao('planalto'), trecho='A regra permanece.')
        assert result['identity']['status'] == 'verified'
        assert svc._resolve(key).document.parser_version == '1.2.15'


@pytest.mark.parametrize('chave', CASOS)
def test_sinais_sem_revogacao_por_silencio(chave):
    from freoa_verifica.vigencia_planalto import Evidencia, extrair_revogacao

    meta, corpo = par(chave)
    res = extrair_revogacao(corpo, capture_id='0166', url=meta['importacao_offline']['recibo_original']['url'],
                           ano_captura=2026)
    assert not isinstance(res, Evidencia)


@pytest.mark.parametrize('data,liberada', [
    ('2026-12-28T03:46:28Z', True), ('2026-12-28T11:59:59Z', True),
    ('2026-12-28T12:00:00Z', False), ('2026-12-28T12:00:01Z', False),
    ('2026-12-28T09:00:00-03:00', False),
])
def test_corte(tmp_path, data, liberada):
    from freoa_verifica.carga import liberar_retencoes_identidade
    from tests.test_0162_liberacao_retencao_identidade import reter, registros

    with Verifica(tmp_path) as svc:
        urns = reter(svc, data=data)
        res = liberar_retencoes_identidade(svc.conn, svc.home, '0167',
                                          agora=datetime(2026, 12, 29, tzinfo=timezone.utc))
        assert list(res) == (urns if liberada else [])
        assert len(registros(svc)) == (len(urns) if liberada else 0)
        assert svc.conn.execute('SELECT count(*) FROM carga_retencao').fetchone()[0] == (0 if liberada else len(urns))


# Derivações sintéticas em memória das capturas reais; nenhuma fixture é regravada.
RECUSAS_PARSER = {
    'paragrafo_vazio': (r'</h2>', '</h2><p> </p>'),
    'paragrafo_com_texto': (r'</h2>', '</h2><p>Estranho</p>'),
    'div_com_texto': (r'</h2>', '</h2><div>Secretaria</div>'),
    'pedaco_repetido': (r'(<h2>\s*Casa Civil\s*</h2>)', r'\1\1'),
    'fora_de_ordem': (
        r'Casa Civil(\s*</h2>\s*<h3>\s*)(Subchefia para Assuntos Jurídicos)',
        r'\2\1Casa Civil',
    ),
    'sequencia_incompleta': (r'<h3>\s*Subchefia para Assuntos Jurídicos\s*</h3>', ''),
}


def _mutar_captura(corpo, padrao, substituto):
    import re

    novo, quantidade = re.subn(padrao.encode('cp1252'), substituto.encode('cp1252'), corpo, count=1)
    assert quantidade == 1
    assert novo != corpo
    return novo


@pytest.mark.parametrize('chave', CASOS)
@pytest.mark.parametrize('mutacao', RECUSAS_PARSER)
def test_parser_recusa_pedacos_invalidos(chave, mutacao):
    corpo = _mutar_captura(par(chave)[1], *RECUSAS_PARSER[mutacao])
    assert declared_identity(parse_planalto(corpo)) == (None, None)


@pytest.mark.parametrize('numero,ano,data', REAIS)
@pytest.mark.parametrize('bloco', ['<h4> </h4>', '<br><br>', '<div></div>', ' \n\t '],
                         ids=['h4_vazio', 'br', 'div_vazio', 'espacos'])
def test_parser_descarta_bloco_sem_texto(numero, ano, data, bloco):
    corpo = par(f'planalto_lei_{numero}_{ano}_0098')[1]
    original = parse_planalto(corpo)
    doc = parse_planalto(_mutar_captura(corpo, r'</h2>', '</h2>' + bloco))
    key = WorkKey('federal', 'lei', numero, ano)
    assert declared_identity(doc) == declared_identity(original) == (key, data)
    assert validate_identity(key, doc, data) == key
    for outra in [WorkKey('federal', 'lei', '99999', ano), WorkKey('federal', 'lei', numero, ano + 1)]:
        with pytest.raises(IdentityMismatch):
            validate_identity(outra, doc)


@pytest.mark.parametrize('numero,ano,data', REAIS)
def test_parser_numero_mutado_nao_confirma_original(numero, ano, data):
    corpo = par(f'planalto_lei_{numero}_{ano}_0098')[1]
    doc = parse_planalto(_mutar_captura(corpo, r'(LEI Nº 12\.)\d', r'\g<1>0'))
    key_mutada = WorkKey('federal', 'lei', numero[:2] + '0' + numero[3:], ano)
    original = WorkKey('federal', 'lei', numero, ano)
    assert key_mutada != original
    assert declared_identity(doc) == (key_mutada, data)
    assert validate_identity(key_mutada, doc, data) == key_mutada
    with pytest.raises(IdentityMismatch):
        validate_identity(original, doc)
