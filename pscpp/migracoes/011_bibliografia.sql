-- Bibliografia lida pelo usuário: os PowerPoints em que ele copiou as obras (uma pasta por obra) e lê em voz
-- alta para gravar. Cor do texto = estado: azul gravado, cinza pulado/sem tempo, preto pendente; vermelho e roxo
-- são marcas dele (guardadas à parte). Unidade da matriz de maturidade: a seção (título em negrito → próximo).
CREATE TABLE IF NOT EXISTS biblio_arquivo(arquivo TEXT PRIMARY KEY, pasta TEXT, obra TEXT, obra_incerta INTEGER,
    bytes INTEGER, mtime REAL, slides INTEGER, paragrafos INTEGER, importado_em TEXT);
CREATE TABLE IF NOT EXISTS biblio_secao(id INTEGER PRIMARY KEY, arquivo TEXT REFERENCES biblio_arquivo(arquivo),
    obra TEXT, capitulo TEXT, titulo TEXT, ordem INTEGER, slide INTEGER, paragrafos INTEGER, chars INTEGER,
    azul INTEGER, cinza INTEGER, preto INTEGER, vermelho INTEGER, roxo INTEGER);
CREATE INDEX IF NOT EXISTS ix_biblio_secao_obra ON biblio_secao(obra, ordem);
CREATE TABLE IF NOT EXISTS biblio_paragrafo(id INTEGER PRIMARY KEY, secao INTEGER REFERENCES biblio_secao(id),
    ordem INTEGER, titulo INTEGER, html TEXT, texto TEXT, azul INTEGER, cinza INTEGER, preto INTEGER,
    vermelho INTEGER, roxo INTEGER);
CREATE INDEX IF NOT EXISTS ix_biblio_paragrafo_secao ON biblio_paragrafo(secao, ordem);
