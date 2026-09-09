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
   **Estado: essencialmente concluído** (fases 0–9 entregues).
2. **`uirapuru_telescope`** — **meta-pacote** (uv workspace multi-membro) que
   reúne as aplicações de controle/aquisição do telescópio Uirapuru/BINGO:
   `uirapuru_acquire`, `uirapuru_record`, `uirapuru_orchestrator`,
   `uirapuru_control`. **Estado: esqueleto uv criado; migração em sprints.**
3. Separação clara: `bingo_sdhdf` é biblioteca/engine; `uirapuru_telescope`
   são as aplicações que a consomem. Nada de aplicações “grudadas” na dist do
   engine.

## 2. Árvore atual (2026-09-08)

```
bingo_sdhdf (dist no topo da árvore; ainda contém bingo_operations e
uirapuru_control — ver §5 sobre a migração)
├── src/bingo_sdhdf        engine (schema-driven, hexagonal)  ✅ standalone-alvo
├── src/bingo_operations   catálogo/registro (sqlmodel)       ⚠️ a decidir destino
├── (src/uirapuru_control → migrado em S2)
├── (uirapuru_acquire|record|orchestrator → migrados em S3+S4)
├── sdhdf_27/              linha legada congelada (py2.7)      fica (standalone compat)
├── uirapuru_telescope/    uv workspace: apps migradas S2–S4; spawn por módulo (`python -m`)
├── docs/ mkdocs, schemas/, refs/, examples/, tests/, tools/
```

## 3. Aplicações — resumo e estado

| App | Papel | Onde hoje | Python | Existente (verificado) | Planejado/Pendente |
|---|---|---|---|---|---|
| `bingo_sdhdf` | engine SDHDF v4.0/BINGO (ler/escrever/validar/inspetar/exportar) | `src/bingo_sdhdf` | ≥3.11 | fases 0–9: schema como fonte, hexagonal, history/proveniência, netCDF4, wheel c/ schemas, ~99% cobertura | fase 10: validação com dados BINGO reais; exportar para standalone puro |
| `bingo_operations` | catálogo/registro de observações e produtos | `src/bingo_operations` | ≥3.11 | entrega inicial (run, usuários, SQLite/Postgres) | destino em aberto; pendências CI-postgres/policy/GUI |
| `uirapuru_control` | control plane (scheduler, monitor, launcher, status/recovery) | `src/uirapuru_control` | ≥3.11 | fases 1–8: estados, scheduler c/ supervisão, métricas HTTP, telemetria unix, launcher local/ssh, E2E simulate, sinais/daemon/status | migrar p/ meta-pacote; campo (hardware) F8b |
| `uirapuru_acquire` | Skarab Controller/Configurator + fonte (BRAM/SPEAD) | `uirapuru_acquire/` | py2.7+py3 | esqueleto testável (simulate, transportes udp/unix) | SPEAD real (`spead2`), `casperfpga` py2.7 no campo |
| `uirapuru_record` | AS/Data Server → SDHDF chunked + catálogo | `uirapuru_record/` | ≥3.12 | esqueleto testável (flush/history, catálogo) | empacotar no meta-pacote; campo |
| `uirapuru_orchestrator` | coordena acquire+record | `uirapuru_orchestrator/` | ≥3.12 | E2E simulate → SDHDF válido + catálogo | empacotar no meta-pacote |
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
- Qualidade: 385 testes no repo (incl. outros apps), ruff/mypy/pre-commit
  verdes, cobertura ~99% (engine), empacotamento inclui schemas.

### 4.2 `uirapuru_control` — ✅ (fases 1–8; migração pendente)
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
- Documentação: ADR-0007, quickstart de controle, runbook de campo.

### 4.3 `uirapuru_record` / `uirapuru_acquire` / `uirapuru_orchestrator` — ✅ esqueleto testável
- `acquire`: CLI + TOML, `--simulate`, fontes BRAM/SPEAD, transportes
  UDP/unix, `--daemon`, logger, registradores (`--init`), pipeline por DI.
- `record`: CLI + TOML, receptores UDP/unix, `SdhdfRecordSink` (chunked,
  `--flush-interval`, `--compression`), history por chunk, catálogo no
  fechamento.
- `orchestrator`: inicia `record`+`acquire`, stop na ordem (controller →
  recorder finaliza).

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
- [ ] **S5** — tornar `bingo_sdhdf` standalone puro na árvore (mover
      `bingo_operations`/`uirapuru_control` para fora) e decidir destino de
      `bingo_operations` (dist própria ou meta do catálogo).
- [ ] **S6** — CI uv (matrix por membro), docs/mkdocs e runbook de campo (F8b).

### 5.3 Questões em aberto (propor no §8)
- Destino de `bingo_operations` (hoje dentro da dist `bingo-sdhdf`).
    - renomear `bingo_operations` para `bingo_sdhdf_files`, funcionando como um plugin de `bingo_sdhdf`a medida em que prove métodos para criação e gerenciamento de banco de dados e ferramentas de inicialização de fechamento dos arquivos de dados. Podemos discutir mais, mas a ideia é que bingo_sdhdf seja uma descrição de domínio e infraestrutura e bingo_operations fornece os serviços necessários.
- `sdhdf_27` permanece fora do meta-pacote (linha congelada) — confirmar.
    - confirmado
- `bingo_sdhdf` e `uirapuru-
- Backend de build por membro (hatchling vs setuptools) e Python mínimo do
  meta (≥3.11 vs ≥3.12, dado `acquire` py2.7 em execução separada).
  - `hatchling`

## 6. Rastreamento de progresso (checkboxes por área)

- [x] `bingo_sdhdf` standalone-alvo (fases 0–9; portas/adapters limpas).
- [x] `uirapuru_control` fases 1–8 (dev completo; campo pendente F8b).
- [x] `uirapuru_record`/`acquire`/`orchestrator` esqueleto testável + E2E.
- [ ] `uirapuru_telescope` uv workspace: migração de todos os apps (§5.2).
- [ ] `bingo_operations` destino definido.
- [ ] Campo: First Light com SKARAB real (`casperfpga` py2.7 + SPEAD real).

## 7. Como usar este documento
- **Propor avanço**: abra/edite uma seção ou adicione item em §5.3/§8 com
  contexto e impacto; discuta no PR/branch da sprint.
- **Registrar entrega**: mova checkbox para `[x]` e anote em §9 com a branch e
  o commit.
- **Regras**: código/commits em inglês; 1 branch por sprint; manter gates
  (ruff/mypy/pre-commit/pytest/mkdocs) verdes antes de mesclar.

## 8. Propostas registradas (backlog de decisões)

1. (aberta) Separar `bingo_operations` em dist própria — próxima sprint S5.
    - renomear `bingo_operations` para `bingo_sdhdf_files`, funcionando como um plugin de `bingo_sdhdf`a medida em que prove métodos para criação e gerenciamento de banco de dados e ferramentas de inicialização de fechamento dos arquivos de dados. Podemos discutir mais, mas a ideia é que bingo_sdhdf seja uma descrição de domínio e infraestrutura e bingo_operations fornece os serviços necessários.
2. (aberta) Nomeação dos pacotes: `uirapuru-acquire` etc. e script unificado
   `uirapuru` (meta) ou manter os scripts atuais por app.
3. (aberta) Python mínimo por membro (meta ≥3.11; `acquire` runtime py2.7 em
   container/conda separado, código subset).

## 9. Progresso por sprint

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
