<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Logotipo do Imervue" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  Navegue, organize, revele, pinte e corte vídeos: um só aplicativo de desktop para uma pasta cheia de imagens.
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README_zh-TW.md">繁體中文</a> ·
  <a href="README_zh-CN.md">简体中文</a> ·
  <a href="README_ja.md">日本語</a> ·
  <a href="README_ko.md">한국어</a> ·
  <a href="README_es.md">Español</a> ·
  <a href="README_fr.md">Français</a> ·
  <a href="README_de.md">Deutsch</a> ·
  <strong>Português (BR)</strong> ·
  <a href="README_ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="Versão no PyPI"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="Status da documentação"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows, macOS e Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="Licença MIT"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><img src="../Description/Images/intro_en.webp" alt="O filme de apresentação: ver, avaliar, revelar, pintar e cortar vídeo no Imervue" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><strong>Assistir ao filme de apresentação</strong></a> (pouco mais de um minuto, sem som, em inglês)<br>
  Também em: <a href="../Description/Video/intro_zh-tw.mp4">繁體中文</a>, <a href="../Description/Video/intro_zh-cn.mp4">简体中文</a>, <a href="../Description/Video/intro_ja.mp4">日本語</a>, <a href="../Description/Video/intro_ko.mp4">한국어</a>
</p>

O Imervue abre pastas grandes de fotos rapidamente porque as desenha na placa de vídeo, e mantém o resto do trabalho na mesma janela: avaliação e triagem, tags e pesquisa, revelação não destrutiva, pintura e corte de vídeo. Ele roda no seu próprio computador, não exige conta e não mexe nos arquivos originais até você mandar gravar neles.

O projeto está em desenvolvimento ativo e aparece como Pre-Alpha no PyPI.

## Cinco exercícios com GIFs

[Baixe as 18 imagens de paisagens (ZIP, 10.4 MiB)](../Description/Examples/landscapes.zip). Descompacte o arquivo e arraste a pasta para o Imervue. Para editar o vídeo, salve o [vídeo de apresentação (MP4)](../Description/Video/intro_en.mp4).

| GIF com interface em inglês | Como praticar |
|---|---|
| [Avaliar fotos](../Description/Images/en/rate.gif) | Selecione `DSC_2101.jpg` e pressione `5` para dar cinco estrelas. Faça o mesmo com `DSC_2106.jpg`. Pressione `P` para marcar a foto que deseja manter. |
| [Filtrar por cinco estrelas](../Description/Images/en/filter.gif) | Pressione `Ctrl+Shift+P` e pesquise `By Rating`. Escolha ★★★★★ e pressione `Enter`. Só as duas fotos com cinco estrelas ficam visíveis. |
| [Comparar antes e depois](../Description/Images/en/develop.gif) | Abra `DSC_2106.jpg` em **Modify** e aumente o contraste. Segure `\` para ver os tons originais e solte a tecla para ver o resultado. |
| [Pintar flores](../Description/Images/en/paint.gif) | Abra `DSC_2101.jpg` em **Paint**. Em uma nova camada, desenhe um galho escuro e acrescente flores com pinceladas de rosa. Oculte a camada para ver a paisagem original do lago. |
| [Recortar um vídeo](../Description/Images/en/cut.gif) | Abra o MP4 em **Video Edit**. Pressione `I` em `00:43` e `O` em `00:49`. Pressione `A` para adicionar o trecho e `P` para conferir a prévia. Exporte os seis segundos de pintura como GIF. |

## O que há na janela

| Aba | O que você faz nela |
|---|---|
| **Imervue** | Navega por pastas, vê imagens e vídeos, avalia, faz a triagem, aplica tags, pesquisa e executa tarefas em lote |
| **Modify** | Revela uma foto com sliders, curvas, LUTs e máscaras; recorta, retoca e faz anotações |
| **Paint** | Pinta com pincéis e camadas, desenha quadrinhos, anima quadros, abre e salva PSD |
| **Video Edit** | Edita vídeos, mostra uma prévia até de trechos distantes e exporta em MP4, WebM, GIF ou áudio |
| **Puppet** | Monta o rig de um personagem 2D e o anima; abre em **Tools > Workspaces** |
| **Desktop Pet** | Coloca esse personagem na sua área de trabalho; abre em **Tools > Workspaces** |

## Instalação

Você precisa do Python 3.11 ou posterior e de um driver de vídeo com OpenGL. Sem OpenGL, inicie com `--software_opengl`.

```bash
pip install Imervue
python -m Imervue
```

No Windows, você também pode usar o programa pronto: baixe `Imervue-windows-x64-<version>.zip` na [página de versões](https://github.com/Jeffrey-Tool-Projects/Imervue/releases), descompacte-o e execute `Imervue.exe`.

Para executar a partir do código-fonte:

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

Alguns recursos precisam de um pacote que não é instalado por padrão. O Imervue avisa quando falta um deles e, muitas vezes, se oferece para instalá-lo.

| Pacote | O que acrescenta |
|---|---|
| `pillow-heif`, `pillow-jxl-plugin` | Arquivos HEIC / HEIF e JPEG XL |
| `opencv-python<5` | Mesclagem HDR, panorama, empilhamento de foco, pincel de cura, detecção facial |
| `onnxruntime`, `huggingface_hub` | Pesquisa por descrição, tags automáticas, ampliação por IA |
| `reportlab` | Print Layout (layout de impressão) |
| `sounddevice`, `mediapipe` | Sincronia labial e rastreamento por webcam para os puppets |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | Os espaços de trabalho Puppet e Desktop Pet; as abas deles têm o botão **Install Rigora** |

Os pacotes wheel do PyPI e o programa para Windows incluem núcleos compilados que aceleram a revelação e o Paint. O [guia do usuário](https://imervue.readthedocs.io/en/latest/pt-BR/index.html) explica como compilá-los a partir do código-fonte.

## Primeiros passos

1. **Abra uma pasta** em **File > Open Folder** ou solte uma sobre a janela.
2. **Clique em uma miniatura** para ver a foto ocupando toda a área de exibição. A roda do mouse amplia e reduz, arrastar desloca a imagem, as teclas de seta mudam de foto e `Esc` volta à grade.
3. **Faça a triagem da sessão de fotos** pelo teclado: `1`–`5` avaliam, `P` escolhe, `Shift+X` rejeita, `F1`–`F5` definem uma cor. Depois, **More Filters** mostra só o que você quer. Manter uma tecla de marcação ou `Delete` pressionada executa a ação uma única vez.
4. **Revele uma foto** na aba **Modify**; os sliders nunca alteram o arquivo. `E` abre a aba direto nas ferramentas de desenho.
5. **Salve** com **Save copy…** ou selecione várias fotos e clique com o botão direito > **Batch Operations** > **Batch Export**.

Não encontrou um comando? `Ctrl+Shift+P` abre a Command Palette (paleta de comandos), que lista todas as entradas de menu com suas teclas.

![A Command Palette com os filtros por avaliação](../Description/Images/en/palette.webp)

## Mais de perto

### Navegar e organizar

![Uma pasta aberta na grade de miniaturas, com avaliações, rótulos de cor e marcas de triagem](../Description/Images/en/browse.webp)

- Abre JPEG, PNG, TIFF, WebP, AVIF, GIF, SVG, PSD, JPEG 2000 e outros formatos, RAW de todos os principais fabricantes de câmeras e vídeo com som
- Grade de miniaturas, lista ordenável, duas imagens lado a lado, páginas duplas da direita para a esquerda para mangá e espelhamento em um segundo monitor
- Abra o menu da foto com o botão direito ou com Shift + F10
- Copie os caminhos na ordem da lista. Tente abrir a foto novamente mesmo se a miniatura já estiver visível.
- Mantenha as avaliações e anotações ao vincular as fotos novamente ou retirá-las da visualização
- A lista mantém as miniaturas recentes na memória e carrega apenas as que estão visíveis
- Mantenha a seleção ao filtrar ou renomear fotos e atualize as miniaturas ao substituir arquivos
- Se outro aplicativo substituir uma foto pré-carregada, abra a nova foto com os ajustes salvos para ela
- Mantenha a seleção ao ordenar por resolução, tamanho ou data de modificação, mesmo que algumas datas não apareçam
- Confira as avaliações e as etiquetas de cor ao rolar a lista. As fotos mudam de posição quando você edita as marcações.
- A lista mantém a seleção e a ordem ao desfazer uma exclusão
- Pressione Esc para voltar à última foto vista e mantê-la na tela quando a ordenação terminar
- Ordene a maioria dos arquivos PNG por resolução sem decodificar os pixels
- Estrelas, favoritos, rótulos de cor, marcas de escolhida / rejeitada, tags aninhadas, álbuns, marcadores e notas
- Filtre por nome, data de modificação, avaliação ou favoritos enquanto o Imervue verifica em segundo plano se faltam fotos
- Opção de passar à próxima foto ao avaliar, escolher ou rejeitar pelo teclado
- A seleção ignora fotos com exclusão pendente. Ao excluir outras fotos na árvore de arquivos, a foto atual continua aberta. Em pastas grandes, você pode excluir as fotos uma por vez sem recriar todo o índice de miniaturas a cada exclusão.
- Desfaça exclusões na árvore de arquivos mesmo quando um filtro oculta a foto
- A árvore de arquivos preserva pastas com exclusões pendentes
- Álbuns inteligentes, pesquisa de imagens similares, pesquisa por descrição e visualizações de linha do tempo, calendário e mapa
- Renomeie, converta, exporte, adicione geotags ou remova metadados em lote. As fotos mantêm as avaliações e tags quando você as move no Imervue ou quando ele detecta uma mudança de nome.
- Troca avaliações, títulos, palavras-chave e rótulos de cor com Lightroom, Bridge, darktable e digiKam por meio de XMP
- Ao excluir um JPEG, o arquivo XMP compartilhado com o RAW é mantido
- Fotos e arquivos associados que mudaram ou não puderam ser verificados são mantidos ao concluir exclusões pendentes. Ao pressionar Delete na lista, o Imervue também compara o arquivo com a miniatura.

### Revelar sem perder o original

![A aba Modify com exposição, contraste e saturação ajustados](../Description/Images/en/modify.webp)

- Exposição, balanço de branco, faixas tonais, curva de tons, LUTs `.cube`, tonalização dividida, máscaras locais e camadas ficam guardados como uma receita da foto, então você pode mudá-los ou redefini-los a qualquer momento
- Aplique uma predefinição à seleção ou combine apenas os ajustes ativos. As miniaturas e a tira de fotos mostram as alterações
- Salve e renomeie predefinições. O Imervue pede confirmação antes de substituir uma predefinição com o mesmo nome
- Monitore uma pasta e aplique uma predefinição a cada lote de fotos novas. Você pode incluir as subpastas
- Pincel de cura, carimbo de clonagem, correção de lente, redução de ruído, mesclagem HDR, panorama e empilhamento de foco salvam um novo arquivo
- **Overwrite original** pergunta antes, e **File > Restore Overwritten Files…** traz de volta a versão anterior
- Se o Imervue detectar que outra foto substituiu a original, ele cancela a gravação sobre o arquivo

### Pintura e animação

![A aba Paint com sua paleta de ferramentas e o painel de cores](../Description/Images/en/paint.webp)

- O **Paint** tem 27 ferramentas, pincéis sensíveis à pressão, máscaras, máscaras de recorte e modos de mesclagem, painéis de quadrinhos, retículas e linhas de velocidade, uma tira de quadros com onion skin, gravação em time-lapse com pausa, retomada, prévia e estimativa do tamanho do arquivo e salvamento automático
- O **Puppet** cria rigs a partir de um PNG ou PSD, ou de um modelo do Live2D Cubism com o SDK da própria Live2D, grava motions e transmite para o OBS; o **Desktop Pet** roda os mesmos rigs na sua área de trabalho

### Edição de vídeo

![A aba Video Edit com dois segmentos na linha do tempo](../Description/Images/en/video.webp)

- Apare, divida, duplique e reordene os trechos. Ajuste a velocidade, o tamanho, a rotação e o volume sem modificar o arquivo de origem. Ao reabrir o vídeo original sem alterações, você recupera a lista de cortes.
- Pressione `P` para ver a edição e `Ctrl+G` para ir a um instante no original ou na prévia. Manter `Delete` pressionada remove só um segmento.
- Em listas longas, escolha o corte pelo número. As lacunas no áudio permanecem em silêncio na prévia e na exportação.
- Ajuste o volume do M4A mesmo com o vídeo sem som. Você pode cancelar a exportação antes mesmo de aparecer o progresso.
- No Windows, visualize e exporte centenas de cortes. Trechos curtos mantêm o ritmo mesmo quando a imagem fica parada.
- Se uma faixa estiver vazia ou faltarem quadros, o editor de vídeo preserva o arquivo de destino. A exportação de vídeo ou de lapso de tempo é interrompida se o destino mudar durante o processo.
- Salve o quadro como PNG na mesma pasta do vídeo enquanto continua a edição. Novas cópias recebem um número. No editor de vídeo, passe o mouse na confirmação de salvamento para ver o caminho completo.

## Teclas que vale a pena conhecer

| Tecla | Ação |
|---|---|
| `Left` / `Right` | Imagem anterior / próxima |
| `Esc` | Voltar às miniaturas |
| `F` / `Shift+Tab` | Tela cheia / ocultar tudo, menos a imagem |
| `W` / `Shift+W` / `Home` | Ajustar à largura / ajustar à altura / ajustar a imagem inteira |
| `1`–`5` / `0` | Estrelas / favorito |
| `P` / `Shift+X` / `U` | Escolher / rejeitar / remover a marca |
| `F1`–`F5` | Rótulo de cor |
| `E` / `R` | Anotar na aba Modify / girar no sentido horário |
| `Ctrl+F` / `Ctrl+G` | Pesquisar pelo nome / ir para um número |
| `Ctrl+L` | Alternar entre grade e lista |
| `Delete` / `Ctrl+Z` | Excluir / desfazer a última ação disponível. Restaure em `File` > `Recycle Bin`. Confira os caminhos. As fotos mantidas voltam à posição original |
| `Ctrl+Shift+P` | Command Palette (paleta de comandos) |

**Help > Keyboard & Mouse Shortcuts** lista todas as teclas, e **File > Keyboard Shortcuts** permite alterá-las.

## Linha de comando

```bash
python -m Imervue photo.jpg          # abre uma imagem; vários arquivos abrem em abas
python -m Imervue path/to/folder     # abre uma pasta
python -m Imervue --new-window       # abre uma segunda janela em vez de usar a que já está aberta
python -m Imervue --software_opengl  # roda sem placa de vídeo
```

`Imervue.cli` executa as ferramentas de imagem sem abrir uma janela, para scripts e servidores:

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| Grupo | Subcomandos |
|---|---|
| Converter e redimensionar | `convert`, `resize`, `thumbnail`, `optimize`, `auto-orient`, `strip` |
| Combinar e marcar | `watermark`, `collage`, `anaglyph`, `frame` |
| Ajustar | `crop`, `rotate`, `levels`, `curve`, `auto-color-balance`, `channel-mixer`, `local-contrast`, `clahe`, `dehaze`, `split-toning`, `tone-equalizer`, `detail-equalizer`, `filmic-tonemap`, `graduated-density`, `lens-correction`, `defringe`, `film-negative` |
| Efeitos | `dither`, `distort`, `painterly`, `solarize`, `glow`, `velvia`, `emboss`, `colormap`, `false-color`, `gradient-map`, `posterize`, `film-grain`, `pixel-sort`, `polar`, `kaleidoscope`, `frosted-glass` |
| Relatórios | `info`, `stats`, `metadata`, `xmp`, `gps`, `dominant-colors`, `sharpness`, `statistics`, `histogram`, `ocr`, `ela` |
| Pastas e lugares | `list-images`, `search`, `similar`, `collection-stats`, `reverse-geocode` |
| Vídeo e puppets | `video-frame`, `puppet-from-png`, `puppet-inspect`, `puppet-validate`, `puppet-schema` |
| Encadeamentos | `preset`, `pipeline`, `list-ops` |

`python -m Imervue.cli <subcommand> --help` lista as opções. Os arquivos são gravados ao lado da origem ou em `--out`, e um arquivo existente é mantido, a menos que você passe `--overwrite`.

## Servidor MCP

O Imervue inclui um servidor [Model Context Protocol](https://modelcontextprotocol.io), para que um assistente de IA possa usar suas ferramentas de imagem sem abrir uma janela. O `.mcp.json` do repositório o configura para clientes que leem as configurações do projeto; nos demais, adicione isto à configuração MCP do cliente:

```json
{
  "mcpServers": {
    "imervue": {
      "type": "stdio",
      "command": "python",
      "args": ["-m", "Imervue.mcp_server"]
    }
  }
}
```

| Grupo | Ferramentas |
|---|---|
| Ler | `list_images`, `read_image_metadata`, `read_xmp_tags`, `image_thumbnail`, `extract_gps`, `reverse_geocode`, `ocr_text`, `extract_video_frame` |
| Analisar | `image_statistics`, `quality_metrics`, `read_histogram`, `sharpness_score`, `dominant_colors`, `error_level_analysis` |
| Encontrar | `search_images`, `find_similar`, `collection_stats` |
| Converter e combinar | `convert_format`, `resize_image`, `crop_image`, `rotate_image`, `apply_watermark`, `apply_frame`, `build_collage` |
| Ajustar | `levels_image`, `curve_image`, `auto_color_balance_image`, `channel_mixer_image`, `local_contrast_image`, `clahe_image`, `dehaze_image`, `split_toning_image`, `tone_equalizer_image`, `detail_equalizer_image`, `filmic_tonemap_image`, `graduated_density_image`, `lens_correction_image`, `defringe_image`, `film_negative_image` |
| Efeitos | `solarize_image`, `glow_image`, `velvia_image`, `emboss_image`, `colormap_image`, `false_color_image`, `gradient_map_image`, `posterize_image`, `dither_image`, `pixel_sort_image`, `polar_image`, `kaleidoscope_image`, `frosted_glass_image`, `film_grain_image`, `distort_image` |
| Puppets | `puppet_from_png`, `puppet_inspect`, `puppet_validate`, `puppet_schema` |

Ele também oferece quatro prompts: `caption_image`, `suggest_edits`, `analyze_composition` e `flag_issues`.

## Plugins

**Plugins > Download Plugins** instala extras como remoção de fundo por IA, redução de ruído, remoção de objetos, exportação em lote na GPU, compartilhamento na nuvem e uma interface em espanhol. Eles vêm do repositório [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins), e a lista indica quais têm atualização.

Para escrever o seu, coloque em `plugins/` um pacote cujo `__init__.py` defina `plugin_class` como uma subclasse de `ImervuePlugin` e sobrescreva os hooks de que precisar:

| Hook | Quando é chamado |
|---|---|
| `on_plugin_loaded`, `on_plugin_unloaded` | Depois que o plugin inicia, e antes de ele ser recarregado ou de sua janela fechar |
| `on_build_main_tabs`, `on_build_menu_bar`, `on_build_context_menu` | Durante a montagem das abas, do menu Plugins e do menu do botão direito |
| `on_folder_opened`, `on_image_loaded`, `on_image_switched`, `on_image_deleted` | Conforme o visualizador abre pastas e percorre as imagens |
| `on_key_press` | A cada tecla pressionada; retorne `True` para consumi-la |
| `on_pet_created` | Quando a janela do desktop pet passa a existir |
| `on_app_closing` | Quando a última janela fecha |
| `register_languages`, `get_translations` | Para adicionar um idioma, ou textos a um já existente |

O [PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md) traz a referência completa, com exemplos.

## Idiomas, configurações e logs

A interface está disponível em inglês, chinês tradicional, chinês simplificado, japonês e coreano, e em espanhol por meio de um plugin; **View > Language** faz a troca na hora. Há sete temas em **File > Preferences**, e o Modern Dark é o padrão.

As configurações ficam em `user_setting.json`, ao lado do programa, e **File > Profiles** guarda vários conjuntos lado a lado. Quando algo der errado, **Help > Generate Support Bundle…** salva os logs e as configurações em um zip, sem caminhos pessoais nem credenciais; anexe-o à sua [issue](https://github.com/Jeffrey-Tool-Projects/Imervue/issues).

## Documentação

| Leia | Para |
|---|---|
| [Guia do usuário](https://imervue.readthedocs.io/en/latest/pt-BR/index.html) | Conhecer todos os recursos, entradas de menu, teclas e opções, em dez idiomas |
| [Guia do Puppet](../puppet_guide.md) | Seguir um passo a passo do primeiro rig até uma transmissão ao vivo no OBS |
| [Guia de plugins](../PLUGIN_DEV_GUIDE.md) | Escrever e publicar plugins |
| [Arquitetura](../architecture.md) | Entender como o código está organizado, se você quer contribuir |
| [Política de segurança](../SECURITY.md) | Relatar uma vulnerabilidade em particular |

## Licença

[MIT](../LICENSE). Copyright (c) 2026 JE-Chen. Os componentes de terceiros incluídos estão listados em [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md).
