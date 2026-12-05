# Falhas na execu??o ampliada

## tests.test_0091a_revalidacao::test_agendar_monta_comando_windows_e_linux

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_agendar_mon6fcce8f5f21c4e73')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001C33ADAF290>

    def test_agendar_monta_comando_windows_e_linux(tmp_path, monkeypatch):
        from freoa_verifica import acervo_manutencao as agenda
    
        chamadas: list[list[str]] = []
        agenda.definir_executar_sistema(lambda cmd: chamadas.append(cmd) or (0, "ok", ""))
        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setattr(agenda, "caminho_fv", lambda: Path(r"C:\venv\Scripts\fv.exe"))
        agenda.agendar_instalar(tmp_path, "05:43")
        assert chamadas and chamadas[0][0] == "schtasks"
        xml_tarefa = Path(chamadas[0][chamadas[0].index("/XML") + 1]).read_text(encoding="utf-16")
        assert "/RU" not in chamadas[0] and "--home" in xml_tarefa and "<StartWhenAvailable>true" in xml_tarefa
        chamadas.clear()
        monkeypatch.setattr(sys, "platform", "linux")
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            monkeypatch.setattr(os, "geteuid", lambda: 1000)  # 0092 recusa root; a sessão de teste pode ser root
        monkeypatch.setattr(agenda.Path, "home", classmethod(lambda cls: tmp_path))  # nunca o ~/.config real
        agenda.agendar_instalar(tmp_path, "06:00")
>       assert (tmp_path / ".config" / "systemd" / "user" / "fv-manter.timer").is_file()
E       AssertionError: assert False
E        +  where False = is_file()
E        +    where is_file = ((((WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_agendar_mon6fcce8f5f21c4e73') / '.config') / 'systemd') / 'user') / 'fv-manter.timer').is_file

tests\test_0091a_revalidacao.py:252: AssertionError
```

## tests.test_0092_manutencao::test_stderr_informativo_do_systemd_nao_e_erro

```text
linux = ([], {'systemctl --user': (0, '', "Created symlink '/home/ana/.config/systemd/user/timers.target.wants/x'.")})
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_stderr_infof21b7ef1ef3d4d33')

    def test_stderr_informativo_do_systemd_nao_e_erro(linux, tmp_path):
        _, respostas = linux
        respostas["systemctl --user"] = (0, "", "Created symlink '/home/ana/.config/systemd/user/timers.target.wants/x'.")
        r = agenda.agendar_instalar(tmp_path / "h", "05:43")
>       assert r["status"] == "ok" and r["erro"] == "" and "Created symlink" in r["detalhe"]
E       AssertionError: assert ('erro' == 'ok'
E         
E         - ok
E         + erro)

tests\test_0092_manutencao.py:77: AssertionError
```

## tests.test_0092_manutencao::test_linger_ligado_quando_permitido

```text
linux = ([], {'loginctl show-user': (0, 'no\n', '')})
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_linger_ligaa5ed0f455f12492e')

    def test_linger_ligado_quando_permitido(linux, tmp_path):
        chamadas, respostas = linux
        respostas["loginctl show-user"] = (0, "no\n", "")
        r = agenda.agendar_instalar(tmp_path / "h", "05:43")
>       assert r["linger"] is True and "aviso" not in r
               ^^^^^^^^^^^
E       KeyError: 'linger'

tests\test_0092_manutencao.py:84: KeyError
```

## tests.test_0092_manutencao::test_linger_recusado_vira_aviso_sem_falhar

```text
linux = ([], {'loginctl show-user': (0, 'no\n', ''), 'loginctl enable-linger': (1, '', 'Access denied')})
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_linger_recue6867a93563f4c4c')

    def test_linger_recusado_vira_aviso_sem_falhar(linux, tmp_path):
        _, respostas = linux
        respostas["loginctl show-user"] = (0, "no\n", "")
        respostas["loginctl enable-linger"] = (1, "", "Access denied")
        r = agenda.agendar_instalar(tmp_path / "h", "05:43")
>       assert r["status"] == "ok" and r["linger"] is False
E       AssertionError: assert ('erro' == 'ok'
E         
E         - ok
E         + erro)

tests\test_0092_manutencao.py:93: AssertionError
```

## tests.test_0092_manutencao::test_linger_ja_ligado_nao_tenta_de_novo

```text
linux = ([], {'loginctl show-user': (0, 'yes\n', '')})
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_linger_ja_lfb047b95778a47dc')

    def test_linger_ja_ligado_nao_tenta_de_novo(linux, tmp_path):
        chamadas, respostas = linux
        respostas["loginctl show-user"] = (0, "yes\n", "")
>       assert agenda.agendar_instalar(tmp_path / "h", "05:43")["linger"] is True
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 'linger'

tests\test_0092_manutencao.py:100: KeyError
```

## tests.test_0092_manutencao::test_excecao_no_loginctl_vira_aviso_e_preserva_o_timer

```text
linux = ([], {})
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_excecao_no_dc5c8961a697405c')

    def test_excecao_no_loginctl_vira_aviso_e_preserva_o_timer(linux, tmp_path):
        """Achado 4: PermissionError no loginctl transformava agendamento instalado em erro."""
        chamadas, _ = linux
    
        def executar(cmd, entrada=None):
            chamadas.append(cmd)
            if cmd[0] == "loginctl":
                raise PermissionError("negado")
            return 0, "", ""
    
        agenda.definir_executar_sistema(executar)
        r = agenda.agendar_instalar(tmp_path / "h", "05:43")
>       assert r["status"] == "ok" and r["linger"] is False and "PermissionError" in r["aviso"]
E       AssertionError: assert ('erro' == 'ok'
E         
E         - ok
E         + erro)

tests\test_0092_manutencao.py:243: AssertionError
```

## tests.test_0092_agendamento::test_macos_launchagent_valido_e_carregado_no_dominio_do_usuario

```text
chamadas = ([], {})
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001C33AC7F540>
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_macos_launcdd1156ee76404232')

    def test_macos_launchagent_valido_e_carregado_no_dominio_do_usuario(chamadas, monkeypatch, tmp_path):
        registro, _ = chamadas
        monkeypatch.setattr(sys, "platform", "darwin")
        monkeypatch.setattr(agenda, "_uid", lambda: 501)
        home = tmp_path / "home com espaço"
        r = agenda.agendar_instalar(home, "05:43")
>       assert r["status"] == "ok" and r["mecanismo"] == "launchd"
E       AssertionError: assert ('erro' == 'ok'
E         
E         - ok
E         + erro)

tests\test_0092_agendamento.py:41: AssertionError
```

## tests.test_0092_agendamento::test_linux_sem_systemd_de_usuario_cai_no_crontab_preservando_linhas_alheias

```text
chamadas = ([], {'systemctl --user': (1, '', 'Failed to connect to bus'), 'crontab -l': (0, '0 1 * * * backup\n5 */2 * * * velho # freoa-verifica: fv acervo manter (decisao 0092)\n', '')})
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001C33AC7CD00>
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_linux_sem_sb2ad773c79a44744')

    def test_linux_sem_systemd_de_usuario_cai_no_crontab_preservando_linhas_alheias(chamadas, monkeypatch, tmp_path):
        registro, respostas = chamadas
        monkeypatch.setattr(sys, "platform", "linux")
        respostas["systemctl --user"] = (1, "", "Failed to connect to bus")
        respostas["crontab -l"] = (0, f"0 1 * * * backup\n5 */2 * * * velho {agenda.MARCA_CRON}\n", "")
        r = agenda.agendar_instalar(tmp_path / "h", "05:43")
>       assert r["status"] == "ok" and r["mecanismo"] == "cron" and "bus" in r["erro_systemd"]
E       AssertionError: assert ('erro' == 'ok'
E         
E         - ok
E         + erro)

tests\test_0092_agendamento.py:69: AssertionError
```

## tests.test_0092_agendamento::test_linux_com_systemd_nao_toca_no_crontab

```text
chamadas = ([], {})
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001C33AC7C1A0>
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_linux_com_s0384980f56cf4583')

    def test_linux_com_systemd_nao_toca_no_crontab(chamadas, monkeypatch, tmp_path):
        registro, _ = chamadas
        monkeypatch.setattr(sys, "platform", "linux")
        r = agenda.agendar_instalar(tmp_path / "h", "05:43")
>       assert r["mecanismo"] == "systemd"
               ^^^^^^^^^^^^^^
E       KeyError: 'mecanismo'

tests\test_0092_agendamento.py:82: KeyError
```

## tests.test_0092_agendamento::test_sem_crontab_comprovado_e_tabela_vazia

```text
chamadas = ([], {'systemctl --user': (1, '', 'Failed to connect to bus'), 'crontab -l': (1, '', 'no crontab for usuario')})
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001C33AC75320>
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_sem_crontabb315280ea0174dda')

    def test_sem_crontab_comprovado_e_tabela_vazia(chamadas, monkeypatch, tmp_path):
        registro, respostas = chamadas
        monkeypatch.setattr(sys, "platform", "linux")
        respostas["systemctl --user"] = (1, "", "Failed to connect to bus")
        respostas["crontab -l"] = (1, "", "no crontab for usuario")
>       assert agenda.agendar_instalar(tmp_path / "h", "05:43")["status"] == "ok"
E       AssertionError: assert 'erro' == 'ok'
E         
E         - ok
E         + erro

tests\test_0092_agendamento.py:116: AssertionError
```

## tests.test_0092_agendamento::test_remover_com_unidade_presente_e_disable_falho_nao_declara_sucesso

```text
chamadas = ([(['crontab', '-l'], None)], {'systemctl --user': (1, '', 'falhou'), 'crontab -l': (1, '', 'no crontab for usuario')})
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001C33AC74050>
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_remover_com055701e2cae44ef9')

    def test_remover_com_unidade_presente_e_disable_falho_nao_declara_sucesso(chamadas, monkeypatch, tmp_path):
        _, respostas = chamadas
        monkeypatch.setattr(sys, "platform", "linux")
        agenda.agendar_instalar(tmp_path / "h", "05:43")  # cria as unidades
        respostas["systemctl --user"] = (1, "", "falhou")
        respostas["crontab -l"] = (1, "", "no crontab for usuario")
        r = agenda.agendar_remover()
>       assert r["status"] == "erro" and r["systemd"] is True
E       AssertionError: assert ('ok' == 'erro'
E         
E         - erro
E         + ok)

tests\test_0092_agendamento.py:209: AssertionError
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[br]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif4765bf45348c4c12')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD842FE580>
caso = 'br'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif4765bf45348c4c12/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif4765bf45348c4c12')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[zstd]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codiffa89edebeb9c497d')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD8952D6A0>
caso = 'zstd'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codiffa89edebeb9c497d/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codiffa89edebeb9c497d')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[campo_malformado]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifd429eeaf6ea44f8a')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C72900>
caso = 'campo_malformado'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifd429eeaf6ea44f8a/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifd429eeaf6ea44f8a')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[cl_duplicado]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifbc50b70f0a7c412a')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C72B30>
caso = 'cl_duplicado'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifbc50b70f0a7c412a/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifbc50b70f0a7c412a')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[cl_conflitante]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif06693cd999d74432')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C72970>
caso = 'cl_conflitante'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif06693cd999d74432/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif06693cd999d74432')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[cl_te]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif33aebb8b99f94edd')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C73380>
caso = 'cl_te'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif33aebb8b99f94edd/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif33aebb8b99f94edd')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[chunk_malformado]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif056a697ef9ff470c')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C73690>
caso = 'chunk_malformado'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif056a697ef9ff470c/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif056a697ef9ff470c')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[chunk_truncado]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codife0db73acc65d4aab')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C73770>
caso = 'chunk_truncado'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codife0db73acc65d4aab/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codife0db73acc65d4aab')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[cl_truncado]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codife6e6e16f12834d0a')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C71C50>
caso = 'cl_truncado'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codife6e6e16f12834d0a/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codife6e6e16f12834d0a')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[cl_acima_limite]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif576896d97cd14290')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD8973DB00>
caso = 'cl_acima_limite'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif576896d97cd14290/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codif576896d97cd14290')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_codificacoes_e_framing_reais[vazio]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifec194db191af404b')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C72B30>
caso = 'vazio'

    @pytest.mark.parametrize("caso", ["br", "zstd", *FRAMING])
    def test_item1_codificacoes_e_framing_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(tmp_path, monkeypatch, spki=spki, caso=caso) as (
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                ad,
                _,
                vigia,
            ):

tests\test_assistida_0089_navegador_cenarios.py:47: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifec194db191af404b/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_codifec194db191af404b')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_confrontos_finais_fetch_xhr_reais[fetch_identity]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confreab6cd5c395c4cd7')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD8979B150>
caso = 'fetch_identity'

    @pytest.mark.parametrize(
        "caso", ["fetch_identity", "fetch_gzip", "xhr_identity", "xhr_gzip"]
    )
    def test_item1_confrontos_finais_fetch_xhr_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:107: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confreab6cd5c395c4cd7/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confreab6cd5c395c4cd7')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_confrontos_finais_fetch_xhr_reais[fetch_gzip]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confr9f55e660778245ec')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD8979A040>
caso = 'fetch_gzip'

    @pytest.mark.parametrize(
        "caso", ["fetch_identity", "fetch_gzip", "xhr_identity", "xhr_gzip"]
    )
    def test_item1_confrontos_finais_fetch_xhr_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:107: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confr9f55e660778245ec/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confr9f55e660778245ec')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_sondas::test_cli_url_fora_da_allowlist_sai_com_erro_sem_rede

```text
envios = []
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_cli_url_for67b80287313143d1')
capsys = <_pytest.capture.CaptureFixture object at 0x000001C33D53A2D0>

    @pytest.mark.repositorio
    def test_cli_url_fora_da_allowlist_sai_com_erro_sem_rede(envios, tmp_path, capsys):
        cli = _cli()
>       rc = cli.main(["--fonte-sonda", "tjac", "--sonda", "--saida", str(tmp_path / "s"), "--chave", "x",
                       "--url", "https://esaj.tjsp.jus.br/cjsg/"])

tests\test_sondas.py:354: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_cli_grava_registro_da_sonda

```text
envios = []
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_cli_grava_r2aed1ab15adf4cd8')

    @pytest.mark.repositorio
    def test_cli_grava_registro_da_sonda(envios, tmp_path):
        cli = _cli()
        url = next(_urls_validas(FONTES_SONDA["tjmg"]))
>       assert cli.main(["--fonte-sonda", "tjmg", "--sonda", "--saida", str(tmp_path / "s"), "--chave", "k",
                         "--url", url, "--user-agent", "identificado"]) == 0

tests\test_sondas.py:363: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_confrontos_finais_fetch_xhr_reais[xhr_identity]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confr61a828e810b64449')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD8979B620>
caso = 'xhr_identity'

    @pytest.mark.parametrize(
        "caso", ["fetch_identity", "fetch_gzip", "xhr_identity", "xhr_gzip"]
    )
    def test_item1_confrontos_finais_fetch_xhr_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:107: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confr61a828e810b64449/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confr61a828e810b64449')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_sondas::test_cli_recusa_host_b_sem_flag_e_registra_com_flag

```text
envios = []
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_cli_recusa_b9122d3ba67b449f')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0D215230>

    @pytest.mark.repositorio
    def test_cli_recusa_host_b_sem_flag_e_registra_com_flag(envios, tmp_path, capsys):
        cli = _cli()
        saida = str(tmp_path / "s")
        argv = ["--fonte-sonda", "tjal", "--sonda", "--saida", saida, "--chave", "k", "--url", _url_b("tjal", "www2.tjal.jus.br")]
>       assert cli.main(argv) == 2 and envios == [] and "nível B" in capsys.readouterr().err
               ^^^^^^^^^^^^^^

tests\test_sondas.py:864: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_cli_recusa_sobrescrita_com_erro

```text
envios = []
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_cli_recusa_223e28ca2a1b45d9')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0BEA1F90>

    @pytest.mark.repositorio
    def test_cli_recusa_sobrescrita_com_erro(envios, tmp_path, capsys):
        cli = _cli()
        argv = ["--fonte-sonda", "tjac", "--sonda", "--saida", str(tmp_path / "s"), "--chave", "k",
                "--url", next(_urls_validas(FONTES_SONDA["tjac"]))]
>       assert cli.main(argv) == 0
               ^^^^^^^^^^^^^^

tests\test_sondas.py:932: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_senado_api_recusa_alias_sem_transporte[True-conector-/robots.txt]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_senado_a18f86e78aebe4a33')
rota = '/robots.txt', ua = 'conector', sonda = True

    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_api_recusa_alias_sem_transporte(transporte_proibido, tmp_path, rota, ua, sonda):
>       with pytest.raises(ValueError, match="host barrado.*legis.senado.leg.br"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'host barrado.*legis.senado.leg.br'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1559: AssertionError
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_confrontos_finais_fetch_xhr_reais[xhr_gzip]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confrcbe26b213bf94ee6')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD89799A20>
caso = 'xhr_gzip'

    @pytest.mark.parametrize(
        "caso", ["fetch_identity", "fetch_gzip", "xhr_identity", "xhr_gzip"]
    )
    def test_item1_confrontos_finais_fetch_xhr_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:107: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confrcbe26b213bf94ee6/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_confrcbe26b213bf94ee6')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_sondas::test_b1_senado_api_recusa_alias_sem_transporte[True-conector-/dadosabertos/legislacao/lista]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_senado_a7b69ab0199ab4419')
rota = '/dadosabertos/legislacao/lista', ua = 'conector', sonda = True

    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_api_recusa_alias_sem_transporte(transporte_proibido, tmp_path, rota, ua, sonda):
>       with pytest.raises(ValueError, match="host barrado.*legis.senado.leg.br"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'host barrado.*legis.senado.leg.br'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1559: AssertionError
```

## tests.test_sondas::test_b1_senado_api_recusa_alias_sem_transporte[True-conector-/sigen/api/catalogo/basico]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_senado_a7017c76110894506')
rota = '/sigen/api/catalogo/basico', ua = 'conector', sonda = True

    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_api_recusa_alias_sem_transporte(transporte_proibido, tmp_path, rota, ua, sonda):
>       with pytest.raises(ValueError, match="host barrado.*legis.senado.leg.br"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'host barrado.*legis.senado.leg.br'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1559: AssertionError
```

## tests.test_sondas::test_b1_senado_api_recusa_alias_sem_transporte[True-conector-/norma/123]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_senado_ad3d3d9bb285b46f5')
rota = '/norma/123', ua = 'conector', sonda = True

    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_api_recusa_alias_sem_transporte(transporte_proibido, tmp_path, rota, ua, sonda):
>       with pytest.raises(ValueError, match="host barrado.*legis.senado.leg.br"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'host barrado.*legis.senado.leg.br'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1559: AssertionError
```

## tests.test_sondas::test_b1_senado_api_recusa_alias_sem_transporte[True-identificado-/robots.txt]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_senado_ad5d5e535054f4770')
rota = '/robots.txt', ua = 'identificado', sonda = True

    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_api_recusa_alias_sem_transporte(transporte_proibido, tmp_path, rota, ua, sonda):
>       with pytest.raises(ValueError, match="host barrado.*legis.senado.leg.br"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'host barrado.*legis.senado.leg.br'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1559: AssertionError
```

## tests.test_sondas::test_b1_senado_api_recusa_alias_sem_transporte[True-identificado-/dadosabertos/legislacao/lista]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_senado_a6f1f9c262b6c4d4d')
rota = '/dadosabertos/legislacao/lista', ua = 'identificado', sonda = True

    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_api_recusa_alias_sem_transporte(transporte_proibido, tmp_path, rota, ua, sonda):
>       with pytest.raises(ValueError, match="host barrado.*legis.senado.leg.br"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'host barrado.*legis.senado.leg.br'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1559: AssertionError
```

## tests.test_sondas::test_b1_senado_cli_recusa_alias_sem_transporte[True-conector-/robots.txt]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_senado_cb4f665e5405d4081')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0BF04200>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001FE1A002DD0>
rota = '/robots.txt', ua = 'conector', sonda = True

    @pytest.mark.repositorio
    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_cli_recusa_alias_sem_transporte(transporte_proibido, tmp_path, capsys, monkeypatch, rota, ua, sonda):
        cli = _cli()
        # Temporário herdável: Python 3.14 usa ACL privada incompatível com o token restrito Windows.
        destino = tmp_path / "captura"
        destino.mkdir()
        monkeypatch.setattr(cli.tempfile, "TemporaryDirectory", lambda: contextlib.nullcontext(destino))
        argv = ["--conector", "senado", "--url", f"https://legis.senado.leg.br{rota}",
                "--user-agent", ua, "--chave", "b1"]
        if sonda:
            argv += ["--sonda", "--saida", str(tmp_path)]
>       assert cli.main(argv) == 2
               ^^^^^^^^^^^^^^

tests\test_sondas.py:1579: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_senado_api_recusa_alias_sem_transporte[True-identificado-/sigen/api/catalogo/basico]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_senado_aede48dade78a4cb8')
rota = '/sigen/api/catalogo/basico', ua = 'identificado', sonda = True

    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_api_recusa_alias_sem_transporte(transporte_proibido, tmp_path, rota, ua, sonda):
>       with pytest.raises(ValueError, match="host barrado.*legis.senado.leg.br"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'host barrado.*legis.senado.leg.br'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1559: AssertionError
```

## tests.test_sondas::test_b1_senado_api_recusa_alias_sem_transporte[True-identificado-/norma/123]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_senado_a0447a948d0b14a7d')
rota = '/norma/123', ua = 'identificado', sonda = True

    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_api_recusa_alias_sem_transporte(transporte_proibido, tmp_path, rota, ua, sonda):
>       with pytest.raises(ValueError, match="host barrado.*legis.senado.leg.br"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'host barrado.*legis.senado.leg.br'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1559: AssertionError
```

## tests.test_sondas::test_b1_senado_cli_recusa_alias_sem_transporte[True-conector-/dadosabertos/legislacao/lista]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_senado_c0500f8eabcf643c5')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0D230C50>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001FE0D6149F0>
rota = '/dadosabertos/legislacao/lista', ua = 'conector', sonda = True

    @pytest.mark.repositorio
    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_cli_recusa_alias_sem_transporte(transporte_proibido, tmp_path, capsys, monkeypatch, rota, ua, sonda):
        cli = _cli()
        # Temporário herdável: Python 3.14 usa ACL privada incompatível com o token restrito Windows.
        destino = tmp_path / "captura"
        destino.mkdir()
        monkeypatch.setattr(cli.tempfile, "TemporaryDirectory", lambda: contextlib.nullcontext(destino))
        argv = ["--conector", "senado", "--url", f"https://legis.senado.leg.br{rota}",
                "--user-agent", ua, "--chave", "b1"]
        if sonda:
            argv += ["--sonda", "--saida", str(tmp_path)]
>       assert cli.main(argv) == 2
               ^^^^^^^^^^^^^^

tests\test_sondas.py:1579: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_dou_sem_alias_em_conector_e_recusado_na_api[/consulta]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw0/pytest-6c39f92b192f417e/test_b1_dou_sem_2482845baa184cc1')
rota = '/consulta'

    @pytest.mark.parametrize("rota", ["/robots.txt", "/consulta"])
    def test_b1_dou_sem_alias_em_conector_e_recusado_na_api(transporte_proibido, tmp_path, rota):
        assert all("www.in.gov.br" not in c.hosts for c in registry().values())
>       with pytest.raises(ValueError, match="barrada, sem sonda"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'barrada, sem sonda'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1588: AssertionError
```

## tests.test_sondas::test_b1_senado_cli_recusa_alias_sem_transporte[True-conector-/sigen/api/catalogo/basico]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_senado_c23d182e5babc4a13')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0D259150>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001FE193224A0>
rota = '/sigen/api/catalogo/basico', ua = 'conector', sonda = True

    @pytest.mark.repositorio
    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_cli_recusa_alias_sem_transporte(transporte_proibido, tmp_path, capsys, monkeypatch, rota, ua, sonda):
        cli = _cli()
        # Temporário herdável: Python 3.14 usa ACL privada incompatível com o token restrito Windows.
        destino = tmp_path / "captura"
        destino.mkdir()
        monkeypatch.setattr(cli.tempfile, "TemporaryDirectory", lambda: contextlib.nullcontext(destino))
        argv = ["--conector", "senado", "--url", f"https://legis.senado.leg.br{rota}",
                "--user-agent", ua, "--chave", "b1"]
        if sonda:
            argv += ["--sonda", "--saida", str(tmp_path)]
>       assert cli.main(argv) == 2
               ^^^^^^^^^^^^^^

tests\test_sondas.py:1579: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_senado_cli_recusa_alias_sem_transporte[True-conector-/norma/123]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_senado_c75ddad3336a94098')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0BF2C9D0>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001FE0D57E350>
rota = '/norma/123', ua = 'conector', sonda = True

    @pytest.mark.repositorio
    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_cli_recusa_alias_sem_transporte(transporte_proibido, tmp_path, capsys, monkeypatch, rota, ua, sonda):
        cli = _cli()
        # Temporário herdável: Python 3.14 usa ACL privada incompatível com o token restrito Windows.
        destino = tmp_path / "captura"
        destino.mkdir()
        monkeypatch.setattr(cli.tempfile, "TemporaryDirectory", lambda: contextlib.nullcontext(destino))
        argv = ["--conector", "senado", "--url", f"https://legis.senado.leg.br{rota}",
                "--user-agent", ua, "--chave", "b1"]
        if sonda:
            argv += ["--sonda", "--saida", str(tmp_path)]
>       assert cli.main(argv) == 2
               ^^^^^^^^^^^^^^

tests\test_sondas.py:1579: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_senado_cli_recusa_alias_sem_transporte[True-identificado-/robots.txt]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_senado_c6c40e3876faa476b')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0BE95950>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001FE0D615710>
rota = '/robots.txt', ua = 'identificado', sonda = True

    @pytest.mark.repositorio
    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_cli_recusa_alias_sem_transporte(transporte_proibido, tmp_path, capsys, monkeypatch, rota, ua, sonda):
        cli = _cli()
        # Temporário herdável: Python 3.14 usa ACL privada incompatível com o token restrito Windows.
        destino = tmp_path / "captura"
        destino.mkdir()
        monkeypatch.setattr(cli.tempfile, "TemporaryDirectory", lambda: contextlib.nullcontext(destino))
        argv = ["--conector", "senado", "--url", f"https://legis.senado.leg.br{rota}",
                "--user-agent", ua, "--chave", "b1"]
        if sonda:
            argv += ["--sonda", "--saida", str(tmp_path)]
>       assert cli.main(argv) == 2
               ^^^^^^^^^^^^^^

tests\test_sondas.py:1579: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_senado_cli_recusa_alias_sem_transporte[True-identificado-/dadosabertos/legislacao/lista]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_senado_c10529336202246c2')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0D588FD0>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001FE0D57C590>
rota = '/dadosabertos/legislacao/lista', ua = 'identificado', sonda = True

    @pytest.mark.repositorio
    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_cli_recusa_alias_sem_transporte(transporte_proibido, tmp_path, capsys, monkeypatch, rota, ua, sonda):
        cli = _cli()
        # Temporário herdável: Python 3.14 usa ACL privada incompatível com o token restrito Windows.
        destino = tmp_path / "captura"
        destino.mkdir()
        monkeypatch.setattr(cli.tempfile, "TemporaryDirectory", lambda: contextlib.nullcontext(destino))
        argv = ["--conector", "senado", "--url", f"https://legis.senado.leg.br{rota}",
                "--user-agent", ua, "--chave", "b1"]
        if sonda:
            argv += ["--sonda", "--saida", str(tmp_path)]
>       assert cli.main(argv) == 2
               ^^^^^^^^^^^^^^

tests\test_sondas.py:1579: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_senado_cli_recusa_alias_sem_transporte[True-identificado-/sigen/api/catalogo/basico]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_senado_cb968bd381d51437b')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0BED3D50>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001FE0D616430>
rota = '/sigen/api/catalogo/basico', ua = 'identificado', sonda = True

    @pytest.mark.repositorio
    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_cli_recusa_alias_sem_transporte(transporte_proibido, tmp_path, capsys, monkeypatch, rota, ua, sonda):
        cli = _cli()
        # Temporário herdável: Python 3.14 usa ACL privada incompatível com o token restrito Windows.
        destino = tmp_path / "captura"
        destino.mkdir()
        monkeypatch.setattr(cli.tempfile, "TemporaryDirectory", lambda: contextlib.nullcontext(destino))
        argv = ["--conector", "senado", "--url", f"https://legis.senado.leg.br{rota}",
                "--user-agent", ua, "--chave", "b1"]
        if sonda:
            argv += ["--sonda", "--saida", str(tmp_path)]
>       assert cli.main(argv) == 2
               ^^^^^^^^^^^^^^

tests\test_sondas.py:1579: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_senado_cli_recusa_alias_sem_transporte[True-identificado-/norma/123]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_senado_cc90af457e916491d')
capsys = <_pytest.capture.CaptureFixture object at 0x000001FE0BEE66D0>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001FE0D57D470>
rota = '/norma/123', ua = 'identificado', sonda = True

    @pytest.mark.repositorio
    @pytest.mark.parametrize("rota", ROTAS_SENADO_BARRADAS)
    @pytest.mark.parametrize("ua", ["conector", "identificado"])
    @pytest.mark.parametrize("sonda", [False, True])
    def test_b1_senado_cli_recusa_alias_sem_transporte(transporte_proibido, tmp_path, capsys, monkeypatch, rota, ua, sonda):
        cli = _cli()
        # Temporário herdável: Python 3.14 usa ACL privada incompatível com o token restrito Windows.
        destino = tmp_path / "captura"
        destino.mkdir()
        monkeypatch.setattr(cli.tempfile, "TemporaryDirectory", lambda: contextlib.nullcontext(destino))
        argv = ["--conector", "senado", "--url", f"https://legis.senado.leg.br{rota}",
                "--user-agent", ua, "--chave", "b1"]
        if sonda:
            argv += ["--sonda", "--saida", str(tmp_path)]
>       assert cli.main(argv) == 2
               ^^^^^^^^^^^^^^

tests\test_sondas.py:1579: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
scripts\capturar_fixture.py:86: in main
    ap.error("--saida deve ficar fora do repositório")
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2782: in error
    self.exit(2, _('%(prog)s: error: %(message)s\n') % args)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = ArgumentParser(prog='-c', usage=None, description='Captura reproduzível de uma consulta oficial como fixture (`captura... barreira.\n', formatter_class=<class 'argparse.RawDescriptionHelpFormatter'>, conflict_handler='error', add_help=True)
status = 2, message = '-c: error: --saida deve ficar fora do repositório\n'

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, _sys.stderr)
>       _sys.exit(status)
E       SystemExit: 2

C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\argparse.py:2769: SystemExit
```

## tests.test_sondas::test_b1_dou_sem_alias_em_conector_e_recusado_na_api[/robots.txt]

```text
transporte_proibido = None
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw2/pytest-a20db0a8dbb547fe/test_b1_dou_sem_d244ebb34b0544cf')
rota = '/robots.txt'

    @pytest.mark.parametrize("rota", ["/robots.txt", "/consulta"])
    def test_b1_dou_sem_alias_em_conector_e_recusado_na_api(transporte_proibido, tmp_path, rota):
        assert all("www.in.gov.br" not in c.hosts for c in registry().values())
>       with pytest.raises(ValueError, match="barrada, sem sonda"):
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'barrada, sem sonda'
E         Actual message: 'destino da sonda deve ficar fora do repositório'

tests\test_sondas.py:1588: AssertionError
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_hsts_interno_real_e_ausencia_de_prova[hsts_provado]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_hsts_ee882ecd8a6349cb')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD89799780>
sem_prova = False

    @pytest.mark.parametrize(
        "sem_prova", [False, True], ids=["hsts_provado", "hsts_prova_suprimida"]
    )
    def test_item1_hsts_interno_real_e_ausencia_de_prova(tmp_path, monkeypatch, sem_prova):
        # .test mapeado exclusivamente pelo harness a loopback; nenhum DNS externo.
        # O negativo suprime a prova no evento REAL: injeção de falha no harness,
        # explicitamente distinta da observação integral do caso positivo.
        with cenarios_https(tmp_path, "hsts") as (spki, estado):
>           with navegador_pipe(
                tmp_path,
                monkeypatch,
                spki=spki,
                hsts=True,
                script="location.href='https://hsts.0089.test/prime_hsts';",
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:131: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_hsts_ee882ecd8a6349cb/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_hsts_ee882ecd8a6349cb')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item1_hsts_interno_real_e_ausencia_de_prova[hsts_prova_suprimida]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_hsts_ca6197341dd74927')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD8979B2A0>
sem_prova = True

    @pytest.mark.parametrize(
        "sem_prova", [False, True], ids=["hsts_provado", "hsts_prova_suprimida"]
    )
    def test_item1_hsts_interno_real_e_ausencia_de_prova(tmp_path, monkeypatch, sem_prova):
        # .test mapeado exclusivamente pelo harness a loopback; nenhum DNS externo.
        # O negativo suprime a prova no evento REAL: injeção de falha no harness,
        # explicitamente distinta da observação integral do caso positivo.
        with cenarios_https(tmp_path, "hsts") as (spki, estado):
>           with navegador_pipe(
                tmp_path,
                monkeypatch,
                spki=spki,
                hsts=True,
                script="location.href='https://hsts.0089.test/prime_hsts';",
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:131: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_hsts_ca6197341dd74927/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item1_hsts_ca6197341dd74927')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item2_proveniencia_real_sem_candidata_derivada[cache]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove580812125cbe4d06')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD8979A430>
caso = 'cache'

    @pytest.mark.parametrize(
        "caso", ["cache", "sw", "prefetch", "prerender", "bfcache", "early_hints"]
    )
    def test_item2_proveniencia_real_sem_candidata_derivada(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path,
                monkeypatch,
                spki=spki,
                script=f"location.href='{BASE}/driver';",
                nome=os.environ.get("FV_0089_NAVEGADOR_PRERENDER", "brave")
                if caso == "prerender"
                else "brave",
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:277: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove580812125cbe4d06/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove580812125cbe4d06')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item2_proveniencia_real_sem_candidata_derivada[sw]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove3a7a5bc369ab47f0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD89799DA0>
caso = 'sw'

    @pytest.mark.parametrize(
        "caso", ["cache", "sw", "prefetch", "prerender", "bfcache", "early_hints"]
    )
    def test_item2_proveniencia_real_sem_candidata_derivada(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path,
                monkeypatch,
                spki=spki,
                script=f"location.href='{BASE}/driver';",
                nome=os.environ.get("FV_0089_NAVEGADOR_PRERENDER", "brave")
                if caso == "prerender"
                else "brave",
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:277: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove3a7a5bc369ab47f0/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove3a7a5bc369ab47f0')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item2_proveniencia_real_sem_candidata_derivada[prefetch]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove888a4ed413364167')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD8979B690>
caso = 'prefetch'

    @pytest.mark.parametrize(
        "caso", ["cache", "sw", "prefetch", "prerender", "bfcache", "early_hints"]
    )
    def test_item2_proveniencia_real_sem_candidata_derivada(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path,
                monkeypatch,
                spki=spki,
                script=f"location.href='{BASE}/driver';",
                nome=os.environ.get("FV_0089_NAVEGADOR_PRERENDER", "brave")
                if caso == "prerender"
                else "brave",
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:277: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove888a4ed413364167/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove888a4ed413364167')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item2_proveniencia_real_sem_candidata_derivada[prerender]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove89f5193297a84549')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88CDB460>
caso = 'prerender'

    @pytest.mark.parametrize(
        "caso", ["cache", "sw", "prefetch", "prerender", "bfcache", "early_hints"]
    )
    def test_item2_proveniencia_real_sem_candidata_derivada(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path,
                monkeypatch,
                spki=spki,
                script=f"location.href='{BASE}/driver';",
                nome=os.environ.get("FV_0089_NAVEGADOR_PRERENDER", "brave")
                if caso == "prerender"
                else "brave",
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:277: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove89f5193297a84549/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_prove89f5193297a84549')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item2_proveniencia_real_sem_candidata_derivada[bfcache]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_proveaa2fdf37319945ec')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88CD9A20>
caso = 'bfcache'

    @pytest.mark.parametrize(
        "caso", ["cache", "sw", "prefetch", "prerender", "bfcache", "early_hints"]
    )
    def test_item2_proveniencia_real_sem_candidata_derivada(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path,
                monkeypatch,
                spki=spki,
                script=f"location.href='{BASE}/driver';",
                nome=os.environ.get("FV_0089_NAVEGADOR_PRERENDER", "brave")
                if caso == "prerender"
                else "brave",
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:277: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_proveaa2fdf37319945ec/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item2_proveaa2fdf37319945ec')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item3_escopo_e_quadros_reais[iframe]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopbf2c7ed811894485')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88CDB930>
caso = 'iframe'

    @pytest.mark.parametrize(
        "caso",
        ["iframe", "iframe_xhr", "blob", "data", "download", "websocket", "post", "cookie"],
    )
    def test_item3_escopo_e_quadros_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:474: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopbf2c7ed811894485/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopbf2c7ed811894485')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item3_escopo_e_quadros_reais[iframe_xhr]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop3d0fa7ba5c314904')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88CD9E10>
caso = 'iframe_xhr'

    @pytest.mark.parametrize(
        "caso",
        ["iframe", "iframe_xhr", "blob", "data", "download", "websocket", "post", "cookie"],
    )
    def test_item3_escopo_e_quadros_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:474: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop3d0fa7ba5c314904/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop3d0fa7ba5c314904')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item3_escopo_e_quadros_reais[blob]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop2344c73fdb1d467d')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88CDB620>
caso = 'blob'

    @pytest.mark.parametrize(
        "caso",
        ["iframe", "iframe_xhr", "blob", "data", "download", "websocket", "post", "cookie"],
    )
    def test_item3_escopo_e_quadros_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:474: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop2344c73fdb1d467d/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop2344c73fdb1d467d')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item3_escopo_e_quadros_reais[data]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopda089a1ae8174118')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88CDBA10>
caso = 'data'

    @pytest.mark.parametrize(
        "caso",
        ["iframe", "iframe_xhr", "blob", "data", "download", "websocket", "post", "cookie"],
    )
    def test_item3_escopo_e_quadros_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:474: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopda089a1ae8174118/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopda089a1ae8174118')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item3_escopo_e_quadros_reais[download]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopa577132e39d44e4c')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88CDB1C0>
caso = 'download'

    @pytest.mark.parametrize(
        "caso",
        ["iframe", "iframe_xhr", "blob", "data", "download", "websocket", "post", "cookie"],
    )
    def test_item3_escopo_e_quadros_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:474: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopa577132e39d44e4c/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopa577132e39d44e4c')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item3_escopo_e_quadros_reais[websocket]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop1117fcc6cd864c4d')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C94FA0>
caso = 'websocket'

    @pytest.mark.parametrize(
        "caso",
        ["iframe", "iframe_xhr", "blob", "data", "download", "websocket", "post", "cookie"],
    )
    def test_item3_escopo_e_quadros_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:474: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop1117fcc6cd864c4d/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escop1117fcc6cd864c4d')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item3_escopo_e_quadros_reais[post]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopac403cebbdc34906')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C95240>
caso = 'post'

    @pytest.mark.parametrize(
        "caso",
        ["iframe", "iframe_xhr", "blob", "data", "download", "websocket", "post", "cookie"],
    )
    def test_item3_escopo_e_quadros_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:474: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopac403cebbdc34906/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopac403cebbdc34906')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item3_escopo_e_quadros_reais[cookie]

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopf8a78d1b6cb24781')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C94750>
caso = 'cookie'

    @pytest.mark.parametrize(
        "caso",
        ["iframe", "iframe_xhr", "blob", "data", "download", "websocket", "post", "cookie"],
    )
    def test_item3_escopo_e_quadros_reais(tmp_path, monkeypatch, caso):
        with cenarios_https(tmp_path, caso) as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:474: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopf8a78d1b6cb24781/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item3_escopf8a78d1b6cb24781')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item6_varredura_todos_artefatos_publicados

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item6_varred1bd971f32d2422e')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C94600>
capsys = <_pytest.capture.CaptureFixture object at 0x000001AD895D9D10>

    def test_item6_varredura_todos_artefatos_publicados(tmp_path, monkeypatch, capsys):
        home = tmp_path / "produto"
        home.mkdir()
        with cenarios_https(tmp_path, "segredos") as (spki, estado):
>           with navegador_pipe(
                tmp_path, monkeypatch, spki=spki, script=f"location.href='{BASE}/driver';"
            ) as (ad, _, vigia):

tests\test_assistida_0089_navegador_cenarios.py:545: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item6_varred1bd971f32d2422e/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item6_varred1bd971f32d2422e')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```

## tests.test_assistida_0089_navegador_cenarios::test_item9_pedidos_e_cabecalhos_iguais_com_sem_adaptador

```text
tmp_path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item9_pedid5a2e8e384bb84f3f')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x000001AD88C95940>

    def test_item9_pedidos_e_cabecalhos_iguais_com_sem_adaptador(tmp_path, monkeypatch):
        def executar(nome, observar):
            path = tmp_path / nome
            path.mkdir()
            with monkeypatch.context() as patch:
                with cenarios_https(path, "passividade") as (spki, estado):
                    with navegador_pipe(
                        path,
                        patch,
                        spki=spki,
                        observar=observar,
                        script=f"location.href='{BASE}/driver';",
                    ) as (ad, _, vigia):
                        sonda = SondaEventos(ad) if ad is not None else None
                        bombear(
                            ad, vigia, ate=lambda: "/done" in estado["marcas"], prazo=40
                        )
                        assert not estado["erros"]
                        assert any(p[1] == "/case/passividade" for p in estado["pedidos"])
                        if sonda:
                            assert capturas(ad), ad.motivos_recusas
                            assert all(
                                m in METODOS and (METODOS[m] is None or p == METODOS[m])
                                for m, p in sonda.comandos
                            )
                    # Inclui pedidos concorrentes até o encerramento do navegador.
                    return list(estado["pedidos"])
    
>       com = executar("com", True)
              ^^^^^^^^^^^^^^^^^^^^^

tests\test_assistida_0089_navegador_cenarios.py:678: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_assistida_0089_navegador_cenarios.py:656: in executar
    with navegador_pipe(
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:141: in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
tests\harness_assistida_0089.py:371: in navegador_pipe
    with ExitStack() as limpeza:
         ^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:619: in __exit__
    raise exc
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:604: in __exit__
    if cb(*exc_details):
       ^^^^^^^^^^^^^^^^
C:\Users\rfreoa\AppData\Local\Python\pythoncore-3.14-64\Lib\contextlib.py:482: in _exit_wrapper
    callback(*args, **kwds)
tests\harness_assistida_0089.py:386: in limpar_perfil_harness
    a.limpar_diretorio(perfil, raiz)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item9_pedid5a2e8e384bb84f3f/com/sessao-0089-harness')
raiz = WindowsPath('C:/dev/w/t32n1/.task-t32n1/pytest/pytest-819ee89014cc4424/popen-gw1/pytest-489bf48fdc814b69/test_item9_pedid5a2e8e384bb84f3f/com')

    def limpar_diretorio(path, raiz):
        path = _perfil_confinado(path, raiz)
        if not path.exists():
            return
        try:
            aguardar_saida_navegador(path)
            for tentativa in range(TENTATIVAS_LIMPEZA):
                try:
                    shutil.rmtree(path)
                    return
                except FileNotFoundError:
                    if not path.exists():
                        return
                    raise
                except OSError:
                    if tentativa == TENTATIVAS_LIMPEZA - 1:
                        raise
                    time.sleep(INTERVALO_LIMPEZA_S)
        except (OSError, RecusaSessao) as exc:
            motivo = str(exc) if isinstance(exc, RecusaSessao) else type(exc).__name__
            _marcar_limpeza_pendente(path, motivo)
>           raise RecusaSessao("LIMPEZA_ASSISTIDA_PENDENTE") from None
E           freoa_verifica.assistida.ambiente.RecusaSessao: LIMPEZA_ASSISTIDA_PENDENTE

freoa_verifica\assistida\ambiente.py:316: RecusaSessao
```