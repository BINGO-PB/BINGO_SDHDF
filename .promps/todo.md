# HDFEngine

Vamos desenvolver um formato json compatível com SDHDF e construir um engine para ler e escrever arquivos no formato SDHDF. A construção é toda em python e a escrita deve ter compatibilidade com python 2.7. Uma vez que esta restrição é mui9to limitante, podemos considerar um modelo simplificado sdhdf_27 e um modelo mais robusto e moderno sdhdf_3x. O modelo 27 é legado e não sofrerá desenvolvimentos futuros, a não ser, eventualmente, na estrutura do json.

- É desejável a compatibilidade com netcdf4, mas pode ser feita por meio de um exporter dedicado
- O modelo deve ser pydantic validado
- adesão completa aos princípios de bom código, para utilizaçãlo em sistemas com arquitetura hexagonal.
- Statis typing, docstrings em classes e modulos, testes unitários, testes de integração, testes de performance.
- Documentação
- Documentos do repositório README, MANIFEST, LICENSE, CONTRIBUTING....
- nome do projeto BINGO_SDHDF
- Prepraração e leitura dos metadados hierarquicos file, group, dataset
- Ferramentas para history em tabelas de metadas
- Mecanismo eficiente para visualização da estrutura de arvores e metadados
- Estrutura geral em json
- Customizção da estrutura de metadados também em json

# DB ACCESS
- [x] O feixe deve ter informação ALT e AZ
- [x] observation deve ter UTC_END populada automaticamente.
- [x] Vamos prever uma pasta Observations_Settings, com subpastas para as observações nomeadas. Nesta pasta os arquivos mencionados BITSTREAM, DIAGRAM_FILE estão presentes. A aplicação gera o hash a partir deles.
- [x] Temos em DB postgresql rodando em uma máquina.
- [x] Vamos criar uma tabela com dados de usuários esboçada em BINGO.erd
- [x] incluimos da aplicação um engine e modelos sqlmodel para acessar o DB, criar o esquema de tabelas e um acesso autorizado com passwords cria os datasets e inclui as informações de usuário, registra no banco as informações e registra, no efchamento dos arquivos, os produtos das observações.

> Entrega inicial (Phase 11): implementada de forma desacoplada na aplicação
> **BingoOperations** (`src/bingo_operations/`), com CLI
> `bingooperations run --folder <obs> --output <arquivo>` e `users add`,
> catálogo sqlmodel (SQLite/PostgreSQL), `ALT/AZ`, `UTC_END` automático e
> hashes SHA-256 de `BITSTREAM`/`DIAGRAM_FILE`.


# Acquisition System

> **Relocated (2026-09-20).** The acquisition system and its applications
> (`uirapuru_acquire`, `uirapuru_record`, `uirapuru_orchestrator`,
> `uirapuru_control`) now live in the separate **UIRAPURU** repository
> (`src/uirapuru_telescope/`), which consumes this engine as a git dependency.
> The items below are kept as the historical checklist; paths refer to the
> former in-repo layout. See `.promps/barosil.md` §5.4.

- [x] Aplicação desacoplada, convivendo no mesmo workspace
- [x] python27 rodando em um ambiente conda (código no subset py2.7+py3; env conda py2.7 a criar)
- [x] starting point é Observations/Uirapuru_24h_31082026/uirapuru_decimation8_1k.py (renomeado; o `inpe_decimation8_1k.py` e o `.slx` originais saíram do repo)
- [x] nome da aplicação cli uirapuru_acquire.py
- [x] deve aceitar parametros via toml ou cli
- [x] opção --daemon para rodar em background
- [x] logger para stdout e arquivo em /var/log/uirapuru/
- [x] deve carregar fpg na skarab, passar valores de inicialização, reportar status e propriedades lidas da skarab com ansi colors
- [x] deve iniciar e terminar fluxo de aquisição
- [x] Pacote de dados são recebidos via UDP com protocolo SPEAD CASPER. (adapter: SocketFrameSource; parser SPEAD real a encaixar)
- [x] Contruir servidor ZMQ ou UDP com buffer suficientemente grande e fazer stream dos dados para cliente rodando em outro processo, na mesma máquina, em ambiente >python3.12 (UDP puro com buffer grande)
- [x] cliente deve receber dados e salvar em arquivo HD no formato SDHDF
- [x] Deve haver um orquestrador para concatenar o início e o fim dos processos.

> Entrega inicial (esqueleto testável): `uirapuru_acquire/` (controller py2.7,
> adapters fake/casperfpga, servidor UDP), `uirapuru_record/` (cliente py3.12 →
> SDHDF + catálogo via bingo_operations) e `uirapuru_orchestrator/`. Testes em
> `tests/acquire`, `tests/record`, `tests/orchestrator`. A validação em
> hardware (casperfpga real, SPEAD real, env conda py2.7) fica para uma fase
> seguinte.

# Features

## NEXT SPRINT

- [x] suporte a compressão gzip + bitshuffle
- [x] suporte a escrita paralela
- [x] ciclo de aquisição chunkeado registra uma linha de history no arquivo a cada gravação
- [x] primary header deve conter também tamanho do arquivo
- [x] registrar tempo utc de criação do arquivo
- [x] registrar tempo de início da aquisição
- [x] vamos construir a aplicação de aquisição com portas e adaptadores para lidar com vários backends por dependency injection

> SDHDF: `DatasetSchema`/`DatasetNode` ganham `compression`/`compression_opts`;
> `SdhdfBuilder(compression=...)` aplica o filtro nas classes de dados
> (waterfall/frequency/flags/weights). Escrita paralela best-effort via driver
> mpio quando `mpi4py` estiver disponível (`--parallel`), com fallback serial;
> `Makefile` + `tools/build_parallel_h5py.sh` montam o env conda
> `bingo-sdhdf-mpi` (h5py MPI). `primary_header` agora tem `FILE_CREATED`
> (UTC de criação) e `FILE_SIZE` (bytes do arquivo, atualizado no fechamento);
> `UTC_START` registra o início da aquisição. `SdhdfRecordSink` grava em
> ciclos chunked (`--flush-interval N`): a cada N frames persiste o waterfall
> e acrescenta uma linha em `metadata/history` (`chunk N: X frames flushed`),
> com `--compression gzip`. DI: `uirapuru_acquire/application/factory.py`
> (`build_pipeline`) escolhe controller (fake/casperfpga), fonte (BRAM/SPEAD)
> e transporte (UDP/unix socket) por configuração.

## NEXT SPRINT
- [x] aquisição com skarab precisa de parte py27, e terá dois modos BRAM ou SPEAD.
- [x] o stream de dados pode funcionar com unix sockets na mesma máquina ou ponto a ponto via spead/UDP

> Aquisição: `--mode bram|spead` (BRAM lê registradores via `read_bram_frame`,
> espelhando o tutorial PERALEX; SPEAD recebe pacotes CASPER) e
> `--transport udp|unix` (`UnixStreamServer`/`UnixStreamReceiver` AF_UNIX
> datagram na mesma máquina, com retry de conexão e cleanup do socket).
> Orquestrador repassa `--mode`/`--transport`/`--unix-socket`/`--flush-interval`/
> `--compression`. Testes em `tests/acquire` (bram, factory, unix), `tests/record`
> (unix receiver, sink chunked) e E2E via orchestrator.
