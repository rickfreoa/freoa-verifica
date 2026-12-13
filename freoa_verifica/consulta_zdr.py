"""Resource server OAuth ZDR, opt-in. Sem requisições externas ou persistência de tokens."""
from __future__ import annotations

import ctypes
import inspect
import json
import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import jwt
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings

from freoa_verifica.limites import MAX_CORPO_HTTP


@dataclass(frozen=True)
class Config:
    issuer: str
    resource: str
    public_key: str
    subjects: tuple[str, ...]
    scope: str

    @classmethod
    def ler(cls, path):
        try:
            d = json.loads(Path(path).read_text('utf-8'))
            for name in ('issuer', 'resource'):
                u = urlsplit(d[name])
                if u.scheme != 'https' or not u.hostname or u.username or u.query or u.fragment:
                    raise ValueError
            if urlsplit(d['resource']).path != '/mcp':
                raise ValueError
            subjects = d['subjects']
            if (not isinstance(subjects, list) or len(subjects) != 2 or
                    len(set(subjects)) != 2 or not all(isinstance(s, str) and s for s in subjects)):
                raise ValueError
            if not isinstance(d['scope'], str) or not d['scope'] or ' ' in d['scope']:
                raise ValueError
            key = Path(d['public_key']).read_text('ascii')
            from cryptography.hazmat.primitives.serialization import load_pem_public_key
            from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

            public = load_pem_public_key(key.encode('ascii'))
            if not isinstance(public, RSAPublicKey) or public.key_size < 2048:
                raise ValueError
            return cls(d['issuer'], d['resource'], key, tuple(subjects), d['scope'])
        except Exception:  # noqa: BLE001 — configuração falha fechada sem eco de valores
            raise ValueError('configuracao_oauth_invalida') from None


class Verificador:
    def __init__(self, config: Config):
        self.config = config

    async def verify_token(self, token: str) -> AccessToken | None:
        c = self.config
        try:
            if len(token) > 16384:
                return None
            claims = jwt.decode(token, c.public_key, algorithms=['RS256'], audience=c.resource,
                                issuer=c.issuer, options={'require': ['exp', 'iat', 'sub', 'iss', 'aud']})
            scopes = claims.get('scope', '').split()
            if claims['sub'] not in c.subjects or c.scope not in scopes:
                return None
            client = claims.get('client_id') or claims.get('azp')
            if not isinstance(client, str) or not client:
                return None
            return AccessToken(token=token, client_id=client, scopes=scopes,
                               expires_at=claims['exp'], subject=claims['sub'], resource=c.resource)
        except Exception:  # noqa: BLE001 — qualquer token inesperado é recusado sem log
            # Tokens/claims/exceções nunca entram em log ou mensagem diagnóstica.
            return None


class Fronteira:
    """Consulta apenas no corpo POST; rejeita query string sem ecoar conteúdo."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and (scope.get('query_string') or
                (scope['path'] == '/mcp' and scope['method'] != 'POST')):
            await send({'type': 'http.response.start', 'status': 400, 'headers': []})
            await send({'type': 'http.response.body', 'body': b'requisicao_recusada'})
            return
        if scope['type'] == 'http' and scope['method'] == 'POST':
            chunks = []
            size = 0
            while True:
                event = await receive()
                if event['type'] == 'http.disconnect':
                    return
                size += len(event.get('body', b''))
                if size > MAX_CORPO_HTTP:
                    await send({'type': 'http.response.start', 'status': 413, 'headers': []})
                    await send({'type': 'http.response.body', 'body': b'corpo_excessivo'})
                    return
                chunks.append(event.get('body', b''))
                if not event.get('more_body'):
                    break
            async def replay():
                if chunks:
                    body = b''.join(chunks)
                    chunks.clear()
                    return {'type': 'http.request', 'body': body, 'more_body': False}
                return await receive()
            await self.app(scope, replay, send)
            return
        await self.app(scope, receive, send)


def app_zdr(config: Config, home: str):
    from freoa_verifica.mcp_server import FastMCP, create_mcp
    from mcp.server.transport_security import TransportSecuritySettings

    # Antes da construção do serviço; padrão e stdio permanecem inalterados.
    os.environ.update(FV_READ_ONLY='1', FV_OFFLINE='1', FV_REGISTRO='sem_conteudo')
    logging.disable(logging.CRITICAL)
    host = urlsplit(config.resource).netloc
    security = TransportSecuritySettings(enable_dns_rebinding_protection=True,
                                        allowed_hosts=[host, '127.0.0.1:*', 'localhost:*'],
                                        allowed_origins=['https://' + host])
    auth_options = {}
    if 'validate_token_resource' in AuthSettings.model_fields:
        auth_options['validate_token_resource'] = True
    options = {
        'token_verifier': Verificador(config),
        'auth': AuthSettings(issuer_url=config.issuer,
                             resource_server_url=config.resource,
                             required_scopes=[config.scope], **auth_options)}
    transport = {'stateless_http': True, 'json_response': True, 'transport_security': security}
    if 'stateless_http' in inspect.signature(FastMCP).parameters:
        options.update(transport)
    # Somente leitura já impede os recibos de execução, inclusive seus HMACs.
    server = create_mcp(home=home, registro='sem_conteudo', _options=options,
                        _service_options={'temporarios_em_memoria': True})
    # SDK v1/v2: v2 recebe opções de transporte no método.
    http_options = {}
    if 'max_request_body_size' in inspect.signature(server.streamable_http_app).parameters:
        http_options = {**transport, 'max_request_body_size': MAX_CORPO_HTTP}
    return Fronteira(server.streamable_http_app(**http_options))


def impedir_dump():
    if sys.platform != 'linux':
        raise RuntimeError('ZDR de producao exige Linux com PR_SET_DUMPABLE')
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(4, 0, 0, 0, 0) != 0 or libc.prctl(3, 0, 0, 0, 0) != 0:
        raise RuntimeError('dumpable_nao_desativado')


def executar(path, *, home, host, port):
    import uvicorn

    if host != '127.0.0.1' or not home:
        raise ValueError('ZDR exige home explicito e proxy loopback')
    impedir_dump()
    app = app_zdr(Config.ler(path), home)
    uvicorn.run(app, host=host, port=port, access_log=False, log_config=None, proxy_headers=False)
