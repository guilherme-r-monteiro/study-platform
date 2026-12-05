# gerador_pdf – Simulado em PDF (F5)

```powershell
.\.venv\Scripts\python.exe gerador_pdf\render.py questoes\simulados_gerados\001
```
Gera `Simulado_IA_001_caderno.pdf` e `Simulado_IA_001_gabarito.pdf` na pasta do simulado. Só entram as questões com `verificacao.status = "aprovada"`.

## Como funciona
1. Monta o HTML com os modelos Jinja2 de `templates\`: capa, caderno e gabarito, todos usando o `estilo.css`.
2. Converte o HTML em PDF no **Microsoft Edge já instalado**, via Playwright (`channel="msedge"`), sem baixar outro navegador.
3. Une a capa ao miolo e carimba com PyMuPDF, em todas as páginas menos a capa:
   - o cabeçalho neutro "SIMULADO IA / Base PSCPP";
   - o texto vertical cinza na margem ("CADERNO DE QUESTÕES Nº N");
   - o rodapé "– N de M –" (no caderno) ou o número da página (no gabarito).
4. Embute só os caracteres usados das fontes, para o arquivo ficar pequeno (~0,3 MB).

## O que reproduz dos simulados do curso
- A4, margens estreitas, texto justificado em fonte condensada (Arial Narrow, no lugar da Arial Nova Cond, que não está instalada).
- Capa com título vermelho em fonte pesada (Arial Black, no lugar da Franklin Gothic Heavy) e faixas decorativas no topo e no rodapé.
- No caderno: "QUESTÃO N" em negrito, alternativas (a)–(e) em parágrafos e a numeração "– N de M –" contando a capa.
- No gabarito: "Questão N –" sublinhado e embutido no enunciado, "Gabarito:" e "Comentário/Referência:" sublinhados, cada alternativa com **CORRETA/INCORRETA** e o comentário em itálico, e "Associação ao conteúdo programático".
  - O recorte de imagem do livro foi trocado por uma caixa com o trecho literal e a página.

## O que é diferente, de propósito
- Sem logotipo nem nome do curso; a identidade é neutra ("Simulado IA – Base PSCPP").
- A capa diz que o material foi gerado por IA e não é material de curso.
- Sem marca d'água de CPF.
- Se a Arial Nova for instalada (fonte opcional gratuita do Windows: Configurações → Personalização → Fontes), o PDF passa a usá-la automaticamente.
