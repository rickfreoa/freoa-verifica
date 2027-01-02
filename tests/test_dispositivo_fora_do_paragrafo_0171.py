"""0171: HTML sintético inline; gerador local reproduz fechamentos deslocados."""
from dataclasses import asdict

import pytest

from freoa_verifica import derivados
from freoa_verifica.parsers import html_devices as hd
from freoa_verifica.parsers.planalto import parse_planalto
from freoa_verifica.verify import pode_negar
from tests.test_0091_cf_entrega import KEY, _html
from tests.test_0094_parser import _svc


def doc(body):
    return parse_planalto(_html(body))


def shape(document):
    return [(p.path, [(r.text, r.struck, [asdict(a) for a in r.annotations])
                     for r in p.redactions]) for p in document.provisions]


@pytest.mark.parametrize('tag', ['font', 'b', 'strong', 'i', 'em', 'u', 'small'])
@pytest.mark.parametrize('text,path', [
    ('§ 3º O disposto no § 6º aplica-se ao § 3º.', 'art22.par3'),
    ('Parágrafo único. O contrato produz efeitos.', 'art22.parunico'),
    ('XIV - aplicar a regra expressa.', 'art22.inc14'),
    ('a ) aplicar a regra expressa.', 'art22.ali-a'),
])
def test_reparo_paridade(tag, text, path):
    prefix = '<p>Art. 22 Cabe observar:</p>'
    body = text + ' (Incluído pela Lei nº 10.000, de 2001)'
    broken = doc(prefix + f'<{tag}><p><a name="alvo"></a></{tag}>{body}</p>')
    intact = doc(prefix + f'<{tag}><p><a name="alvo"></a>{body}</p></{tag}>')
    assert path in {p.path for p in broken.provisions}
    assert shape(broken) == shape(intact)


def test_sequencia_e_fontes_distintas():
    body = '<p>Art. 22 Cabe observar:</p>'
    for n in range(3, 10):
        body += f'<font><p><a name="art22§{n}"></a></font><font>§ {n}º Texto completo. (Incluído pela Lei nº 10.000, de 2001)</font></p>'
    parsed = doc(body)
    assert [p.path for p in parsed.provisions] == ['art22', *[f'art22.par{n}' for n in range(3, 10)]]
    assert all(p.redactions[0].annotations for p in parsed.provisions[1:])
    split = '<font><p></font><font>XIV - </font><font>aplicar a regra. (Incluído pela Lei nº 10.000, de 2001)</font></p>'
    parsed = doc('<p>Art. 39 Cabe:</p>' + split)
    assert parsed.provisions[-1].path == 'art39.inc14'
    assert parsed.provisions[-1].redactions[0].annotations


def test_dois_fechamentos_e_tachado_interno():
    prefix = '<p>Art. 155 Cabe:</p><p>§ 2º Cabe:</p><p>XII - Cabe:</p>'
    broken = '<em><b><p></b></em>h) aplicar a regra.</p>'
    intact = '<em><b><p>h) aplicar a regra.</p></b></em>'
    assert shape(doc(prefix + broken)) == shape(doc(prefix + intact))
    assert doc(prefix + broken).provisions[-1].path == 'art155.par2.inc12.ali-h'
    parsed = doc('<p>Art. 1 Cabe:</p><font><p></font><s>§ 1º Texto antigo.</s></p>')
    assert parsed.provisions[-1].path == 'art1.par1'
    assert parsed.provisions[-1].redactions[0].struck


@pytest.mark.parametrize('body', [
    '<font><p></font>§ 1º Um; § 2º Dois.</p>',
    '<p></p>§ 1º Texto; § 2º Outro.',
    '<p></p>§ 1º Texto;§ 2º Outro.',
    '<td>§ 1º Texto perdido.</td>', '<div>§ 1º Texto perdido.</div>',
    *[f'<{tag}><font><p></font>§ 1º Texto perdido.</p></{tag}>'
      for tag in ['s', 'strike', 'del', 'q', 'blockquote']],
    '<span style="text-decoration: line-through"><font><p></font>§ 1º Texto perdido.</p></span>',
    '<s><font><p></font></s>§ 1º Texto perdido.</p>',
    '<font><p></font><q>§ 1º Texto perdido.</q></p>',
])
def test_solto_marca_sem_recuperar(body):
    parsed = doc('<p>Art. 1 Cabe:</p>' + body)
    assert 'art1.par1' not in {p.path for p in parsed.provisions}
    marks = [i for i in parsed.issues if i.code == 'DISPOSITIVO_FORA_DA_ARVORE']
    assert marks and all(i.blocking_scope == 'provision' for i in marks)


def test_sem_artigo_e_remissao_minuscula():
    marks = [i for i in doc('<div>§ 1º Texto perdido.</div>').issues if i.code == 'DISPOSITIVO_FORA_DA_ARVORE']
    assert marks and marks[0].path is None and marks[0].blocking_scope == 'provision'
    parsed = doc('<p>Art. 1 Cabe:</p><div>art. 45 da Lei nº 9.</div>')
    assert not any(i.code == 'DISPOSITIVO_FORA_DA_ARVORE' for i in parsed.issues)


@pytest.mark.parametrize('label', ['a )', '<i>a </i>)'])
def test_alinea_espacada(label):
    prefix = '<p>Art. 1 Cabe:</p><p>I - Cabe:</p>'
    assert shape(doc(prefix + f'<p>{label} texto completo.</p>')) == shape(doc(prefix + '<p>a) texto completo.</p>'))


@pytest.mark.parametrize('text', ['(a ) texto', 'O texto a ) continua.'])
def test_alinea_fora_do_inicio(text):
    assert hd._classify_line(text) is None


@pytest.mark.parametrize('limit,extras,read,truncated', [
    (35, [111, 247], 35, False), (40, [400, 401], 35, True),
    (40, [400], 39, True), (247, [], 44, True),
])
def test_ancoras(limit, extras, read, truncated):
    body = ''.join(f'<a name="art{n}"></a>' for n in range(1, limit + 1))
    body += ''.join(f'<a name="art{n}p"></a>' for n in extras)
    body += ''.join(f'<p>Art. {n} Texto completo.</p>' for n in range(1, read + 1))
    assert any(i.code == 'TRUNCATED' for i in doc(body).issues) is truncated


def test_sem_html_fecha_truncated():
    assert any(i.code == 'TRUNCATED' for i in parse_planalto(b'<p>Art. 1 Texto.</p>').issues)


@pytest.mark.parametrize('body', [
    '<font><p></font>Art. 2 Texto completo.</p>',
    '<font><p></font>§ 1º Texto completo.',
    '<font><p></font>§ 1º Texto<div>bloco</div></p>',
    '<font><p>palavra</font>§ 1º Texto completo.</p>',
    '<font><p></font>“§ 1º Texto completo.</p>',
    '<font><p></font>§ 1º Ab. (Incluído pela Lei nº 10.000, de 2001)</p>',
    '<span><font><p></font></span>§ 1º Texto completo.</p>',
])
def test_limites_lexicos(body):
    assert hd._adiar_fechamentos_formatacao(body) == body


def test_sem_transformacao_quando_leitura_falha(monkeypatch):
    def falhar(self, data):
        raise ValueError('falha sintética')
    monkeypatch.setattr(hd._AdiamentoFormatacao, 'feed', falhar)
    body = '<font><p></font>§ 1º Texto completo.</p>'
    assert hd._adiar_fechamentos_formatacao(body) == body


def test_preserva_bytes_de_texto_e_tag():
    body = '<FONT><p>&nbsp;<a name="p"></a></FONT >§ 1º Texto &amp; inteiro.</p>'
    assert hd._adiar_fechamentos_formatacao(body) == (
        '<FONT><p>&nbsp;<a name="p"></a>§ 1º Texto &amp; inteiro.</p></FONT >')


def test_tachado_que_sobrevive_ao_paragrafo_anterior():
    body = '<p><span style="text-decoration:line-through">anterior</p><font><p></font>§ 1º Texto inteiro.</p>'
    assert hd._adiar_fechamentos_formatacao(body) == body


def test_cvm_sem_adiamento(monkeypatch):
    from freoa_verifica.connectors.cvm_normas import _parse_ato_html
    body = _html('<p>Art. 1 Cabe:</p><font><p></font>§ 1º Texto inteiro.</p>')
    antes = asdict(_parse_ato_html(body, base_url='https://example.invalid/cvm.htm'))
    def proibido(source):
        pytest.fail('adiamento fora do perfil Planalto')
    monkeypatch.setattr(hd, '_adiar_fechamentos_formatacao', proibido)
    assert asdict(_parse_ato_html(body, base_url='https://example.invalid/cvm.htm')) == antes


def test_fachada_reparo(tmp_path):
    svc, _ = _svc(tmp_path, '<p>Art. 22 Cabe:</p><font><p></font>§ 3º O contrato produz efeitos.</p>'
                 '<p>Art. 23 Disposição final.</p>')
    try:
        out = svc.verificar_citacao('art. 22, § 3º da Lei 9.999/2000', trecho='O contrato produz efeitos.')
        assert out['text']['status'] == 'verified'
        assert out['identity']['status'] == 'verified'
    finally:
        svc.close()


@pytest.mark.parametrize('tag', ['td', 'div'])
def test_fachada_solto(tmp_path, tag):
    svc, _ = _svc(tmp_path, f'<p>Art. 1 Cabe:</p><{tag}>§ 1º Texto perdido.</{tag}>')
    try:
        assert pode_negar(svc._resolve(KEY), 'art1.par1') == 'ESTRUTURA_INCOMPLETA'
        out = svc.verificar_citacao('art. 1, § 1º da Lei 9.999/2000', trecho='Texto perdido.')
        assert out['text']['status'] not in {'verified', 'not_found'}
        assert out['identity']['status'] not in {'verified', 'not_found'}
    finally:
        svc.close()


def test_derivados_14_exigem_reconstrucao(tmp_path):
    svc, _ = _svc(tmp_path, '<p>Art. 1 Texto completo.</p>')
    try:
        derivados.definir(svc.conn, 14)
        svc.conn.commit()
        assert svc.obter_dispositivo(citacao='art. 1 da Lei 9.999/2000')['reason_code'] == 'ACERVO_DESATUALIZADO'
        assert svc.reconstruir_acervo()['status'] == 'ok'
        assert derivados.versao(svc.conn) == 15
    finally:
        svc.close()
