# BESS Arbitrage Analyzer

Ferramenta em Python para analisar restrições de geração (curtailment), preços
horários de energia e possíveis oportunidades de arbitragem com sistemas de
armazenamento de energia em baterias (BESS) no Brasil. O projeto oferece um
pipeline de linha de comando e um dashboard interativo.

> Os resultados são estimativas indicativas para apoiar análises iniciais. Não
> constituem recomendação de investimento nem substituem validação
> técnico-econômica detalhada.

## Fontes de dados

- [ONS — Dados Abertos](https://dados.ons.org.br/): geração por fonte e
  registros de restrição COFF.
- [CCEE — Dados Abertos](https://dadosabertos.ccee.org.br/): PLD horário,
  utilizado como fonte primária. O ONS pode ser utilizado como fallback.
- [ANEEL — Dados Abertos](https://dadosabertos.aneel.gov.br/): dados de
  empreendimentos usados no perfil de capacidade e saturação de mercado.
- [EPE — Base Integrada de Geração e Transmissão](https://github.com/EPE-GOV-BR/BaseDadosGT):
  topologia elétrica e simulações de referência exibidas na aba Mapa do SIN.

Os dados disponíveis e sua granularidade dependem dos datasets publicados por
cada órgão e do período solicitado. Quando não há dados COFF, a análise indica
as limitações e pode recorrer a dados alternativos; essas estimativas não
equivalem aos registros oficiais de restrição.

## Requisitos

- Python 3.9 ou superior.
- Acesso à internet para consultar os portais de dados.

## Instalação

No PowerShell, na pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Se a ativação do ambiente virtual estiver bloqueada pela política de execução
do PowerShell, consulte a documentação do Windows ou execute os comandos do
ambiente virtual diretamente, por exemplo:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Uso

### Dashboard

```powershell
python -m streamlit run visualization/dashboard.py
```

Executar o Streamlit como módulo do Python evita depender de o executável
`streamlit` estar no `PATH` do PowerShell. Se você instalou as dependências em
um ambiente virtual, ative-o antes de iniciar o dashboard. Ou invoque o
Python desse ambiente diretamente:

```powershell
.\.venv\Scripts\python.exe -m streamlit run visualization/dashboard.py
```

O dashboard permite explorar a visão geral, curtailment, spreads de PLD,
simulações de operação, oportunidades e o mapa interativo do SIN com
barramentos, linhas e usinas. A aba do mapa também exibe o ranking de
oportunidades por submercado para contextualizar a análise locacional. O mapa
usa a base integrada da EPE incluída em `visualization/assets/mapa_eletrico.html`
e requer internet para carregar a biblioteca Leaflet e o mapa-base do
OpenStreetMap. O controle **Cenário** do mapa expõe o **caso base de
referência** da EPE (com a solução de tensão por barra e a topologia completa
dos circuitos) e **horizontes de projeção anuais (2030–2040)**, que trazem
sobretudo a **projeção de carga** por barra; o **Patamar de carga** seleciona o
nível de demanda dentro de cada caso. Trata-se de uma visão **prospectiva** da
evolução da carga e da expansão planejada, **não** de uma série histórica — a
base não inclui anos passados, e as camadas de tensão/topologia detalhadas
constam apenas no caso base. A camada **Locais candidatos a BESS** (ativa por
padrão) faz uma triagem locacional dos pontos de conexão na transmissão
(≥ 138 kV) mais promissores para armazenamento, combinando proximidade de
geração renovável (usinas solares UFV e eólicas EOL), demanda local projetada
no cenário selecionado e capacidade de conexão na transmissão (com bônus para
nós eletricamente fracos); o ranking é recalculado ao trocar o horizonte ou o
patamar. O ranking por submercado e os candidatos a BESS são indicativos, não
apontam um barramento específico nem substituem estudos de acesso, conexão ou
fluxo de potência. A coleta detalhada de restrições COFF
fica desativada inicialmente devido ao tamanho dos arquivos mensais do ONS;
ative **Incluir restrições COFF detalhadas** na barra lateral para carregá-los.
Sem COFF, a análise usa os dados de geração e PLD disponíveis. Janelas de
análise longas (vários meses) baixam muitos arquivos mensais e são coletadas
**em segundo plano**: o dashboard exibe o progresso e carrega os resultados
automaticamente quando ficam prontos, sem travar nem reiniciar a página. O
dashboard oferece exportação dos resultados disponíveis em CSV e JSON.

### Pipeline de linha de comando

Analisar os últimos 90 dias (padrão):

```powershell
python main.py
```

Exemplos com opções:

```powershell
# Analisar 180 dias apenas no submercado SE
python main.py --dias 180 --submercado SE

# Informar o período explicitamente e filtrar oportunidades por score
python main.py --data-inicio 2025-01-01 --data-fim 2025-03-31 --min-score 40

# Atualizar os dados ignorando o cache
python main.py --force-refresh

# Executar análise de sensibilidade
python main.py --sensitivity
```

Opções comuns:

| Opção | Descrição |
|---|---|
| `--dias` | Número de dias retroativos para análise. |
| `--data-inicio`, `--data-fim` | Datas no formato `YYYY-MM-DD`. |
| `--submercado` | Filtra por `N`, `NE`, `S` ou `SE`. |
| `--fontes` | Fontes de geração: `EOLICA`, `SOLAR`, `HIDRAULICA` e/ou `TERMICA`. |
| `--fonte-pld` | Fonte de PLD: `ccee` (padrão, com fallback automático no pipeline) ou `ons` (exclusiva). |
| `--output` | Diretório para relatórios; padrão `./output`. |
| `--cache-dir` | Diretório do cache; padrão `./cache`. |
| `--force-refresh` | Força nova coleta, ignorando dados em cache. |
| `--skip-aneel` | Omite a coleta de dados da ANEEL. |
| `--min-score` | Score mínimo de atratividade para inclusão no relatório. |
| `--sensitivity` | Executa análise de sensibilidade para a melhor oportunidade. |
| `--verbose`, `-v` | Ativa logs detalhados. |

Para consultar todas as opções disponíveis:

```powershell
python main.py --help
```

O pipeline grava relatórios JSON e CSV no diretório de saída. Os nomes incluem
data e horário da execução. Os dados baixados são armazenados no cache local.

## Testes

Execute o smoke test de imports e inicialização:

```powershell
python -X utf8 test_imports.py
```

## Estrutura do projeto

```text
analysis/          Análises de curtailment, spreads e oportunidades BESS
config/            Configurações e parâmetros
data_collectors/   Coletores ONS, CCEE e ANEEL e utilitários de cache
models/            Modelos de dados
visualization/     Dashboard Streamlit, carregamento de dados e gráficos
main.py            Pipeline de linha de comando
test_imports.py    Smoke test
```
