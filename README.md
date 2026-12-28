# Metal Max 2 Reloaded — Tradução PT-BR

![Capa da tradução](imagens/capa.jpg)

Tradução independente de **Metal Max 2: Reloaded** (Nintendo DS) para português brasileiro, feita diretamente do japonês.

## Download

**[Baixar a versão mais recente](https://github.com/KernellTozi/metal-max-2-reloaded-pt-br/releases/latest)**

Para jogar no Windows, baixe só o instalador, o arquivo `.exe` (15 MB).

![Janela do instalador](imagens/instalador.png)

## Imagens

![Tela de título, com o menu em português](imagens/01_titulo.png)

![Menu principal](imagens/04_menu.png)

![Equipamento e atributos](imagens/05_equipamento.png)

![Escolha do protagonista](imagens/03_classes.png)

![Narração da abertura](imagens/02_abertura.png)

## Instalação

Você precisa de Windows de 64 bits e da sua própria ROM japonesa original. **O jogo não está incluído.**

1. Abra o instalador e escolha a ROM japonesa, em formato `.nds`. Ele confere se é a versão certa.
2. Com **Nova instalação** selecionada, escolha a pasta de destino e um dos modos:
   - **Instalação completa para Windows (recomendado):** baixa o emulador melonDS da página oficial, configura e cria um atalho na área de trabalho.
   - **Gerar apenas o jogo traduzido (.nds):** para usar em outro emulador ou plataforma. Funciona sem internet.
3. Clique em **Instalar** ou **Gerar jogo**. A sua ROM original não é alterada.

O Windows pode avisar que o programa é desconhecido, porque ele não tem assinatura digital. Se quiser, compare o arquivo com o [SHA-256](SHA256.txt) publicado aqui.

### Atualizar de uma versão anterior

Esta é a primeira versão. Quando sair uma nova, você poderá atualizar sem perder o save. Antes, salve dentro do jogo e feche o emulador.

1. Abra o instalador novo e clique em **Atualizar o jogo instalado**.
2. Escolha a sua ROM japonesa original e a pasta onde o jogo está instalado.
3. Clique em **Atualizar**. Só o jogo é trocado: o save, os controles, o melonDS e o atalho ficam como estão. O instalador ainda faz uma cópia de segurança do save, na mesma pasta.

Continue pelo save do próprio jogo: um save state do emulador, feito na versão anterior, pode travar.

Se você usa o patch avulso, aplique a versão nova na ROM japonesa original, e não no jogo já traduzido, e dê ao jogo novo o mesmo nome do antigo.

### Teclas iniciais no melonDS

| Nintendo DS | Teclado | Nintendo DS | Teclado |
| --- | --- | --- | --- |
| Direcional | Setas | Start | Enter |
| A | Z | Select | Backspace |
| B | X | L | D |
| X | S | R | C |
| Y | A | Tela de toque | Mouse |

Para mudar as teclas ou usar um controle: **Config > Input and hotkeys**. O progresso fica em `Metal Max 2 Reloaded PT-BR.sav`, na pasta do jogo. Guarde uma cópia antes de trocar de versão.

## A ROM certa

| | |
| --- | --- |
| Jogo | Metal Max 2: Reloaded (Japão), código TMXJ |
| Tamanho | 67.108.864 bytes |
| CRC32 | `4416E3EC` |
| MD5 | `c34945237a362c7ebc03c37c48df00f2` |
| SHA-256 | `72bc78befd3005901fce222ab10d30171ef0757ed87f05509a16b78823f1c528` |

A ROM com a tradução em inglês da equipe Metal Dreamers não serve: a nossa tradução foi feita sobre a versão japonesa, e a tradução em inglês é propriedade da equipe deles.

## Outros sistemas

Na [página de download](https://github.com/KernellTozi/metal-max-2-reloaded-pt-br/releases/latest) há também o patch avulso, para aplicar na ROM japonesa original. Use só um dos dois:

- `.bps`, com um aplicador de BPS, como o Flips.
- `.xdelta`, com o xdelta3 ou o Delta Patcher.

O resultado certo tem 67.223.672 bytes e SHA-256 `5030aaa8141c6a71e5ef400698d018fd604f9a2423358f26df5a0cce0c82bb8e`.

## Bom saber

- O emulador de referência é o melonDS 1.1. Outros emuladores e aparelhos não foram testados.
- Marcas, logotipos e alguns letreiros do cenário ficaram como no original.

Achou um erro de texto ou um problema? [Abra uma issue](https://github.com/KernellTozi/metal-max-2-reloaded-pt-br/issues), de preferência com uma captura de tela.

## Código aberto

O instalador é livre, sob a licença [GPL-3.0](LICENSE), e o código está em [`instalador/`](instalador). [Como compilar](instalador/README.md) · [Licenças de terceiros](instalador/licencas/THIRD_PARTY_NOTICES.md)

A licença vale para o código do instalador. A tradução e os patches seguem as [regras de uso](#regras-de-uso). As marcas e a arte do jogo pertencem aos seus donos.

Quer traduzir Metal Max 2 Reloaded para outro idioma? Veja o [guia e as ferramentas de localização](https://github.com/KernellTozi/metal-max-2-reloaded-text-localization).

## Regras de uso

*[Terms of use in English](TERMS_OF_USE.md)*

Você pode fazer o seguinte sem pedir antes, desde que respeite as condições abaixo:

- Baixar esta tradução e usá-la como base para traduzir o jogo para outros idiomas.
- Modificá-la e publicar sua própria versão, com mudanças de texto, correções ou mods de jogabilidade.
- Compartilhar de graça em sites, fóruns e redes sociais.
- Usar o instalador nos seus projetos. O código dele é aberto, sob a GPL-3.0: você pode estudar, modificar e adaptar para outros jogos.

**Condições**

1. **Só para uso não comercial.** É estritamente proibido vender esta tradução, versões derivadas dela ou ROMs que a contenham, direta ou indiretamente. Isso inclui mini consoles, cartões de memória, mídias físicas, serviços pagos e pacotes comerciais. A tradução deve sempre chegar de graça aos jogadores. Isso é inegociável.
2. **Transparência sobre IA.** Este projeto foi feito com a ajuda de inteligência artificial. Se você o usar em outro projeto, diga isso claramente na documentação e nas publicações. Não apresente essa parte como feita inteiramente à mão.
3. **Mantenha o projeto colaborativo.** Se publicar uma versão baseada nesta tradução, deixe públicos no GitHub os arquivos editáveis, os scripts e a documentação, para que outros possam estudar e melhorar. Não inclua a ROM nem arquivos extraídos do jogo. As versões derivadas devem seguir estas mesmas condições.
4. **Dê os créditos.** Metal Max 2 Reloaded PT-BR, de Kernell Tozi, desenvolvido com a ajuda de inteligência artificial. Se a sua versão for em outro idioma ou tiver mudanças, deixe claro que é uma versão derivada.
5. **Respeite os direitos de terceiros.** Estas permissões cobrem só as contribuições originais deste projeto, e não o jogo original, suas marcas e recursos, nem o trabalho de outras pessoas. Compartilhe só patches e arquivos que você tenha permissão para publicar.

O código do instalador segue a [GPL-3.0](LICENSE), e não estas condições, mas a tradução que vai dentro dele continua seguindo estas regras. O [kit de localização](https://github.com/KernellTozi/metal-max-2-reloaded-text-localization) tem licença própria.

## Créditos

Kernell Tozi: coordenação, revisão e testes. Tradução, engenharia e instalador feitos com inteligência artificial (Claude), com apoio do Codex na lista de testes do instalador. Letra de parte das artes: Saira, de Héctor Gatti e Omnibus-Type. O [melonDS](https://melonds.kuribo64.net/) é mantido por sua própria equipe.

Nenhum material ou tradução de outros projetos da comunidade foi usado. Conheça e apoie também os trabalhos de tradutores humanos, como os da equipe Metal Dreamers e de outros projetos da comunidade Metal Max.

Tradução sem fins lucrativos, feita por fã. Metal Max 2 Reloaded pertence aos seus donos. Não venda nem distribua junto com a ROM.
