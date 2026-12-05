-- Gravação ligada também à obra (mapas mentais "MM NNN" pela aba Matérias da planilha; revisões "Rev N <obra>").
-- vinculo: 'topico' (nº do tópico no nome) | 'mapa_mental' | 'revisao' | 'obra' (nome com a obra)
ALTER TABLE gravacao ADD COLUMN obra TEXT;
ALTER TABLE gravacao ADD COLUMN vinculo TEXT;
ALTER TABLE gravacao ADD COLUMN slide INTEGER;
