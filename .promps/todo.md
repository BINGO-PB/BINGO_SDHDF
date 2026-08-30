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