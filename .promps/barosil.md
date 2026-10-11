# barosil.md — Visão e progresso do ecossistema SDHDF/Uirapuru

> **Documento vivo (single source of truth)** para acompanhar o desenho das
> aplicações, o que já existe, o que está planejado e as decisões de
> arquitetura do repositório. Atualize aqui **antes** de propor uma mudança;
> cada sprint roda em um branch próprio (`sprint/<ano-mês>-<tema>`) e é
> registrada na seção [Progresso](#9-progresso-por-sprint).
>
> Idioma: português (decisão do autor); código/commits em inglês (AGENTS.md).
> Detalhes técnicos profundos ficam nos docs/ADRs/planos citados; aqui fica o
> consolidado para decisão e acompanhamento.

## 1. Objetivo do desenho (alvo)

1. **`bingo_sdhdf`** — engine SDHDF **standalone**, com **portas** (`ports/`
   como `typing.Protocol`) limpas para consumo por outras aplicações.
   **Estado: concluído** (fases 0–9 entregues; **standalone puro desde
   2026-09-20** — nenhuma aplicação de telescópio vive mais aqui).
2. **`uirapuru_telescope`** — **meta-pacote** (uv workspace multi-membro) que
   reúne as aplicações de controle/aquisição do telescópio Uirapuru/BINGO:
   `uirapuru_acquire`, `uirapuru_record`, `uirapuru_orchestrator`,
   `uirapuru_control`. **Estado: concluído e RELOCADO** para o projeto
   **UIRAPURU** (`/share/lbarosi/UIRAPURU`, em `src/uirapuru_telescope/`),
   que consome este engine e o catálogo como **dependências git** (§9).
3. Separação clara: `bingo_sdhdf` é biblioteca/engine; `uirapuru_telescope`
   são as aplicações que a consomem — em **repositório próprio**. Nada de
   aplicações “grudadas” na dist do engine.

## 2. Árvore atual (2026-09-20, pós-relocação)

```
bingo-sdhdf (engine standalone na raiz)
├── src/bingo_sdhdf            engine (schema-driven, hexagonal)   ✅ standalone
├── bingo_sdhdf_files/         projeto no topo: catálogo/registro + init-close (S5)
├── bingo_sdhdf_catalog/       projeto no topo: GUI web + API JSON do catálogo (S11)
├── sdhdf_27/                  linha legada congelada (py2.7)      fica (standalone compat)
├── tests/                     unit/ integration/ performance/ legacy/ catalog/ operations/
├── docs/ mkdocs, schemas/, refs/, notebooks/, tools/
└── (sem aplicações de telescópio — ver repositório UIRAPURU)

UIRAPURU/                      projeto separado (hardware/CASPER + aplicações)
├── src/uirapuru_telescope/    uv workspace: control/acquire/record/orchestrator
│   ├── apps/<app>/            membros (pyprojects + src/<pacote>)
│   ├── examples/              observation.toml / observation_request.json
│   ├── notebooks/             E2E (01_E2E_BINGO_SDHDF.ipynb) + observation_example/
│   └── tests/                 acquire/ control/ record/ orchestrator/
├── pipelines/ net/ scripts/ repositories/ venvs/   ambiente CASPER/SKARAB (Makefile)
├── observations/Uirapuru_24h_31082026/             snapshot da sessão de 24 h
├── docs/{adr,plans}/                               ADR-0007/0010 + planos do Uirapuru
└── tools/check_module_header.py, .pre-commit-config.yaml, .github/workflows/ci.yml
```

## 3. Aplicações — resumo e estado

| App | Papel | Onde hoje | Python | Existente (verificado) | Planejado/Pendente |
|---|---|---|---|---|---|
| `bingo_sdhdf` | engine SDHDF v4.0/BINGO (ler/escrever/validar/inspetar/exportar) | `src/bingo_sdhdf` | ≥3.11 | fases 0–9: schema como fonte, hexagonal, history/proveniência, netCDF4, wheel c/ schemas, ~99% cobertura | fase 10: validação com dados BINGO reais; exportar para standalone puro |
| `bingo_sdhdf_files` | catálogo/registro de observações e produtos + ferramentas init-close (antes `bingo_operations`) | `bingo_sdhdf_files/` (topo) | ≥3.11 | entrega inicial (run, usuários, SQLite/Postgres); dist própria (S5); deps enxutas (S6); provisionamento `db init`/`db status` + PostgreSQL 16 validado em CI (S7) + E2E de aquisição em PostgreSQL (S8) + política de re-abertura/senhas (S10) | GUI entregue na S11 (projeto próprio) |
| `bingo_sdhdf_catalog` | GUI web + API JSON do catálogo (FastAPI/Jinja2) | `bingo_sdhdf_catalog/` (topo) | ≥3.11 | S11: login com a senha do catálogo, lista/detalhe de observações com produtos, gestão de usuários (admin), `/api/v1` + `/api/docs`, CSRF por sessão; adapter hexagonal | RBAC por papéis, hashes do arquivo, tokens de API |
| `uirapuru_control` | control plane (scheduler, monitor, launcher, status/recovery) | **UIRAPURU** `src/uirapuru_telescope/apps/uirapuru_control` | ≥3.11 | fases 1–8: estados, scheduler c/ supervisão, métricas HTTP, telemetria unix, launcher local/ssh, E2E simulate, sinais/daemon/status | campo (hardware) F8b |
| `uirapuru_acquire` | Skarab Controller/Configurator + fonte (BRAM/SPEAD) | **UIRAPURU** `src/uirapuru_telescope/apps/uirapuru_acquire` | py2.7+py3 | SPEAD-64-48 real (emissor + receptor), perfis de dispositivo, transportes udp/unix | `casperfpga` py2.7 no campo |
| `uirapuru_record` | AS/Data Server → SDHDF chunked + catálogo | **UIRAPURU** `src/uirapuru_telescope/apps/uirapuru_record` | ≥3.11 | E2E com SPEAD real (flush/history, catálogo, 1 arquivo por sessão) | campo |
| `uirapuru_orchestrator` | coordena acquire+record | **UIRAPURU** `src/uirapuru_telescope/apps/uirapuru_orchestrator` | ≥3.11 | E2E simulate → SDHDF válido + catálogo | campo |
| `sdhdf_27` | linha legada congelada (interop de arquivo) | `sdhdf_27/` | py2.7 | round-trip em CI (container py2.7) | congelada (não entra no meta-pacote) |

## 4. Funcionalidades existentes (detalhe por app)

### 4.1 `bingo_sdhdf` (standalone-alvo) — ✅
- Schema JSON (`schemas/`) como fonte de verdade; registro por versão
  (`4.0`, `bingo-1.0`); regeneração só via `tools/`.
- Hexagonal: `domain/` não importa adapters; `application/` depende só de
  `ports/`; composition root em `factory.py`.
- Leitura/escrita h5py fiel (attributos SDHDF, dimension scales/labels,
  lazy), validação, visualização, history/proveniência, compressão
  gzip/bitshuffle, exportação netCDF4, inicialização por template de
  observação (`observations.py`) e fatos do sistema.
- Qualidade: testes do engine (unit/integration/performance/legacy/catalog/
  operations), ruff/mypy/pre-commit verdes, cobertura ~99% (engine),
  empacotamento inclui schemas. Os testes das apps Uirapuru saíram com elas.

### 4.2 `uirapuru_control` — ✅ (fases 1–8; **no repositório UIRAPURU**)
- `domain/`: máquina de estados, modelos, agenda, plano de observação
  (`observation.toml`).
- `application/`: `scheduler` (ciclo de vida + supervisão restart/backoff +
  persistência por transição), `metrics`, `launch` (payloads/argv),
  `system_telemetry`.
- `ports/`: controller, launcher, telemetry, clock, metrics, system_*, state.
- `adapters/`: local/ssh launcher, unix telemetry, http metrics, simulated
  controller, json state, logger rotativo, daemon/PID, system probe/receiver.
- `cli`: `run` (real, `--daemon`, sinais, single-instance, recovery),
  `status` (+`--abort`), `check-remote`, `--dry-run`.
- E2E loopback: SDHDF válido + catálogo + history/chunk + telemetria
  `/status` + aborto + matrix bram/spead×udp/unix; serviço SIGTERM sem órfãos.
- Documentação: ADR-0007, quickstart de controle, runbook de campo (agora em
  `UIRAPURU/docs/`).

### 4.3 `uirapuru_record` / `uirapuru_acquire` / `uirapuru_orchestrator` — ✅ E2E com SPEAD real (2026-09-15; **no repositório UIRAPURU**)
- `acquire`: dividido em **duas camadas** — `skarab/` (subset py2.7: FPG,
  registradores, emissão do stream) e `receiver/` (Python 3: decodifica o
  SPEAD INAF); 2 CLIs (`uirapuru-skarab-control`, `uirapuru-acquire`).
  Fontes BRAM/SPEAD, transportes UDP/unix, `--daemon`, logger, registradores
  (`--init`), pipeline por DI.
- `record`: CLI + TOML, receptores UDP/unix, `SdhdfRecordSink` (chunked,
  `--flush-interval`, `--compression`), history por chunk, catálogo no
  fechamento; **um arquivo por sessão** (
  `astronomy_data` do sky + `calibrator_data` das cargas hot/warm/cold,
  `CALIBRATION_MODE`).
- `orchestrator`: 3 filhos em ordem de fluxo (control → acquire → record) no
  modo `spead`, 2 no modo `bram`; stop na ordem inversa.
- **SPEAD-64-48 (INAF)**: emissor + receptor realmente conformes ao item map
  capturado (`0x1800` payload, immediates `0x9009/0x9011/0x9015/0x9027/0x9046/
  0x9600`), validado em `tests/acquire/test_spead_*.py`; detalhes no ADR-0010.

## 5. Decisão de arquitetura-alvo e migração

### 5.1 Meta-pacote `uirapuru_telescope` (uv workspace multi-membro)
- Estrutura (esqueleto criado nesta sprint):

```
uirapuru_telescope/            # uv workspace raiz do meta-pacote
├── pyproject.toml             # [project] uirapuru-telescope (meta) + [tool.uv.workspace]
├── uv.lock
└── apps/
    ├── uirapuru_control/      # membro (pyproject + src/uirapuru_control)
    ├── uirapuru_record/
    ├── uirapuru_acquire/
    └── uirapuru_orchestrator/
```

- **uv** gerencia ambientes/build (pode usar hatchling/setuptools como backend
  por membro, conforme necessário — incl. `requires-python` específicos;
  `uirapuru_acquire` precisa manter subset py2.7 no código).
- Cada membro declara as dependências próprias (`bingo-sdhdf` via path/versão,
  `typer`, `pydantic`, etc.). O meta `uirapuru-telescope` depende dos membros
  e expõe os scripts (`uirapuru_control`, `uirapuru_record`, ...).

### 5.2 Passos de migração (conservadores, 1 sprint por passo)
- [ ] **S0 (feito)** — linha de base: fases 1–8 do control entregues na branch
      `uirapuru_controll` (commit `15d0112`).
- [ ] **S1 (esta sprint)** — limpeza da árvore; `.promps/barosil.md`;
      esqueleto uv `uirapuru_telescope/` com membros e `uv lock/sync`.
- [x] **S2 (2026-09-08)** — `uirapuru_control` migrado para
      `uirapuru_telescope/apps/uirapuru_control` (git mv + headers) e removido
      da dist `bingo-sdhdf` (wheel/scripts); testes verdes (385) rodando da
      raiz com o member editable; ruff/mypy/pre-commit/mkdocs ok. Branch
      `sprint/2026-09-s2-migrate-control` (commit `8d99e4a`).
- [x] **S3+S4 (2026-09-08)** — `uirapuru_record`, `uirapuru_orchestrator` e
      `uirapuru_acquire` migrados para os membros (git mv + headers; acquire
      mantém subset py2.7 e sai do ruff). Spawn interno desacoplado do
      filesystem: `python -m <app>` (control → orchestrator → record/acquire).
      Testes verdes; ruff/mypy/pre-commit/mkdocs ok. Branch
      `sprint/2026-09-s3-s4-apps`.
- [x] **S5 (2026-09-09)** — `bingo_sdhdf` standalone puro: `bingo_operations`
      extraído (git mv) para projeto no topo `bingo_sdhdf_files` (dist própria
      hatchling, script `bingooperations`, env `BINGO_OPERATIONS_DB_URL`
      mantidos) e removido da dist `bingo-sdhdf` (packages/scripts). Nomes
      internos/imports/headers renomeados; tooling/CI/mkdocs/README/docs
      atualizados p/ `bingo_sdhdf_files`; testes na raiz via editable. Gates
      verdes (ruff/mypy/headers/pytest/mkdocs). Branch
      `sprint/2026-09-s5-bingo-sdhdf-files`.
- [x] **S6 (2026-09-09)** — trim de deps do engine (`bingo-sdhdf` fica só
      `pydantic`+`h5py`; extra `db`/psycopg movido p/ `bingo_sdhdf_files`);
      path-deps uv: `uirapuru_record` declara `bingo-sdhdf`+`bingo-sdhdf-files`
      (sources no workspace root; `bingo_sdhdf_files` declara o engine via
      path `..`); job `uv-workspace` na CI (lock check + sync + smoke dos
      membros/CLIs/schemas), jobs pip de teste mantidos. Docs/README
      atualizados (extra db). Gates verdes (ruff/mypy/headers/pytest/mkdocs).
      Runbook de campo F8b permanece pendente (hardware). Branch
      `sprint/2026-09-s6-uv-workspace`.

### 5.3 Questões em aberto (propor no §8)
- Destino de `bingo_operations` — **resolvido em S5**: renomeado p/
    `bingo_sdhdf_files`, projeto no topo, dist própria standalone (plugin do
    engine), testes na raiz via editable; CLI `bingooperations`/env
    `BINGO_OPERATIONS_DB_URL` mantidos. **S6**: trim de deps do engine
    (typer/sqlmodel/psycopg fora da dist do engine; extra `db` no files).
    Só o rename de marca (CLI/env) segue aberto (§8). **Resolvido em S7**:
    CLI `bingo-sdhdf-files` (alias deprecado `bingooperations`) e env
    `BINGO_SDHDF_FILES_DB_URL` (fallback deprecado `BINGO_OPERATIONS_DB_URL`).
- `sdhdf_27` permanece fora do meta-pacote (linha congelada) — confirmar.
    - confirmado
- `bingo_sdhdf` e `uirapuru-
- Backend de build por membro (hatchling vs setuptools) e Python mínimo do
  meta (≥3.11 vs ≥3.12, dado `acquire` py2.7 em execução separada).
  - `hatchling`

### 5.4 Relocação para o projeto UIRAPURU (2026-09-20) — forma final
- **Decisão (autor):** `bingo_sdhdf` fica **standalone puro** e as aplicações
  Uirapuru passam a viver no projeto **UIRAPURU** (o ambiente CASPER/SKARAB:
  `Makefile`, `mk/`, `net/`, `pipelines/`, `repositories/`, `venvs/`).
- **Layout lá:** `src/uirapuru_telescope/` (mesmo uv workspace, apps em
  `apps/*`), com `tests/` (acquire/control/record/orchestrator), `examples/`
  (observation.toml/observation_request.json), `notebooks/` (E2E +
  observation_example) e `apps/<app>/README.md`.
- **Estrutura de repositório:** `UIRAPURU` ganhou `git init` (branch `main`),
  `.gitignore` (repositories/, venvs/, caches, saídas) e o tooling de
  qualidade dos apps: `.pre-commit-config.yaml`, `tools/check_module_header.py`
  (mesmo hook/AGENTS), `[tool.ruff]`/`[tool.mypy]`/`[tool.pytest.ini_options]`
  no `pyproject.toml` do workspace e `.github/workflows/ci.yml` (lint, matriz
  de testes 3.11–3.13, postgres, guard py2.7).
- **Headers de módulo:** mantida a convenção do AGENTS (1ª linha = caminho
  repo-relativo), reescrita para o novo caminho
  (`src/uirapuru_telescope/apps/.../x.py`); 118 módulos atualizados.
- **Dependência do engine:** o workspace declara `bingo-sdhdf` e
  `bingo-sdhdf-files` como **dependências git**
  (`ssh://git@github.com/BINGO-PB/BINGO_SDHDF.git`, o catálogo via
  `subdirectory = "bingo_sdhdf_files"`); o `uv.lock` grava o commit resolvido.
  Para desenvolver com o checkout local, trocar as duas entradas por `path` e
  refazer `uv lock` (documentado no README do workspace).
- **Também relocado:** `docs/plans/` (ex-`.promps/`: `e2e_notebook.md`,
  `skarab_control.md`, `uirapuru_control_status.md`), `docs/adr/0007` e `0010`,
  `docs/control-quickstart.md`, `docs/field-validation.md` e o snapshot
  `observations/Uirapuru_24h_31082026/`.
- **Limpeza no engine:** pyproject (ruff src/exclude, mypy path/overrides,
  extra `spead2`), pre-commit (mypy/header), CI (jobs `control` e
  `uv workspace`, 4 entradas do `uv build`, instalações dos membros), mkdocs
  (paths + nav), README/CONTRIBUTING/CHANGELOG/docs. ADRs históricos
  (0005/0006/0008) ganharam nota de relocação em vez de reescrita.
- **Verificação:** 211 testes verdes no workspace novo (`uv run pytest`, 8
  skips esperados) e o notebook E2E reexecutado ponta a ponta (0 erros) com o
  waterfall, confirmando o caminho control → orchestrator → acquire → record
  → SDHDF → catálogo fora do repositório do engine.

## 6. Rastreamento de progresso (checkboxes por área)

- [x] `bingo_sdhdf` standalone-alvo (fases 0–9; portas/adapters limpas).
- [x] `uirapuru_control` fases 1–8 (dev completo; campo pendente F8b).
- [x] `uirapuru_record`/`acquire`/`orchestrator` esqueleto testável + E2E.
- [x] `uirapuru_telescope` uv workspace: migração de todos os apps (§5.2) +
  path-deps do engine/catálogo (S6).
- [x] Apps Uirapuru **relocadas** para o projeto UIRAPURU (§5.4), com git
  próprio, tooling de qualidade e dependências git do engine.
- [x] `bingo_operations` destino definido → `bingo_sdhdf_files` no topo (S5).
- [x] Catálogo provisionável e validado em PostgreSQL real (S7: `db init`/`db
  status`, job CI `postgres:16`, testes de integração `run`→close).
- [x] Aquisição (control→orchestrator→record) validada contra PostgreSQL real
  (S8: marker `postgres`, fixtures no conftest raiz, job CI `pytest -m postgres`).
- [x] Builds de produção validados por distribuição (S9: matrix `uv build` das
  6 dists — engine, catálogo e 4 members — com asserção do conteúdo do wheel).
- [x] Política do catálogo (S10: observação fechada exige `--re-register` e os
  produtos são mesclados; senhas PBKDF2 com `users passwd` + `authenticate`).
- [x] Revisão do schema BINGO v1.0 aplicada (S12: 1 banda default, `XRYR`,
  `FFT_LENGTH` como único campo espectral, sem RF chains no arquivo).
- [x] GUI do catálogo (S11: projeto `bingo_sdhdf_catalog`, FastAPI + Jinja2,
  login por senha, lista/detalhe, usuários admin e `/api/v1`).
- [ ] Campo: First Light com SKARAB real (`casperfpga` py2.7 + SPEAD real).

## 7. Como usar este documento
- **Propor avanço**: abra/edite uma seção ou adicione item em §5.3/§8 com
  contexto e impacto; discuta no PR/branch da sprint.
- **Registrar entrega**: mova checkbox para `[x]` e anote em §9 com a branch e
  o commit.
- **Regras**: código/commits em inglês; 1 branch por sprint; manter gates
  (ruff/mypy/pre-commit/pytest/mkdocs) verdes antes de mesclar.

## 8. Propostas registradas (backlog de decisões)

1. (resolvida em S5) Separar `bingo_operations` em dist própria → renomeado
   para `bingo_sdhdf_files`, projeto no topo `bingo_sdhdf_files/` (hatchling,
   script `bingooperations`); removido da dist `bingo-sdhdf`. Trim das deps
   do engine feito na S6 (engine só pydantic+h5py; extra `db` no files).
   Rename de marca resolvido na S7 (alias/fallback deprecados); política do
   catálogo entregue na S10; resta a GUI.
2. (aberta) Nomeação dos pacotes: `uirapuru-acquire` etc. e script unificado
   `uirapuru` (meta) ou manter os scripts atuais por app.
3. (aberta) Python mínimo por membro (meta ≥3.11; `acquire` runtime py2.7 em
   container/conda separado, código subset).

## 9. Progresso por sprint

> **Aviso (2026-09-15): histórico reescrito.** Para publicar o repositório na
> organização **BINGO-PB**, o fixture legado `data/uwl_190830_222632.hdf`
> (423 MiB, SDHDF v1.9) foi removido de **todo** o histórico com
> `git filter-repo` (o GitHub rejeita arquivos > 100 MiB) e passou a ser
> ignorado (`.gitignore` → `data/*.hdf`, documentado em `data/README.md`).
> Consequência: **todos os hashes de commit registrados abaixo são anteriores
> à reescrita e não existem mais**; valem como registro da sprint, não como
> referência de `git`. Backup do histórico original (com o arquivo):
> `backups/SDHDF-pre-rewrite-2026-09-15.bundle`. O histórico publicado começa
> em `0f2e552` (`tests`) e vai até o HEAD de `main`; remote
> `origin = git@github.com:BINGO-PB/BINGO_SDHDF.git`.

- **2026-10-11 · `sprint/2026-10-recorder-append-time` (repo UIRAPURU)** — o
  `uirapuru_record` **adota** o contrato incremental do engine: flush por
  **append** (nunca mais read-modify-write do arquivo), **eixo de tempo MJD** por
  integração (UNIX→MJD do timestamp SPEAD) e **eixo de canais** vindo da banda da
  metadata (sem banda → placeholder **com aviso**), arquivo criado com
  `BandShape(channels, polarisations=1)` (arrays, `band_parameters` e dados
  concordando, `NUMBER_OF_INTEGRATIONS` seguindo cada append) e **fecho de
  sessão** (`OBSERVATION_STATUS`/`UTC_END` + history) antes de validar/registrar.
  `_mark_calibration` virou carimbo in-place. Testes: 22 no `tests/record` (7
  novos) e a suíte **completa** do telescópio verde — inclusive os E2E
  (`tests/orchestrator`, `tests/control/integration`) que estavam instáveis: o
  rewrite por flush era o suspeito, e agora o flush custa o que acrescenta.
  **Retrabalho de integração (mesmo dia):** o `origin/main` do UIRAPURU havia
  avançado ~35 commits com trabalho de campo sobre o **mesmo** sink (eixo de
  produtos, `existing=refuse|overwrite|append`, `--leave-open`, checkpoint por
  `flush_seconds`, status do run e os fatos de fim de sessão). A adoção foi
  **portada** sobre esse sink em vez de mesclada (o cherry-pick conflitava em
  `sdhdf_writer.py` e em dois testes), preservando todas as features do autor;
  6 testes novos guardam o eixo de tempo, o flush que só anexa, o `--append` e os
  status `closed`/`open`/`aborted`. O fecho de sessão continua num **único**
  read-modify-write por sessão (deliberado: é metadado, não append). Merge
  fast-forward em `main` e push (`6017896..7435636`) — a revisão do engine já
  está publicada, então o workspace usa a dependência git com `uv.lock` em
  `e5aa368` e **nenhum** `path` source local é necessário.
- **2026-10-11 · `sprint/2026-10-incremental-write-time-repair`** — revisão do
  código aplicada no engine: (1) **escrita incremental** — o layout (`maxshape`/
  `chunks`) e o `dtype` dos datasets passam a ser declarados no schema e honrados
  por writer/reader, com `StorageAppenderPort`/`Hdf5Appender` e
  `append_integrations`/`append_history` (1 ms por integração contra 659 ms de um
  rewrite; `NUMBER_OF_INTEGRATIONS` e o eixo de tempo crescem juntos); (2)
  **tempo nos espectros** — novo dataset-escala `time` (MJD, UTC) em
  `astronomy_data`/`calibrator_data`, anexado à dim 0; (3) **status do arquivo e
  reparo** — `OBSERVATION_STATUS` (`open`/`closed`/`aborted`) no header e o
  endpoint `bingo-sdhdf-files repair` (`--check`/`--dry-run`/`--status`/
  `--rebuild-layout`) sobre `inspect_sdhdf`/`repair_sdhdf`. Entregues: ADR-0011,
  CHANGELOG, geradores dos dois schemas, 22 testes novos (append incremental,
  reparo e CLI). Gates: suíte do engine verde com 95% de cobertura, `ruff` e
  `mypy --strict` limpos. Pendente: adotar no `uirapuru_record` (repo UIRAPURU).
- **2026-09-20 · relocação do Uirapuru para o projeto UIRAPURU** — o
  `bingo_sdhdf` volta a ser **engine standalone puro**: as quatro aplicações
  (`uirapuru_control`, `uirapuru_acquire`, `uirapuru_record`,
  `uirapuru_orchestrator`, ex-`uirapuru_telescope/`) foram movidas para
  `/share/lbarosi/UIRAPURU`, onde passam a viver dentro de
  `src/uirapuru_telescope/` (mesmo uv workspace). Levaram junto os testes
  (`tests/acquire|control|record|orchestrator`), os exemplos
  (`observation.toml`, `observation_request.json`), o **notebook E2E** e o
  `observation_example/`, os ADR-0007/0010, o quickstart de controle, o
  runbook de campo, os planos de projeto (`docs/plans/`, ex-`.promps/`) e o
  snapshot `observations/Uirapuru_24h_31082026/`. O UIRAPURU ganhou `git init`
  (com `.gitignore`), o tooling de qualidade (pre-commit + header check +
  ruff/mypy/pytest no pyproject do workspace) e uma CI própria; o engine
  (e o catálogo, via `subdirectory`) é consumido como **dependência git** do
  repositório BINGO-PB/BINGO_SDHDF. No engine foram removidos os rastros:
  pyproject (ruff/mypy/extra `spead2`), pre-commit, CI (2 jobs + 4 entradas da
  matrix), mkdocs, README/CONTRIBUTING/CHANGELOG e docs, com notas de
  relocação nos ADRs históricos. Verificado: 211 testes verdes no workspace
  novo e notebook E2E reexecutado do zero (0 erros, waterfall gerado). Ver §5.4.
- **2026-09-15 · `main` (E2E SPEAD + notebook)** — sprint do `plan.md` do
  notebook concluída (fases F1–F8c de `.promps/e2e_notebook.md`). O caminho de
  aquisição passou a usar **SPEAD-64-48 real** (item map INAF) em vez do socket
  sintético: `SpeadStreamServer` (board/fake board) e `SpeadFrameSource`
  (receptor Python 3), com `uirapuru_acquire` dividido em `skarab/` (subset
  py2.7, guard de sintaxe dedicado) e `receiver/` (py3, ruff/mypy);
  `SocketFrameSource` removido. Orquestrador passou a subir **3 filhos** no
  modo `spead`. `observation.toml` ganhou `[session]` (1 arquivo SDHDF por
  sessão), `source/spead_port/stream_transport` por device, `mode =
  sky|hot|warm|cold` por observação e `[metadata]` (dispensa o JSON externo);
  o `record` escreve `astronomy_data` e `calibrator_data` no **mesmo** arquivo,
  com `CALIBRATION_MODE` e o load no history (1 linha por sessão no catálogo).
  3 defeitos reais corrigidos (import silencioso de `uirapuru_acquire.logger`,
  `ObservationAlreadyClosedError` na passagem de calibração,
  `DatasetNode.set_attribute` inexistente) e os launchers **ecoam a saída dos
  filhos** (antes `DEVNULL`). Entregues: `notebooks/01_E2E_BINGO_SDHDF.ipynb`
  (E2E executado, waterfall com linha de 21 cm derivando), ADR-0010, quickstart
  atualizado, `examples/observation.toml` alinhado, CHANGELOG. Gates verdes
  (pytest exit=0, pre-commit, `ruff check`/`format --check`, mypy, mkdocs rc=0).
  Pendências registradas: validar com `.pcap`/hardware a semântica de `0x9600`,
  o endianness e a forma `1024×1` × `1024×2` do payload. Branch/commit:
  `main`, `746dc4e` (sprint) + `e87a5b5` (docs: hash) — **hashes pós-reescrita**
  (os originais `714b378`/`00a13fe` deixaram de existir com o `filter-repo`).
  Publicação: primeira execução da CI **no GitHub** revelou 3 defeitos que
  passavam localmente — (a) `uv.lock` do workspace desatualizado (faltava o
  extra `spead` do acquire; o job `uv workspace` reprovava no `uv lock
  --check`); (b) `test_cli_run_without_plan_requires_plan` dependia de saída
  **sem cor** (o `rich` colore `--plan` e insere escapes no meio do token
  quando `FORCE_COLOR` está setado, como no CI); (c) o guard py2.7 do CI usava
  `f["']` sem fronteira e acusava `path = "_sdhdf27_selftest.hdf"` (o teste do
  repo já usava `(?<![A-Za-z0-9_])f["']`). Todos corrigidos e verificados
  localmente reproduzindo as condições do CI. Somou-se (d) `sdhdf_27` **não
  escrevia arquivo sob py2.7**: `dataset.attrs["DIMENSION_LABELS"] =
  np.asarray(labels, dtype=object)` é recusado pelo **h5py 2.10** (`Object
  dtype dtype('O') has no native HDF5 equivalent`); o writer agora cai para
  `h5py.special_dtype(vlen=str)` (o mesmo tipo que o h5py 3 gera de um array
  object). **Verificado rodando o job py2.7 num container `python:2.7-slim`
  real** (h5py 2.10.0 / numpy 1.16.6): guard ok + selftest OK — primeira vez
  que a linha legada é exercitada em py2.7 de verdade.
- **2026-09-14 · `sprint/2026-09-s12-schema-review`** — S12 concluída: decisões
  da revisão do schema BINGO v1.0 aplicadas. **`NUMBER_OF_BANDS` 2 → 1** (mais
  bandas continuam válidas com outros receptores/backends);
  **`POLARISATION_TYPE` `XXYY` → `XRYR`** (pols de cada feed contra uma chain de
  referência); **`NUMBER_OF_SPECTRAL_CHANNELS` removido** (era adição nossa, não
  do v4.0) → **`FFT_LENGTH` é o único campo espectral**;
  **`NUMBER_OF_CHANNELS` mantém a semântica SDHDF** (canais espectrais, 1500) e
  as **4 RF chains ficam no plano de aquisição** (`observation.toml`), não no
  arquivo (decisão: "manter o formato compatível com sdhdf, não registrar as
  chains"); prosa `USRB` → `USRP`; sem `calibrator_beam_parameters` (calibrador
  não tem beam); `HEADER_DEFINITION_VERSION` segue `4.0` + chave `bingo-1.0`.
  Registrado em **ADR-0009** + `docs/bingo_schema.md` §6 (com os 2 itens ainda
  abertos: layout do JSON de other-libraries e local do project metadata).
  Regenerado `schemas/bingo_sdhdf_v1.0.json`; defaults `bands=1` no engine/CLI;
  templates (`refs/`, `examples/`) e guias/glossário limpos; deck atualizado
  ("Review outcomes — applied"). Achado novo: **atributos SDHDF são ASCII-only**
  (travessão em descrição quebra a escrita). Gates verdes (pytest exit=0,
  pre-commit, mkdocs); 54 slides sem overflow. Branch
  `sprint/2026-09-s12-schema-review`. Commit `dbdff21`.
- **2026-09-14 · `main` (docs/slides)** — deck de apresentação para a
  colaboração: `slides/project-overview.md` (**Marp**, EN, 54 slides) seguindo o
  roteiro pedido (por que HDF5; estrutura SDHDF; schema BINGO; desenho da
  aplicação; notebook create/read/validate/record; parâmetros de observação;
  banco; `bingo_sdhdf_files`), + exports `project-overview.html`/`.pdf`
  (autocontidos, para apresentar sem tooling) e `slides/README.md` com os
  comandos de export. Inclui o slide **"Review outcomes — 2026-09-14"** com as
  respostas da revisão do schema (marcadas como **ainda não aplicadas** ao
  `schemas/bingo_sdhdf_v1.0.json`). Wiring: ruff `extend-exclude += slides`
  (code fences em markdown) e hooks de whitespace/EOF excluem os exports
  gerados. Layout verificado por medição automática de overflow nos 54 slides
  (0 estourando). Commit `f9d8811`.
- **2026-09-09 · `sprint/2026-09-s11-catalog-gui`** — S11 concluída: GUI web do
  catálogo. Novo projeto no topo `bingo_sdhdf_catalog` (dist
  `bingo-sdhdf-catalog`, script `bingo-sdhdf-catalog`) em **FastAPI + Jinja2**
  (decisão do autor entre FastAPI/Streamlit; ver ADR-0008) como **adapter
  hexagonal** sobre os ports do `bingo_sdhdf_files`. Páginas: login (senha do
  catálogo via `authenticate`), `/observations` (filtros nome/observer/open-
  closed), detalhe com produtos, `/users` (admin: add/passwd), `/health`; API
  `/api/v1` (health/observations) + `/api/docs`. Sessão por cookie assinado
  (`itsdangerous`) com CSRF por sessão nos formulários. Testes HTTP com
  `TestClient` (9 em SQLite + 1 `postgres`-marked); smoke real do uvicorn
  validado (login 303, páginas 200, API ok). Wiring: ruff/mypy/pre-commit/CI
  (installs, header, mypy, docs) + matrix `uv-build` agora com **7** dists +
  `httpx` no dev extra; mkdocs (paths + nav + ADR-0008 + guia). Gates verdes.
  Branch `sprint/2026-09-s11-catalog-gui`. Commit `9c18025`.
- **2026-09-09 · `sprint/2026-09-s10-catalog-policy`** — S10 concluída: política
  do catálogo. Observação **fechada** é dado entregue: `run` recusa antes de
  escrever (`is_closed`; `ObservationAlreadyClosedError`) salvo
  `--re-register`, e aí `close_observation` **mescla** os produtos (`kind:path`,
  existentes primeiro). Senhas: `users passwd --password/--clear`, verificação
  constant-time (`_verify_password`, formato `iterations$salt$digest`, 200k
  iterações) e `authenticate()` no port; erro uniforme p/ usuário
  desconhecido/sem senha/senha errada. ADR-0004 ganhou § 6 (policy) e teve a
  questão de senhas fechada; guia do banco (§4.2/§4.5/§6) e CHANGELOG
  atualizados. Testes: +8 em operations (política/senhas) e +2 no CLI. Gates
  verdes (pytest, `-m postgres` 6/6, ruff, mypy, mkdocs). Branch
  `sprint/2026-09-s10-catalog-policy`. Commit `4be8cd0`.
- **2026-09-09 · `sprint/2026-09-s9-uv-build-matrix`** — S9 concluída: matrix
  uv de build por distribuição. Novo job CI `uv-build` (6 entradas: engine,
  catálogo, acquire, control, orchestrator, record) que faz `uv build <path>`
  e assegura o conteúdo do wheel (engine deve conter
  `bingo_sdhdf/schemas/sdhdf_v4.0.json`; cada projeto seu módulo principal) —
  guarda contra regressões de empacotamento (cf. bug dos schemas da Fase 9).
  Smoke do job `uv-workspace` ampliado (`bingo-sdhdf-files`, alias
  `bingooperations` e `uirapuru-acquire` --help). CONTRIBUTING atualizado
  (setup multi-projeto + seção do workspace uv + `pytest -m postgres`) e
  CHANGELOG. Job simulado localmente (6/6 OK). Gates verdes. Branch
  `sprint/2026-09-s9-uv-build-matrix`. Commit `de925f7`.
- **2026-09-09 · `sprint/2026-09-s8-acquisition-postgres`** — S8 concluída:
  caminho de aquisição validado contra PostgreSQL real. Fixtures compartilhadas
  no `tests/conftest.py` (`postgres_url` com skip/guarda `*test*` e
  `clean_postgres_catalog` que dropa/recria o schema); novo marker `postgres`
  (registrado no pyproject); E2E `control → uirapuru_orchestrator →
  uirapuru_record` com `--db-url` PostgreSQL
  (`test_e2e_simulate_postgres_catalog`); job CI `postgres` agora roda
  `pytest -m postgres` (6 testes). Teste de operations refatorado p/ as
  fixtures compartilhadas. Docs/CHANGELOG atualizados. Gates verdes. Branch
  `sprint/2026-09-s8-acquisition-postgres`. Commit `b7381e2`.
- **2026-09-09 · `sprint/2026-09-s7-database`** — S7 concluída: "amarrar" o
  banco de dados. Rename de interface com compatibilidade (CLI
  `bingo-sdhdf-files` + alias `bingooperations`; env `BINGO_SDHDF_FILES_DB_URL`
  + fallback `BINGO_OPERATIONS_DB_URL` com aviso de depreciação); comandos
  `db init`/`db status` (`adapters/postgres/schema.py`, catálogo
  `catalog_table_names()`); testes de integração contra PostgreSQL real
  (`tests/operations/test_postgres_integration.py`, skip sem
  `BINGO_TEST_POSTGRES_URL`, guarda de nome `*test*`); job CI `postgres`
  (`postgres:16-alpine`); guia de provisionamento em
  `docs/user-guide/database-access.md` §3.1; ADR-0004/README/CHANGELOG
  atualizados. Validado localmente no container `postgres_container`. Gates
  verdes. Branch `sprint/2026-09-s7-database`. Commit `81431b1`.
- **2026-09-09 · `sprint/2026-09-s6-uv-workspace`** — S6 concluída: trim de
  deps do engine; path-deps uv do member `uirapuru_record` (engine e
  `bingo_sdhdf_files` por path; sources no workspace root e no
  `bingo_sdhdf_files`); job `uv-workspace` na CI (mantendo os jobs pip de
  teste). Docs/README atualizados. Gates verdes. Commit `328188f`.
- **2026-09-09 · `sprint/2026-09-s5-bingo-sdhdf-files`** — S5 concluída:
  `bingo_operations` extraído (git mv) para o projeto no topo
  `bingo_sdhdf_files` (dist própria hatchling, deps typer+sqlmodel, script
  `bingooperations`) e removido da dist `bingo-sdhdf`; imports/headers
  renomeados (35 arquivos); pyproject raiz sem packages/scripts de
  operations; mypy/ruff/pre-commit/CI/mkdocs/README/docs apontam para
  `bingo_sdhdf_files`; testes de operations continuam na raiz (editable).
  Gates verdes. Commit `efe67e2`.
- **2026-09-08 · `sprint/2026-09-s3-s4-apps`** — S3+S4 concluídas:
  `uirapuru_record`, `uirapuru_orchestrator` e `uirapuru_acquire` migrados
  para os membros do workspace; spawn interno por `python -m` (desacoplado do
  layout). Testes verdes; ruff/mypy/pre-commit/mkdocs ok.
- **2026-09-08 · `sprint/2026-09-s2-migrate-control`** — S2 concluída:
  `uirapuru_control` migrado para o workspace (member `uirapuru-control`) e
  removido da dist `bingo-sdhdf`; tooling/CI/docs ajustados; testes 385
  verdes. Commit `8d99e4a`.
- **2026-09-08 · `sprint/2026-09-uirapuru-telescope`** — limpeza da árvore
  (artefatos gerados), criação do `.promps/barosil.md` e do esqueleto
  `uirapuru_telescope/` (uv workspace multi-membro). Migração de código nas
  sprints S2–S5.



## Revisão do código

- Verificar se o engin realiza escrita incremental. É fundamental que o faça.
  - **verificado e corrigido (2026-10-11, ADR-0011)** — o engine **não** fazia:
    `Hdf5Writer` abria com `h5py.File(path, "w")` e o "append" de history era
    read-modify-write do arquivo inteiro. Medido num arquivo de 69,6 MB: **659 ms
    por flush** contra **1,0 ms** para acrescentar a mesma integração (×670), e o
    custo crescia com o arquivo (numa sessão de 24 h isso são segundos por flush
    e centenas de GB de I/O). O achado decisivo: o **template SDHDF v4.0 já
    declara** os waterfalls redimensionáveis (`maxshape=(None,…)`, chunks
    `(1,2,1024,1)` = 1 integração por chunk) e o layout era simplesmente
    ignorado. Agora o `layout` (`maxshape`/`chunks`) e o `dtype` são declarados
    **no schema** (fonte de verdade), o writer e o reader os honram, e existe
    `StorageAppenderPort`/`Hdf5Appender` + `append_integrations`/`append_history`:
    o arquivo cresce no lugar, com `NUMBER_OF_INTEGRATIONS` e o eixo de tempo
    crescendo junto. Arquivo antigo (contíguo) é recusado
    (`AppendNotSupportedError`) e `record_history` cai para read-modify-write
    **com aviso**, apontando `repair --rebuild-layout`.
- criar um endpoint específico para corrigir arquivos hdf gerados com problemas, por exemplo, durante uma aquisição que foi interrompida que manteve o status do arquivo como aberto.
  - **feito (2026-10-11, ADR-0011)** — `bingo-sdhdf-files repair <arquivo>` com
    `--check` (exit 1 quando há algo a corrigir), `--dry-run`, `--status
    closed|aborted`, `--utc-end` e `--rebuild-layout`, sobre `inspect_sdhdf` /
    `repair_sdhdf` no engine. Antes disso o arquivo **não sabia** dizer que estava
    aberto: o recorder nunca preenchia `UTC_END` (num arquivo real do E2E ele é
    `b'None'` mesmo numa sessão concluída) e não havia campo de status. O reparo
    estampa `OBSERVATION_STATUS`, preenche `UTC_END` (da última integração, via
    MJD), registra uma linha `sdhdf repair` no history (com os achados em
    `PROCESS_ARGUMENTS`) e, com `--rebuild-layout`, dá ao arquivo o layout
    redimensionável. **Nada é descartado** e o reparo nunca é silencioso.
- **tempo nos espectros (achado novo da mesma revisão, corrigido junto):** o
  SDHDF v4.0 nomeia a dimensão 0 como `time` mas **não carrega valores** (só
  existe escala de `frequency`), e o recorder **descartava** os timestamps que já
  recebia (`for index, (_acc, _ts, spectrum) in …`). Agora existe
  `astronomy_data/time` e `calibrator_data/time` (`sdhdf_class="sdhdf_timestamp"`,
  float64, **MJD**, unidade `d`, `TIME_SYSTEM = UTC`), feito escala de dimensão e
  **anexado à dim 0 do waterfall**, como o `frequency` já era. Achado adjacente:
  a escala de frequência escrita pelo recorder era **inventada**
  (`np.linspace(980.0, 1260.0)`) — precisa vir do plano/DDC.
- **wiring ADOTADO (2026-10-11, repo UIRAPURU, branch
  `sprint/2026-10-recorder-append-time`, portado sobre o `main` do autor e
  mesclado em `main` — ver §9):** o `uirapuru_record` passou a (1)
  **anexar** por flush (`append_integrations`) em vez de ler-e-reescrever o
  arquivo inteiro; (2) gravar o **eixo MJD** de cada integração (UNIX→MJD, a
  partir do timestamp que o receptor reconstrói dos immediates SPEAD) e o eixo
  de canais vindo da banda declarada na metadata (`LOW_FREQUENCY`/
  `HIGH_FREQUENCY`; sem banda → eixo *placeholder* **com aviso**, nunca
  silencioso); (3) criar o arquivo com `BandShape(channels=nchannels,
  polarisations=1)`, de modo que arrays, `band_parameters` e dados concordem, com
  `NUMBER_OF_INTEGRATIONS` seguindo cada append; e (4) **fechar a sessão**
  (`OBSERVATION_STATUS`/`UTC_END` + linha de history) antes de validar/registrar.
  Testes: 22 no `tests/record` (7 novos: eixo de tempo, eixo de canais,
  dimensões declaradas, status fechado, placeholder avisado, flush que só anexa,
  passe de calibração no mesmo arquivo) e a suíte **completa** do telescópio
  verde (244+ testes, incluindo os E2E `tests/orchestrator` e
  `tests/control/integration` que antes estavam instáveis — o read-modify-write
  por flush era o suspeito: agora o flush custa o que acrescenta).
- **o que resta aberto (engine):** truncar integração parcialmente gravada (hoje
  é **reportado** pelo `repair`, não truncado) e preencher
  `observation_parameters` por integração (o slot existe, é redimensionável e
  agora pode receber linhas por append). No lado do catálogo, o reparo de um
  arquivo ainda não re-fecha o run/re-hasheia o produto automaticamente
  (`uirapuru-catalog run close --re-register` + `verify` continuam sendo o
  caminho do operador).
