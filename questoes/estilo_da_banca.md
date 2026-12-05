# Guia de estilo da banca – para gerar questões (F4)

Medido sobre as **2.365 questões dos 65 Gabaritos Comentados** (`scripts/analisar_estilo.py`) e lido em amostras de comentários. Os exemplos são paráfrases curtas, porque o material do curso tem direitos autorais.

## 1. Números que o gerador deve respeitar

| Tipo de questão | Geral | PNA2 | TUG | NCA3 |
|---|---:|---:|---:|---:|
| Assinale a **correta** | 56% | 44% | 37% | 48% |
| Assinale a **INCORRETA** (ou "NÃO", "EXCETO") | 14% | 12% | 20% | 17% |
| **Afirmativas I–V** com combinações ("apenas I e III") | 14% | 23% | 23% | 10% |
| **V/F** (sequência de verdadeiro/falso) | 8% | 13% | 13% | 10% |
| Cálculo | 5% | – | – | – |
| Ordenação/associação | 3% | – | – | – |
| Lacunas ("preencha as lacunas") | 1% | – | – | – |

- **Letra do gabarito:** A 16%, B 20%, C 22%, D 24%, E 18%. Num simulado gerado, distribua as letras de forma parecida e nunca mais de 3 iguais seguidas.
- **A obra é citada no enunciado em 87% das questões:** "De acordo com o livro '*Tug Use in Port*' (Henk Hensen – 4ª ed.: 2021), …".
- **Enunciado em inglês em 11%** das questões, geralmente quando a obra é em inglês e a questão copia o texto do livro. O padrão é o português.
- **Cenário com prático, comandante ou navio em 16%:** "O Prático, a bordo de um graneleiro de 300 m, …". Use cenário quando a obra trata de manobra ou operação.
- **Tamanho:** enunciado mediano de cerca de 500 caracteres, em geral 1 a 3 frases antes das alternativas. Cada alternativa tem 1 frase, às vezes uma palavra ou número.

## 2. Como a banca constrói as alternativas erradas (distratores)

A alternativa certa reproduz o livro (tradução fiel, quase literal). Cada alternativa errada é **o mesmo trecho com um detalhe trocado**, o que obriga o candidato a lembrar do detalhe. Técnicas observadas, da mais à menos frequente:

| Técnica | Exemplo (paráfrase) |
|---|---|
| **Inversão de efeito ou antônimo** | O livro diz que os riscos são **anulados**; a alternativa diz **aumentados** |
| **Direção ou sentido trocado** | esteira para **vante** × para **ré**; atração × **repulsão** do banco |
| **Número trocado** | "cinco nós" correto; distratores com dois, três, sete e oito nós |
| **Comparativo trocado** | **maior** × **menor** distância; mais × menos potência |
| **Sujeito ou método trocado** | reboque **direto** × **indireto**; trator × ASD; atribuir a um autor o que é de outro |
| **Absoluto inserido** | "sempre", "nunca", "somente", "o mais importante" quando o livro diz "um dos fatores" |
| **Classificação ou ordem trocada** | etapas fora de ordem; tipo de rebocador com nome errado |
| **Trecho de outra seção** | frase verdadeira no livro, mas sobre outro assunto (pega quem só reconhece a frase) |

Regras derivadas:
- Os distratores devem ser **plausíveis**: mesma forma e mesmo tamanho da certa, sem pistas gramaticais.
- **Uma troca por alternativa**, para o comentário poder dizer exatamente o que está errado.
- Em "afirmativas I–V", as alternativas (a)–(e) combinam as afirmativas ("apenas I, II e IV"). Cada afirmativa falsa usa uma das técnicas acima.
- Em V/F, as alternativas são sequências ("V-F-V-V-F") que diferem em 1 ou 2 posições.

## 3. Formato do gabarito comentado

```
Questão N – <enunciado>
(a) … (b) … (c) … (d) … (e) …
Gabarito: Alternativa X.
Comentário/Referência: <Obra abreviada>, Cap. N, Pág. P.
(a) INCORRETA. <alternativa repetida>. <o que o livro diz de fato: "Na verdade, …">
(b) CORRETA. <alternativa repetida>. <confirmação com o trecho>
…
```

- **Referência:** obra abreviada, capítulo e página ("Tug use in Port, Cap. 6, Pág. 149 e 150.").
- **Comentário:** um por alternativa. Diz se está CORRETA ou INCORRETA e corrige o detalhe trocado.
- Quando a obra é em inglês, o comentário traz a tradução fiel e às vezes o termo original entre parênteses, como "tração estática (bollard pull)". Use os termos de `traducao/glossario.csv`.
- "Associação ao conteúdo programático" quase não aparece nos gabaritos analisados. No gerado, ela vira um campo (`materia_2A`) mostrado no rodapé do comentário.

## 4. Lista de conferência (o gerador cumpre; o verificador confere)

1. Toda afirmação, certa ou errada, vem de um **trecho da base** registrado em `trechos_fonte`, com obra e página.
2. A alternativa certa é fiel ao trecho. Cada distrator troca **um** detalhe e registra a técnica em `distratores`.
3. Só uma alternativa é defensável. Se duas puderem ser certas com outro trecho da mesma obra, reescreva.
4. O enunciado cita a obra ("De acordo com…") e a edição que está na base.
5. Nada de conhecimento geral sem fonte, nem números ou nomes que não estejam no trecho.
6. Português correto. Termos técnicos como a banca usa (glossário); o termo em inglês entre parênteses na primeira vez, quando ajudar.
7. Não copie a questão de um gabarito existente. A questão deve ser **nova**: outro trecho, ou outro detalhe do mesmo trecho.
8. Num simulado: letras distribuídas (seção 1), tipos misturados conforme a tabela, nada de duas questões sobre o mesmo trecho.

## 5. Modelo (contrato JSON – um objeto por questão)

```json
{
  "id": "IA-0001",
  "materia": "TUG",
  "materia_2A": "II – Arte naval",
  "tipo": "assinale a correta | assinale a INCORRETA | afirmativas I–V | V/F | ordenação/associação | lacunas | cálculo",
  "enunciado": "De acordo com o livro “Tug Use in Port” (Henk Hensen – 4ª ed.: 2021), …",
  "afirmativas": ["I – …", "II – …"],
  "alternativas": {"a": "…", "b": "…", "c": "…", "d": "…", "e": "…"},
  "gabarito": "c",
  "comentario": {"a": "INCORRETA. … Na verdade, …", "b": "…", "c": "CORRETA. …", "d": "…", "e": "…"},
  "distratores": {"a": "número trocado (cinco → dois nós)", "b": "…", "d": "…", "e": "…"},
  "referencia": "Tug use in Port, Cap. 4, Pág. 86.",
  "referencia_abnt": "HENSEN, Henk. Tug use in port: a practical guide. 4. ed. Rotterdam: STC, 2021.",
  "fonte": "TUG",
  "paginas": [{"pdf": 99, "impressa": "86"}],
  "trechos_fonte": [{"fonte": "TUG", "pdf": 99, "texto": "trecho literal curto (até ~50 palavras)"}],
  "verificacao": {"status": "pendente | aprovada | reprovada", "resposta_verificador": null, "divergencias": []},
  "criado_em": "2026-12-04"
}
```

- `afirmativas` só existe nos tipos "afirmativas I–V" e "V/F".
- `distratores` traz uma entrada para cada alternativa errada.
- `trechos_fonte[].texto` precisa existir na página indicada. O validador confere isso automaticamente.
