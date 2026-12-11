# Editor de Ensaios — versão 3.4.2

Editor local de áudio de ensaios com reconhecimento de músicas, segmentação/revisão humana, referências e publicação manual no YouTube.

**Documentação técnica:** [`docs/`](docs/). **Versão 3.3.1 (encerramento e instância única):** [`docs/14_ENCERRAMENTO_V3_3_1.md`](docs/14_ENCERRAMENTO_V3_3_1.md). Demais melhorias: [`docs/13_EDITOR_V3_3_0.md`](docs/13_EDITOR_V3_3_0.md).

## Atualização do aplicativo existente

1. **Code → Download ZIP**; extraia em pasta temporária fora de `_sistema`.
2. Salve seu progresso no Editor.
3. Execute `atualizar_editor_v3_4_2.bat` a partir da raiz extraída. Após a confirmação, ele solicita o encerramento do Editor local, inclusive quando a aba de uma versão antiga já foi fechada. Se houver análise ou exportação em andamento, aguarde a conclusão e execute o atualizador novamente.
4. Abra o Editor pelo atalho e verifique a versão **3.4.2**.
5. Faça um ensaio de homologação antes de excluir os backups de código.

O atualizador preserva o ambiente virtual, os WAV originais, banco de referências, revisões, dados e intermediários existentes. Para voltar à versão anterior, encerre o Editor e restaure na pasta `_sistema/app` os cinco arquivos da pasta de backup indicada pelo atualizador.

## Sessão do Editor

Ao fechar a última aba, o servidor local encerra em alguns segundos. Se uma análise ou exportação estiver em execução, o Editor conclui a operação antes de encerrar. Recarregar a página ou manter outra aba aberta preserva a sessão. A conexão da aba mantém o Editor disponível durante a exportação, inclusive quando o navegador pausa os temporizadores em segundo plano. O log de conexão e encerramento fica em `editor_web.log`, na pasta de revisão.

## Revisão na versão 3.4.0

- **Salvar progresso** guarda os cortes, a seleção e os nomes já preenchidos. Para gerar o vídeo, preencha o título de cada faixa incluída.
- **Recuperar trechos da gravação** lista os intervalos fora das faixas. Ouça o intervalo, marque ou digite o início e o fim desejados e clique em **Incluir na edição**. Funciona também em revisões existentes, se o áudio mestre ou os WAVs originais ainda estiverem disponíveis.
- O log da interface é gravado em UTF-8 e exibe acentos e outros alfabetos.

## Estrutura

- `app/`: código e scripts de execução local.
- `tests/`: testes automatizados (`python -m unittest discover -s tests -v`).
- `docs/`: arquitetura, regras, compatibilidade e evolução das versões.
- `processadas/` e `referencias/`: **não versionadas** no Git.

Saída de um ensaio novo: **MP4 e TXT de descrição**. Relatório técnico de segmentos permanece em `_sistema/dados/relatorios` para integração e referência.
